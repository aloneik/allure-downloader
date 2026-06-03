# allure-downloader

Python tool for fetching test-run and test-result data from [Allure TestOps](https://qameta.io/allure-testops/) via its REST API.

## Features

- **Launches** — list, fetch, and search test runs by project
- **Test results** — fetch all results for a launch, filter by status, search by RQL
- **Execution steps** — full recursive step tree with attachments for any test result
- **Defects** — fetch all defects linked to a test result
- **Export** — console table, CSV, or JSON output
- **Library & CLI** — use as an installable command-line tool or import as a Python package
- **Auth** — direct `Api-Token` header or OAuth2 Bearer token exchange

---

## Project structure

```
allure_downloader/
+-- src/
│   L-- allure_downloader/
│       +-- __init__.py                 # top-level exports
│       +-- py.typed                    # PEP 561 marker
│       +-- exceptions.py               # AllureAPIError, AllureAuthError
│       +-- config.py                   # Settings (pydantic-settings, ALLURE_* env vars)
│       +-- service.py                  # AllureService — high-level facade
│       +-- client/
│       │   +-- http.py                 # AllureClient — sync HTTP, auth, pagination
│       │   L-- async_http.py           # AsyncAllureClient — async client (requires httpx)
│       +-- models/
│       │   +-- launch.py               # Launch dataclass
│       │   +-- test_result.py          # TestResult dataclass
│       │   +-- execution.py            # ExecutionStep dataclass (recursive)
│       │   L-- defect.py               # Defect dataclass
│       +-- processors/
│       │   L-- data_processor.py       # DataProcessor — filter, table, CSV, JSON
│       L-- cli/
│           L-- commands.py             # argparse CLI + main() entry point
+-- tests/
│   +-- conftest.py
│   +-- test_client.py
│   +-- test_models.py
│   L-- test_processors.py
+-- .env.example
+-- .gitignore
+-- .python-version                     # pins Python 3.13 for uv
+-- pyproject.toml
L-- uv.lock                             # reproducible dependency lock
```

---

## Installation

[uv](https://docs.astral.sh/uv/) is the recommended way to manage this project.

```bash
# 1. Install uv
#    Windows:    powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
#    macOS/Linux: curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Clone and set up
git clone <repo-url>
cd allure_downloader
uv sync          # creates .venv, installs all deps, honours uv.lock
```

**Without uv** (standard pip):
```bash
pip install -e .                  # runtime only
pip install -e ".[dev]"           # + pytest, pytest-mock
pip install -e ".[async]"         # + httpx for async support
pip install -e ".[dev,async]"     # everything
```

---

## Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```env
ALLURE_URL=https://allure.example.com
ALLURE_TOKEN=your-api-token-here
```

| Variable | Description | Default |
|---|---|---|
| `ALLURE_URL` | Base URL of the Allure TestOps instance | *(required)* |
| `ALLURE_TOKEN` | Personal API token (User Settings > API Tokens) | *(required)* |
| `ALLURE_OAUTH2` | Set `true` to exchange the token for OAuth2 Bearer | `false` |
| `ALLURE_PAGE_SIZE` | Items per paginated page | `100` |
| `ALLURE_TIMEOUT` | HTTP request timeout (seconds) | `30` |
| `ALLURE_VERIFY_SSL` | Verify TLS certificates | `true` |

All variables can also be passed via `--url` / `--token` / `--oauth2` CLI flags.

---

## CLI

```bash
allure-downloader launches  --project-id 1 --limit 10
allure-downloader results   --launch-id 42 --status failed,broken
allure-downloader execution --result-id 9001
allure-downloader defect    --result-id 9001
allure-downloader search    --project-id 1 --rql 'tag="smoke"' --target launches
```

See [docs/cli.md](docs/cli.md) for the full command reference.

---

## Library usage

```python
from allure_downloader import AllureService

with AllureService.from_env() as svc:
    launches = svc.get_launches(project_id=1, limit=5)
    failures = svc.get_results(launch_id=launches[0].id, status="failed,broken")
    steps    = svc.get_execution(result_id=failures[0].id)
    defects  = svc.get_defects(result_id=failures[0].id)
```

See [docs/library.md](docs/library.md) for the full API reference, including
`AllureClient`, `AsyncAllureClient`, data models, and exception handling.

---

## Development

```bash
uv sync                  # install / update environment from uv.lock
uv run pytest            # run full test suite (39 tests)
uv run pytest -x         # stop on first failure
uv add <package>         # add a runtime dependency
uv add --group dev <pkg> # add a dev-only dependency
uv lock --upgrade        # upgrade all dependencies
```
