from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class ActionUse:
    job: str
    step: str
    reference: str


@dataclass(frozen=True)
class ReusableWorkflowUse:
    job: str
    reference: str


@dataclass(frozen=True)
class WorkflowReport:
    path: str
    workflow_permissions: dict[str, str]
    job_permissions: dict[str, dict[str, str]]
    jobs_without_explicit_permissions: list[str]
    actions: list[ActionUse]
    reusable_workflows: list[ReusableWorkflowUse]
    workflow_permissions_declared: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "workflow_permissions_declared": self.workflow_permissions_declared,
            "workflow_permissions": self.workflow_permissions,
            "job_permissions": self.job_permissions,
            "jobs_without_explicit_permissions": self.jobs_without_explicit_permissions,
            "actions": [asdict(action) for action in self.actions],
            "reusable_workflows": [asdict(workflow) for workflow in self.reusable_workflows],
        }


_VALID_PERMISSION_LEVELS = {"read", "write", "none"}


class _UniqueKeySafeLoader(yaml.SafeLoader):
    pass


def _construct_unique_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    seen: set[Any] = set()
    for key_node, _ in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            continue
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise ValueError(f"duplicate YAML key: {key!r}")
        seen.add(key)
    loader.flatten_mapping(node)
    return loader.construct_mapping(node, deep=deep)


_UniqueKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


def _load_workflow(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        document = yaml.load(handle, Loader=_UniqueKeySafeLoader)
    if not isinstance(document, dict):
        raise TypeError(f"{path} must contain a YAML mapping")
    if True in document:
        if "on" in document:
            raise ValueError(f"{path} has duplicate YAML key: 'on'")
        document["on"] = document.pop(True)
    return document


def _parse_permissions(value: Any, path: Path, scope: str) -> dict[str, str]:
    if value == "read-all":
        return {"*": "read"}
    if value == "write-all":
        return {"*": "write"}
    if isinstance(value, dict):
        parsed: dict[str, str] = {}
        for key, level in value.items():
            if not isinstance(key, str) or not isinstance(level, str):
                raise TypeError(f"{path} has non-string {scope} permission entry")
            if level not in _VALID_PERMISSION_LEVELS:
                raise ValueError(f"{path} has invalid {scope} permission level {level!r}")
            parsed[key] = level
        return parsed
    raise TypeError(f"{path} has invalid {scope} permissions")


def analyze_workflow(path: Path) -> WorkflowReport:
    document = _load_workflow(path)
    workflow_permissions_declared = "permissions" in document
    workflow_permissions = (
        _parse_permissions(document["permissions"], path, "workflow-level")
        if workflow_permissions_declared
        else {}
    )

    jobs = document.get("jobs")
    if not isinstance(jobs, dict):
        raise TypeError(f"{path} has a jobs value that is not a mapping")

    actions: list[ActionUse] = []
    reusable_workflows: list[ReusableWorkflowUse] = []
    job_permissions: dict[str, dict[str, str]] = {}
    missing_permissions: list[str] = []
    for job_name, job in jobs.items():
        if not isinstance(job, dict):
            raise TypeError(f"{path} has a job value that is not a mapping")
        if "permissions" not in job:
            missing_permissions.append(str(job_name))
        else:
            job_permissions[str(job_name)] = _parse_permissions(
                job.get("permissions"), path, f"job {job_name!r}"
            )
        if "uses" in job:
            if not isinstance(job["uses"], str) or not job["uses"].strip():
                raise TypeError(
                    f"{path} has an invalid reusable workflow reference in job {job_name!r}"
                )
            reusable_workflows.append(
                ReusableWorkflowUse(job=str(job_name), reference=job["uses"].strip())
            )
        if "steps" in job:
            steps = job["steps"]
            if not isinstance(steps, list):
                raise TypeError(f"{path} has a job {job_name!r} steps value that is not a list")
        else:
            steps = []
        for index, step in enumerate(steps, start=1):
            if not isinstance(step, dict):
                raise TypeError(f"{path} has a non-mapping step in job {job_name!r}")
            if "uses" not in step:
                continue
            if not isinstance(step["uses"], str) or not step["uses"].strip():
                raise TypeError(f"{path} has an invalid step uses value in job {job_name!r}")
            actions.append(
                ActionUse(
                    job=str(job_name),
                    step=str(step.get("name") or f"step-{index}"),
                    reference=step["uses"].strip(),
                )
            )

    return WorkflowReport(
        path=str(path),
        workflow_permissions=workflow_permissions,
        job_permissions=job_permissions,
        jobs_without_explicit_permissions=missing_permissions,
        actions=actions,
        reusable_workflows=reusable_workflows,
        workflow_permissions_declared=workflow_permissions_declared,
    )

