# Using allure-downloader as a library

The package exposes three layers with increasing convenience.
Pick the one that fits your use case.

| Layer | Class | When to use |
|---|---|---|
| 1 | `AllureService` | Most projects — high-level, context manager, built-in filtering |
| 2 | `AllureClient` | Need fine-grained control, custom sort/params, reuse session |
| 3 | `AsyncAllureClient` | asyncio projects (FastAPI, aiohttp, …) |

---

## Layer 1 — `AllureService` (recommended)

`AllureService` wraps the HTTP client and provides built-in `limit` / `status`
filtering on every method. It reads credentials automatically from environment
variables or a `.env` file.

### Constructors

```python
from allure_downloader import AllureService

# From environment / .env (ALLURE_URL, ALLURE_TOKEN)
svc = AllureService.from_env()

# Explicit credentials
svc = AllureService(
    url="https://allure.example.com",
    token="my-api-token",
    # oauth2=True,        # exchange token for Bearer
    # page_size=50,
    # timeout=60,
    # verify_ssl=False,
)

# From a Settings object
from allure_downloader.config import Settings
svc = AllureService.from_settings(Settings())
```

Use as a context manager to close the session automatically:

```python
with AllureService.from_env() as svc:
    ...
# session closed here
```

### Launches

```python
with AllureService.from_env() as svc:
    # All launches for a project (most recent first)
    launches = svc.get_launches(project_id=1)

    # Limit results
    launches = svc.get_launches(project_id=1, limit=5)

    # Single launch by ID
    launch = svc.get_launch(launch_id=42)

    # Search by RQL expression
    nightly = svc.search_launches(project_id=1, rql='tag="nightly"', limit=10)

    for launch in launches:
        print(launch.id, launch.name, launch.created_date)
```

### Test results

```python
with AllureService.from_env() as svc:
    # All results for a launch
    results = svc.get_results(launch_id=42)

    # Filter by status (comma-separated, applied before limit)
    failures = svc.get_results(launch_id=42, status="failed,broken")
    failures = svc.get_results(launch_id=42, status="failed,broken", limit=50)

    # Single result by ID
    result = svc.get_result(result_id=9001)

    # Search by RQL
    flaky = svc.search_results(project_id=1, rql='flaky=true', status="failed")

    for r in failures:
        print(f"[{r.status}] {r.name} ({r.duration_ms}ms)")
        if r.message:
            print(f"  {r.message}")
```

### Execution steps

```python
with AllureService.from_env() as svc:
    steps = svc.get_execution(result_id=9001)

    for step in steps:
        print(f"[{step.status}] {step.name}")
        for child in step.steps:           # steps are recursive
            print(f"  [{child.status}] {child.name}")
```

### Defects

```python
with AllureService.from_env() as svc:
    defects = svc.get_defects(result_id=9001)   # list[Defect], empty if none

    for defect in defects:
        print(defect.id, defect.name, "closed" if defect.closed else "open")
```

### Job runs

```python
with AllureService.from_env() as svc:
    # All job runs for a project (most recent first)
    job_runs = svc.get_job_runs(project_id=1)

    # Limit results
    job_runs = svc.get_job_runs(project_id=1, limit=10)

    # Single job run by ID
    job_run = svc.get_job_run(job_run_id=77)

    for jr in job_runs:
        print(jr.id, jr.status, jr.build_url)
```

### `AllureService` method reference

| Method | Parameters | Returns |
|---|---|---|
| `get_launches(project_id)` | `limit`, `sort` | `list[Launch]` |
| `get_launch(launch_id)` | — | `Launch` |
| `search_launches(project_id, rql)` | `limit`, `sort` | `list[Launch]` |
| `get_results(launch_id)` | `status`, `limit`, `sort` | `list[TestResult]` |
| `get_result(result_id)` | — | `TestResult` |
| `search_results(project_id, rql)` | `status`, `limit`, `sort` | `list[TestResult]` |
| `get_execution(result_id)` | `limit` | `list[ExecutionStep]` |
| `get_defects(result_id)` | — | `list[Defect]` |
| `get_job_runs(project_id)` | `limit`, `sort` | `list[JobRun]` |
| `get_job_run(job_run_id)` | — | `JobRun` |

`status` accepts a comma-separated string: `"failed"`, `"failed,broken"`, etc.
Valid values: `passed` · `failed` · `broken` · `skipped` · `unknown`.

