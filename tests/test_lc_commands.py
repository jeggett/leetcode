from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from scripts import lc

PROBLEM_URL = "https://leetcode.com/problems/search-insert-position/"


def make_problem(root: Path, language: str, problem_id: str = "0035") -> Path:
    """Create the minimum conventional directory needed for context detection."""
    slug = "search_insert_position"
    directory = root / "src" / ("python" if language == "py" else "typescript")
    directory /= f"p_{problem_id}_{slug}"
    directory.mkdir(parents=True)
    test_name = f"test_{directory.name}.py" if language == "py" else f"{directory.name}.test.ts"
    (directory / test_name).write_text("test", encoding="utf-8")
    return directory


def branch_runner(branch: str) -> subprocess.CompletedProcess[str]:
    """Return a Git runner that only permits the branch lookup used for context."""

    def run(command: Sequence[str], _cwd: Path) -> subprocess.CompletedProcess[str]:
        assert tuple(command) == ("git", "branch", "--show-current")
        return subprocess.CompletedProcess([], 0, f"{branch}\n")

    return run


def test_detects_a_problem_from_caller_directory_before_git(tmp_path: Path) -> None:
    directory = make_problem(tmp_path, "ts")

    context = lc.detect_problem_context(
        tmp_path,
        directory / "nested" / "editor",
        git_run=branch_runner("not-a-problem-branch"),
    )

    assert context is not None
    assert context.language == "ts"
    assert context.problem_id == "0035"
    assert context.directory == directory


def test_detects_only_strict_feature_problem_branches(tmp_path: Path) -> None:
    directory = make_problem(tmp_path, "py")
    outside = tmp_path / "elsewhere"
    outside.mkdir()

    context = lc.detect_problem_context(
        tmp_path,
        outside,
        git_run=branch_runner("feat/p-0035-search-insert-position"),
    )
    assert context is not None
    assert context.language == "py"
    assert context.problem_id == "0035"
    assert context.directory == directory

    assert (
        lc.detect_problem_context(
            tmp_path,
            outside,
            git_run=branch_runner("feature/p-0035-search-insert-position"),
        )
        is None
    )
    assert (
        lc.detect_problem_context(
            tmp_path,
            outside,
            git_run=branch_runner("feat/p-35-search-insert-position"),
        )
        is None
    )


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (
            ("test", "35"),
            (
                "pnpm",
                "run",
                "test:ts",
                "src/typescript/p_0035_search_insert_position/p_0035_search_insert_position.test.ts",
            ),
        ),
        (
            ("test", "py", "35"),
            (
                "pnpm",
                "run",
                "test:py",
                "src/python/p_0035_search_insert_position/test_p_0035_search_insert_position.py",
            ),
        ),
        (("test", "ts"), ("pnpm", "run", "test:ts")),
        (
            (
                "test",
                "src/python/p_0035_search_insert_position/test_p_0035_search_insert_position.py",
            ),
            (
                "pnpm",
                "run",
                "test:py",
                "src/python/p_0035_search_insert_position/test_p_0035_search_insert_position.py",
            ),
        ),
        (
            ("test", "ts", "35", "--watch"),
            (
                "pnpm",
                "run",
                "test:ts:watch",
                "src/typescript/p_0035_search_insert_position/p_0035_search_insert_position.test.ts",
            ),
        ),
        (
            ("submit", "35"),
            ("uv", "run", "python", "-m", "scripts.submission", "ts", "35"),
        ),
        (
            ("submit", "py", "35", "--copy"),
            ("uv", "run", "python", "-m", "scripts.submission", "py", "35", "--copy"),
        ),
        (("ready",), ("pnpm", "run", "ready")),
        (("check",), ("pnpm", "run", "check")),
        (("test-all",), ("pnpm", "run", "test")),
        (("incomplete",), ("pnpm", "run", "incomplete")),
        (("doctor",), ("pnpm", "run", "doctor")),
        (("typecheck",), ("pnpm", "run", "typecheck")),
        (("format",), ("pnpm", "run", "format")),
        (("format", "check"), ("pnpm", "run", "format:check")),
        (("format", "py", "--check"), ("pnpm", "run", "format:check:py")),
        (("format-check", "ts"), ("pnpm", "run", "format:check:ts")),
        (("lint",), ("pnpm", "run", "lint")),
        (("lint", "py"), ("pnpm", "run", "lint:py")),
    ],
)
def test_builds_the_documented_dispatcher_commands(
    tmp_path: Path, arguments: tuple[str, ...], expected: tuple[str, ...]
) -> None:
    make_problem(tmp_path, "ts")
    make_problem(tmp_path, "py")
    assert lc.build_command(arguments, tmp_path, tmp_path) == expected


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (
            ("t", "35"),
            (
                "pnpm",
                "run",
                "test:ts",
                "src/typescript/p_0035_search_insert_position/p_0035_search_insert_position.test.ts",
            ),
        ),
        (
            ("w", "35"),
            (
                "pnpm",
                "run",
                "test:ts:watch",
                "src/typescript/p_0035_search_insert_position/p_0035_search_insert_position.test.ts",
            ),
        ),
        (
            ("s", "35"),
            ("uv", "run", "python", "-m", "scripts.submission", "ts", "35"),
        ),
        (
            ("copy", "35"),
            ("uv", "run", "python", "-m", "scripts.submission", "ts", "35", "--copy"),
        ),
        (("r",), ("pnpm", "run", "ready")),
        (("c",), ("pnpm", "run", "check")),
        (("fmt", "ts"), ("pnpm", "run", "format:ts")),
    ],
)
def test_builds_alias_commands(
    tmp_path: Path, arguments: tuple[str, ...], expected: tuple[str, ...]
) -> None:
    make_problem(tmp_path, "ts")
    make_problem(tmp_path, "py")
    assert lc.build_command(arguments, tmp_path, tmp_path) == expected


