# ActionScope

**Offline, Explainable GitHub Actions Permission & Dependency Surface Auditor**

![ActionScope terminal demo](assets/demo.svg)

`actionscope` produces a deterministic, explainable report of the security-relevant surface inside GitHub Actions workflow files—covering declared workflow token permissions, job-level permission overrides, jobs that inherit top-level permissions, third-party action references, and reusable workflow calls.

It runs completely offline without executing workflow code or resolving remote actions, making it safe for local security reviews and fail-closed CI pipelines.

## How ActionScope Compares

| Capability | `actionscope` | YAML Linters (`actionlint`) | Full Remote Graph Scanners |
| :--- | :---: | :---: | :---: |
| **100% offline & fail-closed** | Yes (zero network calls) | Yes | Often requires GitHub API tokens |
| **Permission inheritance breakdown** | Yes (workflow vs job vs inherited) | Partial | Varies |
| **Reusable workflow & action inventory** | Yes (`--json` + human report) | Syntax focus | Yes |
| **YAML merge-key & duplicate-key rejection** | Yes (strict parser) | Partial | Varies |
| **Dependencies** | **1** (`PyYAML` only) | Go binary | Heavy runtime |

## Why ActionScope?

GitHub Actions workflows are a frequent software supply-chain entry point:
- Overly broad top-level permissions silently inherited by every job in a workflow
- Mutable third-party action references (such as `owner/repo/action@main` instead of full commit SHAs)
- Unaudited reusable workflow calls (`uses: org/repo/.github/workflows/...`) hidden across multi-job YAML files

`actionscope` extracts these surfaces into a structured, human-readable or machine-readable (`--json`) audit report so reviewers can verify least-privilege boundaries quickly.

## Architecture

```mermaid
flowchart LR
    A[Workflow YAML<br/>.github/workflows/*.yml] --> B[Local Offline Parser]
    B --> C[Permission Inheritance Analyzer<br/>Workflow-Level vs Job-Level]
    B --> D[External Surface Extractor<br/>Third-Party Actions &amp; Reusable Workflows]
    C --> E[Explainable CLI Report]
    D --> E
    E --> F[Structured JSON Output<br/>CI Annotations &amp; Policy Gates]
```

## What It Reports

| Surface | Description |
| :--- | :--- |
| **Workflow-Level Permissions** | Top-level permission grants declared on the workflow |
| **Job-Level Overrides** | Explicit per-job permission blocks that narrow or widen access |
| **Inherited Job Permissions** | Jobs that omit explicit permissions and inherit workflow defaults |
| **Third-Party Actions** | External `uses:` action references (highlighting mutable refs like `@main`) |
| **Reusable Workflows** | Cross-repository or local reusable workflow calls |

## Installation & Usage

```bash
python -m pip install -e '.[dev]'

# Human-readable workflow surface report
actionscope .github/workflows/ci.yml

# Machine-readable JSON output for CI annotations and policy checks
actionscope --json .github/workflows/ci.yml
```

## Security Scope & Design Boundaries

- **Offline & Fail-Closed:** Reads workflow YAML locally without network access, without executing workflow steps, and without fetching remote action repositories.
- **Audit Aid, Not a Proof:** `actionscope` is intentionally a focused reporting tool—not a replacement for YAML linters, secret scanners, or full provenance verification. Mutable references such as `owner/repo/action@main` are surfaced explicitly for review.

## Development & Testing

```bash
pytest
ruff check .
```

## Contributing & Security

- See [CONTRIBUTING.md](CONTRIBUTING.md) for pull request guidelines.
- See [SECURITY.md](SECURITY.md) for reporting vulnerabilities.
- See [CHANGELOG.md](CHANGELOG.md) for release history.

## License

Released under the [MIT License](LICENSE).
