"""CLI commands and entry point for allure-downloader.

Sub-commands
------------
launches    List all launches for a project.
results     Fetch all test results for a launch.
execution   Fetch execution steps for a single test result.
jobrun      Fetch job run(s) for a project or a single job run by ID.
search      Search launches or results by RQL expression.

Credentials
-----------
Supply via flags (``--url``, ``--token``) or via environment / ``.env`` file
(``ALLURE_URL``, ``ALLURE_TOKEN``).  All other :class:`~allure_downloader.config.Settings`
fields can be set via environment variables with the ``ALLURE_`` prefix.
"""

from __future__ import annotations

import argparse
import logging
import sys
from typing import List, Sequence, Union

from allure_downloader.client import AllureClient
from allure_downloader.config import Settings
from allure_downloader.exceptions import AllureAPIError, AllureAuthError
from allure_downloader.models import Defect, ExecutionStep, JobRun, Launch, TestResult
from allure_downloader.processors import DataProcessor

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s %(name)s: %(message)s",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_client(args: argparse.Namespace) -> AllureClient:
    """Build an :class:`AllureClient` from CLI flags and/or env/.env values.

    CLI flags take precedence over environment variables.
    """
    # Override env vars with explicit CLI flags before Settings reads them.
    import os
    if args.url:
        os.environ["ALLURE_URL"] = args.url
    if args.token:
        os.environ["ALLURE_TOKEN"] = args.token
    if args.oauth2:
        os.environ["ALLURE_OAUTH2"] = "true"

    try:
        settings = Settings()
    except Exception as exc:
        sys.exit(f"Configuration error: {exc}")

    return AllureClient.from_settings(settings)


def _output(
    data: Sequence[Union[Launch, TestResult, ExecutionStep, Defect, JobRun]],
    args: argparse.Namespace,
) -> None:
    """Route *data* to the output format requested by *args*."""
    fmt = args.output.lower()

    if fmt == "console":
        if data and isinstance(data[0], ExecutionStep):
            _print_execution_steps(data)  # type: ignore[arg-type]
        else:
            DataProcessor.print_table(data)  # type: ignore[arg-type]
    elif fmt == "csv":
        if not args.file:
            sys.exit("Error: --file is required when --output is csv.")
        if data and isinstance(data[0], ExecutionStep):
            sys.exit("Error: CSV is not supported for execution steps — use --output json.")
        DataProcessor.to_csv(data, args.file)  # type: ignore[arg-type]
    elif fmt == "json":
        if not args.file:
            sys.exit("Error: --file is required when --output is json.")
        DataProcessor.to_json(data, args.file)
    else:
        sys.exit(f"Error: Unknown output format '{fmt}'. Valid: console, csv, json.")


def _print_execution_steps(steps: List[ExecutionStep], indent: int = 0) -> None:
    """Recursively print execution steps to stdout."""
    prefix = "  " * indent
    icons = {"passed": "✓", "failed": "✗", "broken": "!", "skipped": "~"}
    for step in steps:
        icon = icons.get(step.status, "?")
        dur = f"  {step.duration_ms}ms" if step.duration_ms is not None else ""
        print(f"{prefix}[{icon}] {step.name}{dur}")
        for att in step.attachments:
            print(f"{prefix}    📎 {att.get('name', att)}")
        if step.steps:
            _print_execution_steps(step.steps, indent + 1)


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------


def cmd_launches(args: argparse.Namespace) -> None:
    client = _build_client(args)
    launches = client.get_launches(project_id=args.project_id)
    if args.limit is not None:
        launches = launches[: args.limit]
    print(f"Fetched {len(launches)} launch(es) for project {args.project_id}.")
    _output(launches, args)


def cmd_results(args: argparse.Namespace) -> None:
    client = _build_client(args)
    results = client.get_test_results(launch_id=args.launch_id)
    total = len(results)

    if args.status:
        statuses = [s.strip() for s in args.status.split(",")]
        results = DataProcessor.filter_by_status(results, statuses)
        print(
            f"Fetched {total} result(s) for launch {args.launch_id}; "
            f"{len(results)} match status filter '{args.status}'."
        )
    else:
        print(f"Fetched {total} result(s) for launch {args.launch_id}.")

    if args.limit is not None:
        results = results[: args.limit]
    _output(results, args)


def cmd_execution(args: argparse.Namespace) -> None:
    client = _build_client(args)
    steps = client.get_test_result_execution(result_id=args.result_id)
    if args.limit is not None:
        steps = steps[: args.limit]
    print(f"Fetched {len(steps)} top-level step(s) for result {args.result_id}.")
    _output(steps, args)


def cmd_defect(args: argparse.Namespace) -> None:
    client = _build_client(args)
    defects = client.get_test_result_defects(result_id=args.result_id)
    if not defects:
        print(f"No defects linked to result {args.result_id}.")
        return
    print(f"Fetched {len(defects)} defect(s) for result {args.result_id}.")
    _output(defects, args)