---

## Layer 2 — `AllureClient`

Use `AllureClient` when you need full control over API calls — custom sort expressions,
extra query parameters, or when you want to pass the client across multiple subsystems.

All public methods return typed model objects. Pagination is handled transparently.

### Constructors

Same pattern as `AllureService`:

```python
from allure_downloader import AllureClient
from allure_downloader.config import Settings

client = AllureClient.from_settings(Settings())
# or
client = AllureClient(base_url="https://allure.example.com", api_token="token")
```

### Launches

```python
with AllureClient.from_settings(Settings()) as client:
    launches = client.get_launches(project_id=1)                     # list[Launch]
    launches = client.get_launches(project_id=1, sort="name,asc")    # custom sort
    launch   = client.get_launch(launch_id=42)                       # Launch
    found    = client.search_launches(project_id=1, rql='tag="smoke"')  # list[Launch]
```

### Test results

```python
with AllureClient.from_settings(Settings()) as client:
    results = client.get_test_results(launch_id=42)                  # list[TestResult]
    result  = client.get_test_result(result_id=9001)                 # TestResult
    found   = client.search_test_results(                            # list[TestResult]
        project_id=1,
        rql='status="failed" and duration > 5000',
    )
```

### Execution steps

```python
with AllureClient.from_settings(Settings()) as client:
    steps = client.get_test_result_execution(result_id=9001)         # list[ExecutionStep]
```

### Job runs

```python
with AllureClient.from_settings(Settings()) as client:
    job_runs = client.get_job_runs(project_id=1)                     # list[JobRun]
    job_run  = client.get_job_run(job_run_id=77)                     # JobRun
    print(job_run.status, job_run.build_url)
```

### Filtering & exporting with `DataProcessor`

```python
from allure_downloader import AllureClient, DataProcessor
from allure_downloader.config import Settings

with AllureClient.from_settings(Settings()) as client:
    results = client.get_test_results(launch_id=42)

# Filter in-memory
failures = DataProcessor.filter_by_status(results, ["failed", "broken"])

# Print aligned ASCII table to stdout
DataProcessor.print_table(failures)

# Save to CSV — all fields
DataProcessor.to_csv(failures, "failures.csv")

# Save to CSV — selected fields only
DataProcessor.to_csv(failures, "failures.csv", fields=["id", "name", "status", "duration_ms"])

# Save to JSON
DataProcessor.to_json(failures, "failures.json")
```

### OAuth2 Bearer token exchange

```python
client = AllureClient(
    base_url="https://allure.example.com",
    api_token="my-api-token",
    oauth2=True,   # exchanges api_token for a short-lived Bearer token on init
)
```

### `AllureClient` method reference

| Method | Parameters | Returns |
|---|---|---|
| `get_launches(project_id)` | `sort`, `**extra_params` | `list[Launch]` |
| `get_launch(launch_id)` | — | `Launch` |
| `search_launches(project_id, rql)` | `sort`, `**extra_params` | `list[Launch]` |
| `get_test_results(launch_id)` | `sort`, `**extra_params` | `list[TestResult]` |
| `get_test_result(result_id)` | — | `TestResult` |
| `search_test_results(project_id, rql)` | `sort`, `**extra_params` | `list[TestResult]` |
| `get_test_result_execution(result_id)` | — | `list[ExecutionStep]` |
| `get_test_result_defects(result_id)` | — | `list[Defect]` |
| `get_job_runs(project_id)` | `sort`, `**extra_params` | `list[JobRun]` |
| `get_job_run(job_run_id)` | — | `JobRun` |

`**extra_params` are forwarded as additional query-string parameters to the API.

---

## Layer 3 — `AsyncAllureClient`

For projects built on `asyncio`. Requires the `async` optional dependency:

```bash
pip install "allure-downloader[async]"
# or
uv add "allure-downloader[async]"
```

### Basic usage

```python
import asyncio
from allure_downloader.client.async_http import AsyncAllureClient
from allure_downloader.config import Settings

async def main() -> None:
    async with AsyncAllureClient.from_settings(Settings()) as client:
        launches = await client.get_launches(project_id=1)
        results  = await client.get_test_results(launch_id=launches[0].id)
        failures = [r for r in results if r.status in ("failed", "broken")]
        print(f"{launches[0].name}: {len(failures)} failure(s)")

asyncio.run(main())
```

### Parallel fetching