def test_edit_resolves_explicit_and_current_problem_sources(tmp_path: Path) -> None:
    ts_directory = make_problem(tmp_path, "ts")
    py_directory = make_problem(tmp_path, "py")
    ts_source = ts_directory / f"{ts_directory.name}.ts"
    py_source = py_directory / f"{py_directory.name}.py"
    ts_source.touch()
    py_source.touch()
    command = ("nvim", "-S", str(tmp_path / "scripts" / "leetcode.lua"))

    assert lc.build_command(("edit", "35"), tmp_path, py_directory) == (*command, str(ts_source))
    assert lc.build_command(("edit", "py", "35"), tmp_path, ts_directory) == (
        *command,
        str(py_source),
    )
    assert lc.build_command(("edit",), tmp_path, py_directory) == (*command, str(py_source))
    assert lc.build_command(
        ("edit", "py"),
        tmp_path,
        tmp_path,
        git_run=branch_runner("feat/p-0035-search-insert-position"),
    ) == (*command, str(py_source))


def test_edit_without_context_opens_the_repository(tmp_path: Path) -> None:
    git_run = branch_runner("main")

    assert lc.build_command(("edit",), tmp_path, tmp_path, git_run=git_run) == (
        "nvim",
        "-S",
        str(tmp_path / "scripts" / "leetcode.lua"),
    )
    with pytest.raises(lc.LcUsageError, match="provide a problem ID"):
        lc.build_command(("edit", "py"), tmp_path, tmp_path, git_run=git_run)


def test_edit_requires_an_existing_solution_source(tmp_path: Path) -> None:
    make_problem(tmp_path, "ts")

    with pytest.raises(lc.ProblemPathError, match="solution source is missing"):
        lc.build_command(("edit", "35"), tmp_path, tmp_path)


@pytest.mark.parametrize("command", ["edit", "test", "submit", "copy"])
def test_bare_ids_use_the_only_language_then_prefer_typescript(
    tmp_path: Path, command: str
) -> None:
    python = make_problem(tmp_path, "py")
    (python / f"{python.name}.py").touch()

    def build(*arguments: str) -> tuple[str, ...]:
        return lc.build_command((command, *arguments), tmp_path, tmp_path)

    assert build("35.") == build("py", "35.")
    typescript = make_problem(tmp_path, "ts")
    (typescript / f"{typescript.name}.ts").touch()
    assert build("35") == build("ts", "35")
    assert build("35") != build("py", "35")


