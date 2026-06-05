# CLI reference

```bash
allure-downloader <command> [options]
uv run allure-downloader <command> [options]   # no venv activation needed
```

---

## Commands

### `launches` — list test runs for a project

```bash
allure-downloader launches --project-id <ID> [options]
```

| Option | Description |
|---|---|
| `--project-id ID` | **(required)** Allure TestOps project ID |
| `--limit N` | Return at most N launches |
| `--output {console,csv,json}` | Output format (default: `console`) |
| `--file PATH` | Destination file (required for `csv` / `json`) |

**Examples:**

```bash
# Print table to console
allure-downloader launches --project-id 1

# Most recent 10 launches
allure-downloader launches --project-id 1 --limit 10

# Export to CSV
allure-downloader launches --project-id 1 --output csv --file launches.csv

# Export to JSON
allure-downloader launches --project-id 1 --output json --file launches.json
```

---

### `results` — fetch test results for a launch

```bash
allure-downloader results --launch-id <ID> [options]
```

| Option | Description |
|---|---|
| `--launch-id ID` | **(required)** Allure TestOps launch ID |
| `--status STATUSES` | Comma-separated status filter (see below) |
| `--limit N` | Return at most N results (applied after status filter) |
| `--output {console,csv,json}` | Output format (default: `console`) |
| `--file PATH` | Destination file (required for `csv` / `json`) |

Valid status values: `passed` · `failed` · `broken` · `skipped` · `unknown`

**Examples:**

```bash
# All results for a launch
allure-downloader results --launch-id 42

# Only failures
allure-downloader results --launch-id 42 --status failed

# Failures and broken tests
allure-downloader results --launch-id 42 --status failed,broken

# First 20 failures, export to CSV
allure-downloader results --launch-id 42 --status failed --limit 20 --output csv --file results.csv

# Export all results to JSON
allure-downloader results --launch-id 42 --output json --file results.json
```

---

### `execution` — execution steps for a single test result

```bash
allure-downloader execution --result-id <ID> [options]
```

| Option | Description |
|---|---|
| `--result-id ID` | **(required)** Allure TestOps test-result ID |
| `--limit N` | Return at most N top-level steps |
| `--output {console,json}` | Output format (default: `console`; CSV not supported) |
| `--file PATH` | Destination file (required for `json`) |

Steps are printed as a recursive indented tree on the console.

**Examples:**

```bash
# Print step tree to console
allure-downloader execution --result-id 9001

# Export full step tree to JSON
allure-downloader execution --result-id 9001 --output json --file steps.json
```

---

### `defect` — defects linked to a test result

```bash
allure-downloader defect --result-id <ID> [options]
```

| Option | Description |
|---|---|
| `--result-id ID` | **(required)** Allure TestOps test-result ID |
| `--output {console,csv,json}` | Output format (default: `console`) |
| `--file PATH` | Destination file (required for `csv` / `json`) |

**Examples:**

```bash
# Print defects to console
allure-downloader defect --result-id 9001

# Export to JSON
allure-downloader defect --result-id 9001 --output json --file defects.json
```

---

### `jobrun` — job runs for a project or a single job run

```bash
allure-downloader jobrun --project-id <ID> [options]
allure-downloader jobrun --job-run-id <ID> [options]
```

`--project-id` and `--job-run-id` are mutually exclusive.

| Option | Description |
|---|---|
| `--project-id ID` | List all job runs for this project |
| `--job-run-id ID` | Fetch a single job run by its ID |
| `--limit N` | Return at most N items (only with `--project-id`) |
| `--output {console,csv,json}` | Output format (default: `console`) |
| `--file PATH` | Destination file (required for `csv` / `json`) |

**Examples:**

```bash
# List all job runs for a project
allure-downloader jobrun --project-id 1

# Most recent 5 job runs
allure-downloader jobrun --project-id 1 --limit 5

# Fetch a single job run by ID
allure-downloader jobrun --job-run-id 77

# Export all job runs to JSON
allure-downloader jobrun --project-id 1 --output json --file jobruns.json
```

---

### `search` — search using RQL

```bash
allure-downloader search --project-id <ID> --rql <EXPR> [options]
```

| Option | Description |
|---|---|
| `--project-id ID` | **(required)** Allure TestOps project ID |
| `--rql EXPR` | **(required)** RQL expression |
| `--target {results,launches}` | What to search (default: `results`) |
| `--limit N` | Return at most N items |
| `--output {console,csv,json}` | Output format (default: `console`) |
| `--file PATH` | Destination file (required for `csv` / `json`) |

**Examples:**

```bash
# Failed test results
allure-downloader search --project-id 1 --rql 'status="failed"'

# Flaky tests
allure-downloader search --project-id 1 --rql 'flaky=true'

# Launches tagged "smoke"
allure-downloader search --project-id 1 --rql 'tag="smoke"' --target launches

# Export search results to CSV
allure-downloader search --project-id 1 --rql 'status="failed"' \
    --output csv --file failed.csv
```

---

## Common connection flags

These flags apply to all commands and override the corresponding environment
variables (or `.env` file entries):

| Flag | Overrides | Description |
|---|---|---|
| `--url URL` | `ALLURE_URL` | Allure TestOps base URL |
| `--token TOKEN` | `ALLURE_TOKEN` | Personal API token |
| `--oauth2` | `ALLURE_OAUTH2` | Exchange token for an OAuth2 Bearer token |

**Example — credentials via flags (no `.env` file needed):**

```bash
allure-downloader launches --project-id 1 \
    --url https://allure.example.com \
    --token my-api-token
```

---

## Verbose / debug logging

Add `--verbose` (or `-v`) to any command to enable `DEBUG`-level logging,
including every HTTP request URL and pagination progress:

```bash
allure-downloader launches --project-id 1 --verbose
```