```python
import asyncio
from allure_downloader.client.async_http import AsyncAllureClient
from allure_downloader.config import Settings

async def get_failures(client: AsyncAllureClient, launch_id: int):
    results = await client.get_test_results(launch_id=launch_id)
    return [r for r in results if r.status == "failed"]

async def main() -> None:
    async with AsyncAllureClient.from_settings(Settings()) as client:
        launches = await client.get_launches(project_id=1, limit=10)

        # Fetch all launches in parallel
        per_launch = await asyncio.gather(
            *[get_failures(client, l.id) for l in launches]
        )

        for launch, failures in zip(launches, per_launch):
            print(f"{launch.name}: {len(failures)} failure(s)")

asyncio.run(main())
```

`AsyncAllureClient` has the same method signatures as `AllureClient` — every method
is `async` and must be awaited. This includes `get_job_runs` and `get_job_run`:

```python
async with AsyncAllureClient.from_settings(Settings()) as client:
    job_runs = await client.get_job_runs(project_id=1)
    job_run  = await client.get_job_run(job_run_id=77)
```

---

## Data models

All three clients return the same dataclass models.

### `Launch`

```python
launch.id                 # int
launch.project_id         # int
launch.name               # str
launch.closed             # bool
launch.created_date       # str | None  — ISO-8601 UTC, e.g. "2024-06-01T00:00:00Z"
launch.last_modified_date # str | None  — ISO-8601 UTC
launch.created_by         # str | None
launch.last_modified_by   # str | None
launch.build_order        # int | None
launch.test_pack_id       # int | None
launch.raw                # dict  — original API response (excluded from repr/eq)

launch.as_dict()          # -> dict without raw, suitable for export
```

### `TestResult`

```python
result.id                 # int
result.project_id         # int
result.launch_id          # int
result.test_case_id       # int | None
result.name               # str
result.full_name          # str | None  — fully-qualified name (class#method)
result.status             # str  — "passed" | "failed" | "broken" | "skipped" | "unknown"
result.message            # str | None  — short failure message
result.trace              # str | None  — full stack trace
result.start              # str | None  — ISO-8601 UTC
result.stop               # str | None  — ISO-8601 UTC
result.duration_ms        # int | None
result.description        # str | None
result.expected_result    # str | None
result.raw                # dict  — original API response

result.as_dict()          # -> dict without raw
```

### `ExecutionStep`

Steps are recursive: each step may contain child steps in `.steps`.

```python
step.name                 # str
step.status               # str
step.start                # str | None  — ISO-8601 UTC
step.stop                 # str | None  — ISO-8601 UTC
step.duration_ms          # int | None
step.log_level            # str | None
step.steps                # list[ExecutionStep]  — child steps
step.attachments          # list[dict]           — attachment metadata

step.as_dict()            # -> dict, recursive
```

### `Defect`

```python
defect.id                 # int
defect.name               # str
defect.closed             # bool
defect.raw                # dict  — original API response

defect.as_dict()          # -> dict without raw
```

### `JobRun`

Represents a single CI/CD job run that produced a launch.

```python
job_run.id                 # int
job_run.project_id         # int
job_run.job_id             # int  — identifier of the parent job
job_run.launch_id          # int | None  — associated launch
job_run.status             # str  — e.g. "DONE", "STARTED", "ERROR"
job_run.external_id        # str | None  — CI build identifier
job_run.build_url          # str | None  — URL to the CI build
job_run.created_date       # str | None  — ISO-8601 UTC
job_run.last_modified_date # str | None  — ISO-8601 UTC
job_run.created_by         # str | None
job_run.last_modified_by   # str | None
job_run.raw                # dict  — original API response

job_run.as_dict()          # -> dict without raw
```

---

## Exception handling

```python
from allure_downloader.exceptions import AllureAPIError, AllureAuthError

try:
    launches = client.get_launches(project_id=1)
except AllureAuthError as e:
    # Raised on HTTP 401 or 403
    print(f"Authentication failed ({e.status_code}): check your token")
except AllureAPIError as e:
    # Raised on any other non-2xx response
    print(f"API error {e.status_code} at {e.url}: {e}")
```

Both exceptions carry:

| Attribute | Type | Description |
|---|---|---|
| `status_code` | `int` | HTTP status code |
| `url` | `str` | Request URL |
| `message` | `str` | Human-readable detail from the API response |