def test_bare_ids_do_not_hide_missing_or_ambiguous_files(tmp_path: Path) -> None:
    make_problem(tmp_path, "py")
    with pytest.raises(lc.LcUsageError, match="no ts problem directory"):
        lc.build_command(("test", "ts", "35"), tmp_path, tmp_path)
    with pytest.raises(lc.LcUsageError, match="only supported for TypeScript"):
        lc.build_command(("watch", "35"), tmp_path, tmp_path)
    with pytest.raises(lc.ProblemPathError, match="lc list"):
        lc.build_command(("test", "99"), tmp_path, tmp_path)

    typescript = make_problem(tmp_path, "ts")
    (typescript / f"{typescript.name}.test.ts").unlink()
    with pytest.raises(lc.LcUsageError, match="solution test is missing"):
        lc.build_command(("test", "35"), tmp_path, tmp_path)
    (typescript.parent / "p_0035_duplicate").mkdir()
    with pytest.raises(lc.LcUsageError, match="multiple ts problem directories"):
        lc.build_command(("test", "35"), tmp_path, tmp_path)


def test_list_searches_local_problems_in_numeric_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(lc, "__file__", str(tmp_path / "scripts/lc.py"))
    make_problem(tmp_path, "ts", "10000")
    make_problem(tmp_path, "py", "0035")
    make_problem(tmp_path, "ts", "0035")
    make_problem(tmp_path, "py", "0003").rename(tmp_path / "src/python/p_0003_longest_substring")
    (tmp_path / "src/python/p_3_invalid").mkdir()
    (tmp_path / "src/python/p_0000_invalid").mkdir()
    (tmp_path / "src/python/p_0034_file").touch()

    def search(*args: str) -> list[str]:
        assert lc.main(args) == 0
        return capsys.readouterr().out.splitlines()

    shared = ["0035  ts  search insert position", "0035  py  search insert position"]
    assert search("list") == [
        "0003  py  longest substring",
        *shared,
        "10000  ts  search insert position",
    ]
    assert search("ls", "35.") == shared
    assert search("ls", "3") == ["0003  py  longest substring"]
    assert search("list", "python", "POSITION", "search") == [shared[1]]
    assert search("list", "py", "search-insert") == [shared[1]]
    assert search("list", "py", "insert_position") == [shared[1]]
    assert "No matching" in search("list", "ts", "substring")[0]
    assert lc.main(["list", "--unknown"]) == 2
    assert "unknown option" in capsys.readouterr().err


def test_uses_detected_context_for_test_submit_and_watch(tmp_path: Path) -> None:
    directory = make_problem(tmp_path, "ts")

    assert lc.build_command(("test",), tmp_path, directory) == (
        "pnpm",
        "run",
        "test:ts",
        "src/typescript/p_0035_search_insert_position/p_0035_search_insert_position.test.ts",
    )
    assert lc.build_command(("w",), tmp_path, directory) == (
        "pnpm",
        "run",
        "test:ts:watch",
        "src/typescript/p_0035_search_insert_position/p_0035_search_insert_position.test.ts",
    )
    assert lc.build_command(("submit", "--copy"), tmp_path, directory) == (
        "uv",
        "run",
        "python",
        "-m",
        "scripts.submission",
        "ts",
        "0035",
        "--copy",
    )


def test_rejects_python_watch_without_running_a_child(tmp_path: Path) -> None:
    directory = make_problem(tmp_path, "py")

    with pytest.raises(lc.LcUsageError, match="only supported for TypeScript"):
        lc.build_command(("test", "--watch"), tmp_path, directory)


def test_falls_back_to_all_tests_and_all_typescript_watch(tmp_path: Path) -> None:
    git_run = branch_runner("main")

    assert lc.build_command(("test",), tmp_path, tmp_path, git_run=git_run) == (
        "pnpm",
        "run",
        "test",
    )
    assert lc.build_command(("watch",), tmp_path, tmp_path, git_run=git_run) == (
        "pnpm",
        "run",
        "test:ts:watch",
    )