def cmd_jobrun(args: argparse.Namespace) -> None:
    client = _build_client(args)
    if args.job_run_id is not None:
        job_run = client.get_job_run(job_run_id=args.job_run_id)
        print(f"Fetched job run {job_run.id} (status: {job_run.status}).")
        _output([job_run], args)
    else:
        job_runs = client.get_job_runs(project_id=args.project_id)
        if args.limit is not None:
            job_runs = job_runs[: args.limit]
        print(f"Fetched {len(job_runs)} job run(s) for project {args.project_id}.")
        _output(job_runs, args)


def cmd_search(args: argparse.Namespace) -> None:
    client = _build_client(args)
    target = args.target.lower()

    if target == "launches":
        items: List[Union[Launch, TestResult]] = client.search_launches(
            project_id=args.project_id, rql=args.rql
        )
    elif target == "results":
        items = client.search_test_results(project_id=args.project_id, rql=args.rql)
    else:
        sys.exit(f"Error: Unknown search target '{target}'. Valid: launches, results.")

    if args.limit is not None:
        items = items[: args.limit]
    print(
        f"Search returned {len(items)} {target} for project {args.project_id} "
        f"(rql: {args.rql!r})."
    )
    _output(items, args)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    """Attach shared connection and output flags to *parser*."""
    conn = parser.add_argument_group("connection (override .env / env vars)")
    conn.add_argument(
        "--url",
        metavar="URL",
        default=None,
        help="Allure TestOps base URL. Overrides ALLURE_URL.",
    )
    conn.add_argument(
        "--token",
        metavar="TOKEN",
        default=None,
        help="Allure TestOps API token. Overrides ALLURE_TOKEN.",
    )
    conn.add_argument(
        "--oauth2",
        action="store_true",
        default=False,
        help="Exchange the API token for an OAuth2 Bearer token.",
    )

    out = parser.add_argument_group("output")
    out.add_argument(
        "--output",
        choices=["console", "csv", "json"],
        default="console",
        metavar="{console,csv,json}",
        help="Output format (default: console).",
    )
    out.add_argument(
        "--file",
        metavar="PATH",
        default=None,
        help="Destination file. Required when --output is csv or json.",
    )
    out.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Return at most N items (applied after filtering).",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="allure-downloader",
        description="Fetch test-run and test-result data from Allure TestOps.",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # launches
    p = sub.add_parser("launches", help="List all launches for a project.")
    p.add_argument("--project-id", type=int, required=True, metavar="ID")
    _add_common_args(p)
    p.set_defaults(func=cmd_launches)

    # results
    p = sub.add_parser("results", help="Fetch test results for a launch.")
    p.add_argument("--launch-id", type=int, required=True, metavar="ID")
    p.add_argument(
        "--status",
        metavar="STATUS[,STATUS]",
        default=None,
        help="Comma-separated status filter. Values: passed, failed, broken, skipped, unknown.",
    )
    _add_common_args(p)
    p.set_defaults(func=cmd_results)

    # execution
    p = sub.add_parser("execution", help="Fetch execution steps for a test result.")
    p.add_argument("--result-id", type=int, required=True, metavar="ID")
    _add_common_args(p)
    p.set_defaults(func=cmd_execution)

    # defect
    p = sub.add_parser("defect", help="Fetch the defect linked to a test result.")
    p.add_argument("--result-id", type=int, required=True, metavar="ID")
    _add_common_args(p)
    p.set_defaults(func=cmd_defect)

    # jobrun
    p = sub.add_parser("jobrun", help="Fetch job run(s) for a project or a single job run by ID.")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--project-id", type=int, metavar="ID",
                       help="List all job runs for this project.")
    group.add_argument("--job-run-id", type=int, metavar="ID",
                       help="Fetch a single job run by its ID.")
    _add_common_args(p)
    p.set_defaults(func=cmd_jobrun)

    # search
    p = sub.add_parser("search", help="Search launches or results by RQL.")
    p.add_argument("--project-id", type=int, required=True, metavar="ID")
    p.add_argument("--rql", required=True, metavar="EXPRESSION",
                   help='RQL expression, e.g. \'status="failed"\'.')
    p.add_argument(
        "--target",
        choices=["launches", "results"],
        default="results",
        help="What to search (default: results).",
    )
    _add_common_args(p)
    p.set_defaults(func=cmd_search)

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """CLI entry point registered in ``pyproject.toml``."""
    parser = build_parser()
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        args.func(args)
    except AllureAuthError as exc:
        sys.exit(f"Authentication error: {exc}")
    except AllureAPIError as exc:
        sys.exit(f"API error: {exc}")
    except KeyboardInterrupt:
        sys.exit("\nInterrupted.")


if __name__ == "__main__":
    main()
