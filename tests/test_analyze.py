from pathlib import Path

from actionscope.analyze import analyze_workflow


def test_analyzes_permissions_and_actions(tmp_path: Path) -> None:
    workflow = tmp_path / "ci.yml"
    workflow.write_text(
        """
name: CI
on: [push]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - run: python -m pytest
  release:
    permissions:
      contents: write
    runs-on: ubuntu-latest
    steps:
      - uses: softprops/action-gh-release@v2
""",
        encoding="utf-8",
    )

    report = analyze_workflow(workflow)

    assert report.workflow_permissions == {"contents": "read"}
    assert report.job_permissions == {"release": {"contents": "write"}}
    assert report.jobs_without_explicit_permissions == ["test"]
    assert [action.reference for action in report.actions] == [
        "actions/checkout@v4",
        "softprops/action-gh-release@v2",
    ]


def test_accepts_read_all_permissions(tmp_path: Path) -> None:
    workflow = tmp_path / "ci.yml"
    workflow.write_text("permissions: read-all\njobs: {}\n", encoding="utf-8")

    assert analyze_workflow(workflow).workflow_permissions == {"*": "read"}


def test_reports_reusable_workflows(tmp_path: Path) -> None:
    workflow = tmp_path / "deploy.yml"
    workflow.write_text(
        "jobs:\n  deploy:\n    uses: acme/reusable/.github/workflows/deploy.yml@main\n",
        encoding="utf-8",
    )

    report = analyze_workflow(workflow)

    assert report.reusable_workflows[0].reference.endswith("@main")


def test_rejects_invalid_jobs_shape(tmp_path: Path) -> None:
    workflow = tmp_path / "invalid.yml"
    workflow.write_text("jobs: []\n", encoding="utf-8")

    try:
        analyze_workflow(workflow)
    except TypeError as error:
        assert "jobs value" in str(error)
    else:
        raise AssertionError("invalid jobs shape was accepted")


def test_rejects_empty_document(tmp_path: Path) -> None:
    workflow = tmp_path / "empty.yml"
    workflow.write_text("", encoding="utf-8")

    try:
        analyze_workflow(workflow)
    except TypeError as error:
        assert "YAML mapping" in str(error)
    else:
        raise AssertionError("empty document was accepted")


def test_distinguishes_omitted_vs_empty_permissions(tmp_path: Path) -> None:
    omitted = tmp_path / "omitted.yml"
    omitted.write_text("jobs:\n  build:\n    runs-on: ubuntu-latest\n", encoding="utf-8")
    revoked = tmp_path / "revoked.yml"
    revoked.write_text("permissions: {}\njobs:\n  build:\n    runs-on: ubuntu-latest\n", encoding="utf-8")

    omitted_report = analyze_workflow(omitted)
    revoked_report = analyze_workflow(revoked)

    assert omitted_report.workflow_permissions_declared is False
    assert omitted_report.workflow_permissions == {}
    assert revoked_report.workflow_permissions_declared is True
    assert revoked_report.workflow_permissions == {}


def test_cli_text_output_includes_job_permissions_and_reusable_workflows(
    tmp_path: Path, capsys
) -> None:
    from actionscope.cli import main

    workflow = tmp_path / "release.yml"
    workflow.write_text(
        """
permissions: {}
jobs:
  deploy:
    permissions:
      id-token: write
    uses: acme/reusable/.github/workflows/deploy.yml@v1
""",
        encoding="utf-8",
    )

    assert main([str(workflow)]) == 0
    out = capsys.readouterr().out
    assert "all permissions revoked" in out
    assert "Declared job permissions:" in out
    assert "deploy: id-token: write" in out
    assert "Reusable workflows:" in out
    assert "acme/reusable/.github/workflows/deploy.yml@v1" in out


def test_resolves_yaml_merge_keys_and_rejects_duplicates(tmp_path: Path) -> None:
    merged = tmp_path / "merged.yml"
    merged.write_text(
        """
x-defaults: &defaults
  permissions:
    contents: read
  runs-on: ubuntu-latest
jobs:
  build:
    <<: *defaults
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
""",
        encoding="utf-8",
    )
    report = analyze_workflow(merged)
    assert report.job_permissions == {"build": {"contents": "read"}}
    assert report.jobs_without_explicit_permissions == []

    dup = tmp_path / "dup.yml"
    dup.write_text("permissions:\n  contents: read\n  contents: write\njobs: {}\n", encoding="utf-8")
    try:
        analyze_workflow(dup)
    except ValueError as error:
        assert "duplicate YAML key" in str(error)
    else:
        raise AssertionError("duplicate YAML key was accepted")


def test_rejects_explicit_null_steps(tmp_path: Path) -> None:
    workflow = tmp_path / "null_steps.yml"
    workflow.write_text("jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps: null\n", encoding="utf-8")
    try:
        analyze_workflow(workflow)
    except TypeError as error:
        assert "steps value" in str(error)
    else:
        raise AssertionError("explicit steps: null was accepted")


