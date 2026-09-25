"""Validate fixed revisions and the precise before/after regression result."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

BASELINE_SHA = "0e24d94e36839eb3ec8dcf1fd843c107bc534a3f"
PATCH_SHA = "d28bf0041d8231db0b4524d8fe056ddcbe35c199"
TEST_FILE = "tests/test_blacken_docs.py"
EXPECTED_FAILURES = {
    f"{TEST_FILE}::test_integration_target_version_config[black-target]",
    f"{TEST_FILE}::test_integration_target_version_from_requires_python",
    f"{TEST_FILE}::test_integration_target_version_common_project_root",
    f"{TEST_FILE}::test_integration_target_version_invalid_config[invalid-toml]",
    f"{TEST_FILE}::test_integration_target_version_invalid_config[target-not-list]",
    f"{TEST_FILE}::test_integration_target_version_invalid_config[unknown-target]",
    f"{TEST_FILE}::test_integration_target_version_invalid_config[non-string-target]",
}


def git(directory: Path, *arguments: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(directory), *arguments], text=True
    ).strip()


def require_revision(directory: Path, revision: str) -> None:
    actual = git(directory, "rev-parse", "HEAD")
    if actual != revision:
        raise RuntimeError(f"{directory}: expected {revision}, found {actual}")
    if git(directory, "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError(f"{directory}: tracked files are not clean")


def run_suite(
    directory: Path,
    label: str,
    expected_total: int,
    expected_failures: set[str],
) -> str:
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("uv is required")
    prefix = [uv, "run", "--locked", "--group", "test", "--python", "3.12", "python"]
    subprocess.run(
        [
            *prefix,
            "-c",
            "from pathlib import Path; import blacken_docs; "
            "assert Path(blacken_docs.__file__).resolve() == "
            "Path('src/blacken_docs/__init__.py').resolve(), blacken_docs.__file__",
        ],
        cwd=directory,
        check=True,
    )
    with tempfile.TemporaryDirectory(prefix="blacken-docs-442-") as temporary:
        report = Path(temporary) / "junit.xml"
        print(f"\nRunning {label} in {directory}", flush=True)
        result = subprocess.run(
            [
                *prefix,
                "-W",
                "error::ResourceWarning",
                "-W",
                "error::DeprecationWarning",
                "-W",
                "error::PendingDeprecationWarning",
                "-m",
                "pytest",
                "tests",
                "-q",
                "--junitxml",
                str(report),
                "-o",
                "junit_family=xunit1",
            ],
            cwd=directory,
            check=False,
        )
        expected_exit = 1 if expected_failures else 0
        if result.returncode != expected_exit:
            raise RuntimeError(
                f"{label}: expected exit {expected_exit}, got {result.returncode}"
            )
        if not report.is_file():
            raise RuntimeError(f"{label}: pytest did not produce a JUnit report")
        root = ET.parse(report).getroot()
        cases = root.findall(".//testcase")
        failures = {
            f"{Path(case.attrib['file']).as_posix()}::{case.attrib['name']}"
            for case in cases
            if case.find("failure") is not None
        }
        errors = root.findall(".//error")
        skips = root.findall(".//skipped")
        if len(cases) != expected_total or errors or skips:
            raise RuntimeError(
                f"{label}: expected {expected_total} cases, zero errors/skips; "
                f"got {len(cases)} cases, {len(errors)} errors, {len(skips)} skips"
            )
        if failures != expected_failures or len(root.findall(".//failure")) != len(
            expected_failures
        ):
            raise RuntimeError(
                f"{label}: unexpected failed test IDs.\n"
                f"Expected: {sorted(expected_failures)}\nActual: {sorted(failures)}"
            )
    passed = expected_total - len(expected_failures)
    outcome = f"{label}: {passed} passed, {len(failures)} expected failures, exit {expected_exit}"
    print(outcome, flush=True)
    for nodeid in sorted(failures):
        print(f"  EXPECTED FAILURE: {nodeid}", flush=True)
    return outcome


def write_summary(outcomes: list[str], error: str | None) -> None:
    lines = [
        "## Issue #442: fixed-revision regression evidence",
        "",
        f"- Original source: `{BASELINE_SHA}` (adamchainz/blacken-docs).",
        f"- Proposed source: `{PATCH_SHA}` (YS-OH-CORE/blacken-docs).",
        f"- Verification workflow revision: `{os.environ.get('GITHUB_SHA', 'local dry run')}`.",
        "- The workflow and verification script live on a separate validation branch.",
        "  Product code is checked out at the exact revisions above in separate directories.",
        "- Dependencies come from each revision's uv.lock; Python 3.12 is used here.",
        "- Expected failures require exit 1, all 92 collected tests, zero errors/skips,",
        "  and the exact seven failed test IDs listed below; any other result fails this job.",
        "",
        "### Observed results",
        "",
        *[f"- {outcome}" for outcome in outcomes],
    ]
    if error:
        lines.append(f"- **Verification stopped:** {error}")
    lines.extend(
        [
            "",
            "### Required regression failures on the original production code",
            "",
            *[f"- `{nodeid}`" for nodeid in sorted(EXPECTED_FAILURES)],
            "",
            "Prepared by Youngseok Oh (YS-OH-CORE) with Codex assistance. These are automated",
            "test results, not evidence of maintainer acceptance or use in a deployed project.",
            "No coverage artifacts or dependency caches are uploaded by this workflow.",
            "",
            "한국어: 원본과 제안 커밋을 고정하여 원본 통과 → 정확한 회귀 실패 → 수정본 통과를",
            "검사합니다. AI 도움을 받아 작성했으며, 실제 사용이나 유지관리자 수락은 확인하지 않았습니다.",
        ]
    )
    summary = "\n".join(lines) + "\n"
    print(summary)
    destination = os.environ.get("GITHUB_STEP_SUMMARY")
    if destination:
        with Path(destination).open("a", encoding="utf-8") as stream:
            stream.write(summary)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", required=True, type=Path)
    parser.add_argument("--patched", required=True, type=Path)
    args = parser.parse_args()
    original = args.original.resolve()
    patched = args.patched.resolve()
    if original == patched:
        parser.error("original and patched checkouts must be separate")
    outcomes = []
    error = None
    try:
        require_revision(original, BASELINE_SHA)
        require_revision(patched, PATCH_SHA)
        outcomes.append(run_suite(original, "Original suite", 76, set()))
        test_file = original / TEST_FILE
        original_tests = test_file.read_bytes()
        try:
            test_file.write_bytes((patched / TEST_FILE).read_bytes())
            changed = git(original, "diff", "--name-only").splitlines()
            if changed != [TEST_FILE]:
                raise RuntimeError(
                    f"Regression overlay modified unexpected files: {changed}"
                )
            outcomes.append(
                run_suite(
                    original,
                    "Original source plus PR regression tests",
                    92,
                    EXPECTED_FAILURES,
                )
            )
        finally:
            test_file.write_bytes(original_tests)
        require_revision(original, BASELINE_SHA)
        require_revision(patched, PATCH_SHA)
        outcomes.append(run_suite(patched, "Proposed source and tests", 92, set()))
    except Exception as exception:
        error = str(exception)
        raise
    finally:
        write_summary(outcomes, error)


if __name__ == "__main__":
    main()