def test_typescript_is_the_default_when_a_branch_has_both_languages(tmp_path: Path) -> None:
    typescript_directory = make_problem(tmp_path, "ts")
    make_problem(tmp_path, "py")

    context = lc.detect_problem_context(
        tmp_path,
        tmp_path,
        git_run=branch_runner("feat/p-0035-search-insert-position"),
    )

    assert context == lc.ProblemContext("ts", "0035", typescript_directory)


def test_resolves_relative_test_paths_from_the_original_caller_directory(tmp_path: Path) -> None:
    directory = make_problem(tmp_path, "py")
    test_name = "test_p_0035_search_insert_position.py"

    assert lc.build_command(("test", test_name), tmp_path, directory) == (
        "pnpm",
        "run",
        "test:py",
        f"src/python/p_0035_search_insert_position/{test_name}",
    )


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (("test", "py", "--watch"), "only supported for TypeScript"),
        (("test", "35", "--watch", "--watch"), "only be provided once"),
        (("submit", "35", "--copy", "--copy"), "only be provided once"),
        (("test", "../outside.py"), "inside this repository"),
        (("format", "rust"), "language must"),
        (("unknown",), "unknown command"),
    ],
)
def test_rejects_ambiguous_or_unsafe_invocations(
    tmp_path: Path, arguments: tuple[str, ...], message: str
) -> None:
    with pytest.raises(lc.LcUsageError, match=message):
        lc.build_command(arguments, tmp_path, tmp_path, git_run=branch_runner("main"))


def test_manual_scaffold_preserves_language_and_metadata_arguments(tmp_path: Path) -> None:
    signature = "answer(self, value: int) -> int"

    assert lc.build_command(
        (
            "new",
            "python",
            "42",
            "Answer",
            "Everything",
            "--url",
            PROBLEM_URL,
            "--signature",
            signature,
        ),
        tmp_path,
        tmp_path,
    ) == (
        "pnpm",
        "run",
        "new",
        "py",
        "42",
        "Answer",
        "Everything",
        "--url",
        PROBLEM_URL,
        "--signature",
        signature,
    )


def test_main_preserves_url_scaffolding_and_delegates_manual_new(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repository"
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    monkeypatch.setattr(lc, "__file__", str(scripts / "lc.py"))

    scaffold_calls: list[tuple[Path, str, str]] = []
    manual_calls: list[tuple[tuple[str, ...], Path]] = []

    def scaffold(root_arg: Path, language: str, url: str) -> lc.ScaffoldResult:
        scaffold_calls.append((root_arg, language, url))
        metadata = lc.ProblemMetadata(
            "0035", "Search Insert Position", "search-insert-position", url, "solve(): number"
        )
        source = (
            root_arg
            / "src/typescript/p_0035_search-insert-position/p_0035_search-insert-position.ts"
        )
        test = (
            root_arg
            / "src/typescript/p_0035_search-insert-position/p_0035_search-insert-position.test.ts"
        )
        return lc.ScaffoldResult(metadata, source, test, "feat/p-0035-search-insert-position")

    def run(command: tuple[str, ...], cwd: Path) -> int:
        manual_calls.append((command, cwd))
        return 0

    monkeypatch.setattr(lc, "scaffold_from_url", scaffold)
    monkeypatch.setattr(lc, "run_interactive_command", run)

    assert lc.main([PROBLEM_URL]) == 0
    assert lc.main(["py", PROBLEM_URL]) == 0
    assert lc.main(["new", PROBLEM_URL]) == 0
    assert lc.main(["new", "python", PROBLEM_URL]) == 0
    assert scaffold_calls == [
        (root, "ts", PROBLEM_URL),
        (root, "py", PROBLEM_URL),
        (root, "ts", PROBLEM_URL),
        (root, "py", PROBLEM_URL),
    ]

    assert lc.main(["new", "1512", "Number", "of", "Good", "Pairs"]) == 0
    assert manual_calls == [
        (("pnpm", "run", "new", "ts", "1512", "Number", "of", "Good", "Pairs"), root)
    ]


def test_main_propagates_child_status_and_help_never_runs_a_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repository"
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    monkeypatch.setattr(lc, "__file__", str(scripts / "lc.py"))
    monkeypatch.setenv("LC_CALLER_CWD", str(root))
    calls: list[tuple[tuple[str, ...], Path]] = []

    def run(command: tuple[str, ...], cwd: Path) -> int:
        calls.append((command, cwd))
        return 37

    monkeypatch.setattr(lc, "run_interactive_command", run)

    assert lc.main(["ready"]) == 37
    assert calls == [(("pnpm", "run", "ready"), root)]

    assert lc.main([]) == 0
    assert lc.main(["help"]) == 0
    assert lc.main(["test", "--help"]) == 0
    assert calls == [(("pnpm", "run", "ready"), root)]


@pytest.mark.parametrize(
    ("arguments", "usage"),
    [
        (["ls", "--help"], "usage: lc list"),
        (["edit", "--help"], "usage: lc edit"),
        (["test", "--help"], "usage: lc test"),
        (["t", "--help"], "usage: lc test"),
        (["watch", "--help"], "usage: lc watch"),
        (["new", "--help"], "usage: lc new"),
        (["submit", "--help"], "usage: lc submit"),
        (["copy", "--help"], "usage: lc copy"),
        (["help", "test"], "usage: lc test"),
    ],
)
def test_command_help_gives_examples_without_running_commands(
    arguments: list[str],
    usage: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def unexpected(*_arguments):
        pytest.fail("help should not run a project command")

    monkeypatch.setattr(lc, "run_interactive_command", unexpected)
    assert lc.main(arguments) == 0
    output = capsys.readouterr().out
    assert output.startswith(usage)
    assert "Examples:" in output
    if usage in {"usage: lc test", "usage: lc watch"}:
        assert "RUNNER_ARGS" in output


def test_focused_tests_forward_runner_options_and_help(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = make_problem(tmp_path, "py")
    relative_test = f"src/python/{directory.name}/test_{directory.name}.py"
    assert lc.build_command(("test", "py", "35", "--", "-q"), tmp_path, tmp_path) == (
        "pnpm",
        "run",
        "test:py",
        relative_test,
        "-q",
    )
    monkeypatch.setattr(lc, "__file__", str(tmp_path / "scripts/lc.py"))
    monkeypatch.setenv("LC_CALLER_CWD", str(directory))
    calls = []
    monkeypatch.setattr(
        lc, "run_interactive_command", lambda command, root: calls.append(command) or 0
    )
    assert lc.main(["test", "--", "--help"]) == 0
    assert calls == [("pnpm", "run", "test:py", relative_test, "--help")]


def test_main_reports_a_missing_focused_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = make_problem(tmp_path, "ts")
    (directory / f"{directory.name}.test.ts").unlink()
    monkeypatch.setattr(lc, "__file__", str(tmp_path / "scripts/lc.py"))
    assert lc.main(["test", "35"]) == 2
    assert "solution test is missing" in capsys.readouterr().err


@pytest.mark.parametrize("language", ["py", "ts"])
def test_source_and_test_paths_select_the_same_runner(tmp_path: Path, language: str) -> None:
    directory = make_problem(tmp_path, language)
    source = directory / f"{directory.name}.{language}"
    source.write_text("", encoding="utf-8")
    assert lc.build_command(["test", source.name], tmp_path, directory) == lc.build_command(
        ["test", language, "35"], tmp_path, directory
    )


@pytest.mark.parametrize("command", ["submit", "copy"])
def test_submit_exposes_the_low_level_copy_and_check_options(tmp_path: Path, command: str) -> None:
    assert lc.build_command(
        [command, "py", "35", "--copy-only", "--no-check"], tmp_path, tmp_path
    ) == (
        "uv",
        "run",
        "python",
        "-m",
        "scripts.submission",
        "py",
        "35",
        "--copy-only",
        "--no-check",
    )
