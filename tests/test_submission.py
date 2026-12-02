import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import submission
from scripts.submission import (
    SubmissionError,
    clipboard_commands,
    copy_to_clipboard,
    parse_options,
    preflight_submission,
    read_submission,
    typescript_submission,
)


def make_source(root: Path, language: str, contents: str) -> Path:
    name = "p_0001_two_sum"
    directory = root / "src" / ("python" if language == "py" else "typescript") / name
    directory.mkdir(parents=True)
    path = directory / f"{name}.{'py' if language == 'py' else 'ts'}"
    path.write_text(contents, encoding="utf-8")
    return path


def test_parses_submission_arguments() -> None:
    assert parse_options(["py", "1"]) == submission.SubmissionOptions("py", "1")
    assert parse_options(["ts", "92", "--copy"]).copy is True
    options = parse_options(["ts", "92", "--copy-only", "--no-check"])
    assert options.copy is True
    assert options.copy_only is True
    assert options.check is False


@pytest.mark.parametrize(
    "arguments, message",
    [
        ([], "usage:"),
        (["go", "1"], "language"),
        (["py", "1", "--unknown"], "unknown option"),
        (["py", "1", "--copy", "--copy"], "only be provided once"),
        (["py", "1", "--copy", "--copy-only"], "cannot be combined"),
    ],
)
def test_rejects_invalid_submission_arguments(arguments: list[str], message: str) -> None:
    with pytest.raises(SubmissionError, match=message):
        parse_options(arguments)


def test_python_submission_is_emitted_verbatim(tmp_path: Path) -> None:
    source = "class Solution:\n    pass\n"
    make_source(tmp_path, "py", source)

    assert read_submission(tmp_path, "py", "1") == source


def test_typescript_submission_reads_a_canonical_problem_directory(tmp_path: Path) -> None:
    source = "export function solve(): number { return 1; }\n"
    directory = tmp_path / "src/typescript/p_0457_circular_array_loop"
    directory.mkdir(parents=True)
    (directory / "p_0457_circular_array_loop.ts").write_text(source, encoding="utf-8")

    assert read_submission(tmp_path, "ts", "457") == " function solve(): number { return 1; }\n"


def test_typescript_submission_removes_only_top_level_declaration_exports() -> None:
    source = """// export function comment() {}\nconst text = "export default";\nexport async function solve(): void {}\nexport type Input = number;\nexport const answer = 42;\nfunction nested(): void {\n    const value = "import hidden";\n    void value;\n}\n"""

    prepared = typescript_submission(source)

    assert "export async" not in prepared
    assert "export type" not in prepared
    assert "export const" not in prepared
    assert "async function solve" in prepared
    assert "type Input" in prepared
    assert "const answer" in prepared
    assert "// export function comment()" in prepared
    assert '"export default"' in prepared


def test_typescript_submission_ignores_export_and_import_words_in_regex_literals() -> None:
    source = (
        "const matcher = /export|import/;\nexport function solve(): RegExp { return matcher; }\n"
    )

    prepared = typescript_submission(source)

    assert (
        prepared
        == "const matcher = /export|import/;\n function solve(): RegExp { return matcher; }\n"
    )


def test_typescript_submission_handles_regex_after_return_with_template_characters() -> None:
    source = """export function solve(value: string): boolean {
    return /[`{}](?:export|import)/.test(value);
}
"""

    prepared = typescript_submission(source)

    assert (
        prepared
        == """ function solve(value: string): boolean {
    return /[`{}](?:export|import)/.test(value);
}
"""
    )


def test_typescript_submission_allows_division_after_postfix_non_null_assertion() -> None:
    source = """export function divide(value: number | undefined, divisor: number): number {
    return value! / divisor;
}
"""

    assert typescript_submission(source) == source.replace("export", "", 1)


def test_typescript_submission_preserves_regex_after_prefix_logical_not() -> None:
    source = "export function solve(input: string) { return !/value/.test(input); }\n"
    assert typescript_submission(source) == source.replace("export", "", 1)


def test_typescript_submission_preserves_regex_after_a_block() -> None:
    source = 'export function solve() { if (true) {} /}/.test("}"); }\n'
    assert typescript_submission(source) == source.replace("export", "", 1)


def test_typescript_submission_allows_templates_without_dependencies() -> None:
    source = """const label = `{import/export} and a \\` backtick: ${"value"}`;
export function solve(value: string): string {
    return `${label} (${value})`;
}
"""

    prepared = typescript_submission(source)

    assert (
        prepared
        == """const label = `{import/export} and a \\` backtick: ${"value"}`;
 function solve(value: string): string {
    return `${label} (${value})`;
}
"""
    )


def test_typescript_submission_allows_import_and_export_property_names() -> None:
    source = """type ImportOptions = {
    import: string;
};
interface ImportMethods {
    import(): string;
}
const values = {
    import: "local",
    export: "exported",
    require(path: string): string {
        return path;
    },
};
const methods: ImportMethods = {
    import(): string {
        return "method";
    },
};
const template = `${{ import: values.import }.import}`;
export function solve(): string {
    const optional = values?.export ?? "";
    return values.import + values.export + values.require("./helper.js") + methods.import() + optional + template;
}
"""

    prepared = typescript_submission(source)

    assert prepared == source.replace("export function", " function", 1)


@pytest.mark.parametrize(
    "directive",
    [
        'path="./helper.d.ts"',
        'types="node"',
        'lib="es2024"',
        'no-default-lib="true"',
    ],
)
def test_typescript_submission_rejects_triple_slash_reference_directives(directive: str) -> None:
    source = f"/// <reference {directive} />\nexport function solve() {{}}\n"

    with pytest.raises(SubmissionError, match="triple-slash reference directive"):
        typescript_submission(source)


def test_typescript_submission_ignores_non_reference_triple_slash_comments() -> None:
    source = "/// <references are ordinary comments>\nexport function solve() {}\n"

    assert (
        typescript_submission(source)
        == "/// <references are ordinary comments>\n function solve() {}\n"
    )


@pytest.mark.parametrize(
    "source, message",
    [
        (
            'import { helper } from "./helper.js";\nexport function solve() {}\n',
            "contains an import",
        ),
        ('import "./helper.js";\n', "contains an import"),
        ('import helper = require("./helper.js");\n', "contains an import"),
        ('type Helper = import("./helper.js").Helper;\n', "contains an import"),
        ("const url = import.meta.url;\n", "contains an import"),
        ("export default function solve() {}\n", "unsupported TypeScript export"),
        ("export as namespace Library;\n", "unsupported TypeScript export"),
        ("const answer = 1; export = answer;\n", "unsupported TypeScript export"),
        ('module["exports"] = solve;\n', "CommonJS export"),
        ('require?.("./helper.js");\n', "CommonJS require"),
        ("export { solve };\n", "unsupported TypeScript export"),
        ('export * from "./helper.js";\n', "unsupported TypeScript export"),
        ('export type { Input } from "./types.js";\n', "unsupported TypeScript export"),
        ("export async class Solution {}\n", "invalid TypeScript syntax"),
        ('const value = `${import("./helper.js")}`;\n', "contains an import"),
        ('const value = `${import { helper } from "./helper.js"}`;\n', "invalid TypeScript syntax"),
        ('const value = `${`${import("./helper.js")}`}`;\n', "contains an import"),
        ('const helper = require("./helper.js");\n', "CommonJS require"),
        ('const helper = require("package-name");\n', "CommonJS require"),
        ("const helper = require(`./helper.js`);\n", "CommonJS require"),
        ("const helper = require(moduleName);\n", "CommonJS require"),
        ("module.exports = solve;\n", "CommonJS export"),
        ("exports.solve = solve;\n", "CommonJS export"),
        ('exports["solve"] = solve;\n', "CommonJS export"),
    ],
)
def test_typescript_submission_rejects_dependencies_and_unsupported_exports(
    source: str, message: str
) -> None:
    with pytest.raises(SubmissionError, match=message):
        typescript_submission(source)


def test_clipboard_commands_cover_supported_platforms() -> None:
    assert clipboard_commands("win32") == [["clip"]]
    assert clipboard_commands("darwin") == [["pbcopy"]]
    assert clipboard_commands(
        "linux", lambda command: "/bin/xclip" if command == "xclip" else None
    )[0] == [
        "xclip",
        "-selection",
        "clipboard",
    ]
    assert clipboard_commands("linux", lambda command: "/bin/xsel" if command == "xsel" else None)[
        0
    ] == [
        "xsel",
        "--clipboard",
        "--input",
    ]
    assert clipboard_commands(
        "linux", lambda command: "C:/Windows/System32/clip.exe" if command == "clip.exe" else None
    ) == [["clip.exe"]]


def test_copy_to_clipboard_is_injectable_and_reports_missing_tool() -> None:
    calls: list[tuple[object, ...]] = []

    def fake_run(*arguments: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(arguments)
        assert kwargs == {"input": "source", "text": True, "check": True}
        return subprocess.CompletedProcess(arguments[0], 0, "", "")

    copy_to_clipboard("source", platform="darwin", run=fake_run)

    assert calls == [(["pbcopy"],)]
    with pytest.raises(SubmissionError, match="no supported clipboard command"):
        clipboard_commands("linux", lambda _command: None)


def test_copy_to_clipboard_tries_later_linux_candidates_including_wsl() -> None:
    calls: list[list[str]] = []

    def fake_which(command: str) -> str:
        return f"/usr/bin/{command}"

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        assert kwargs == {"input": "source", "text": True, "check": True}
        if command[0] != "clip.exe":
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0, "", "")

    copy_to_clipboard("source", platform="linux", which=fake_which, run=fake_run)

    assert calls == [
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["clip.exe"],
    ]


def test_main_prints_prepared_source_and_can_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    make_source(tmp_path, "ts", "export function solve(): number { return 1; }\n")
    monkeypatch.setattr(submission, "__file__", str(tmp_path / "scripts" / "submission.py"))
    copied: list[str] = []
    monkeypatch.setattr(submission, "copy_to_clipboard", copied.append)

    assert submission.main(["ts", "1", "--copy", "--no-check"]) == 0

    assert capsys.readouterr().out == " function solve(): number { return 1; }\n"
    assert copied == [" function solve(): number { return 1; }\n"]


def test_submission_preflight_requires_complete_scaffold_and_passing_focused_test(
    tmp_path: Path,
) -> None:
    source = make_source(
        tmp_path,
        "py",
        '"""solution"""\n# time: O(1), space: O(1)\nclass Solution:\n    pass\n',
    )
    test = source.with_name("test_p_0001_two_sum.py")
    test.write_text("def test_solution():\n    assert True\n", encoding="utf-8")
    calls: list[tuple[list[str], Path, bool]] = []

    def passing_run(
        command: list[str], *, cwd: Path, check: bool, capture_output: bool, text: bool
    ) -> subprocess.CompletedProcess[str]:
        assert capture_output is True
        assert text is True
        calls.append((command, cwd, check))
        return subprocess.CompletedProcess(command, 0, "", "")

    preflight_submission(tmp_path, "py", "1", run=passing_run)

    assert calls == [
        (
            ["pnpm", "run", "test:py", "src/python/p_0001_two_sum/test_p_0001_two_sum.py"],
            tmp_path,
            False,
        ),
        (
            [
                "uv",
                "run",
                "--isolated",
                "--frozen",
                "--python",
                "3.14",
                "pytest",
                "src/python/p_0001_two_sum/test_p_0001_two_sum.py",
            ],
            tmp_path,
            False,
        ),
    ]

    source.write_text("# TODO: implement the solution\n", encoding="utf-8")
    with pytest.raises(SubmissionError, match="submission is incomplete"):
        preflight_submission(tmp_path, "py", "1", run=passing_run)


@pytest.mark.parametrize("failed_check", ["focused", "judge"])
def test_submission_preflight_reports_failed_checks(tmp_path: Path, failed_check: str) -> None:
    source = make_source(tmp_path, "py", "class Solution:\n    pass\n")
    source.with_name("test_p_0001_two_sum.py").write_text("def test_solution():\n    pass\n")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        failed = len(calls) == (1 if failed_check == "focused" else 2)
        return subprocess.CompletedProcess(command, int(failed), "failure details", "")

    with pytest.raises(SubmissionError, match=f"{failed_check}.*failure details"):
        preflight_submission(tmp_path, "py", "1", run=run)
    assert len(calls) == (1 if failed_check == "focused" else 2)


def test_submission_preflight_checks_only_selected_problem_on_judge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repository = Path(__file__).resolve().parents[1]
    judge_version = (repository / ".judge-node-version").read_text().strip()
    if not shutil.which("mise"):
        pytest.skip("mise is required to find judge Node")
    located = subprocess.run(
        ["mise", "where", f"node@{judge_version}"], capture_output=True, text=True, check=False
    )
    if located.returncode:
        pytest.skip(f"judge Node {judge_version} is not installed")

    shutil.copytree(
        repository / "scripts", tmp_path / "scripts", ignore=shutil.ignore_patterns("__pycache__")
    )
    (tmp_path / "node_modules").symlink_to(repository / "node_modules", target_is_directory=True)
    (tmp_path / ".judge-node-version").write_text(f"{judge_version}\n", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"private": true, "type": "module"}\n')
    shutil.copyfile(repository / "vitest.config.ts", tmp_path / "vitest.config.ts")
    # The judge permits implicit any even with TypeScript 7.
    source = make_source(
        tmp_path,
        "ts",
        'export function solve(value?): string { return value ?? "ok"; }\n',
    )
    source.with_name("p_0001_two_sum.test.ts").write_text(
        'import { solve } from "./p_0001_two_sum.js";\n'
        'test("returns a string", () => expect(typeof solve()).toBe("string"));\n'
    )
    (source.parent.parent / "judge-types.d.ts").write_text("")
    unrelated = source.parent.parent / "p_0002_unrelated"
    unrelated.mkdir()
    (unrelated / "p_0002_unrelated.ts").write_text(
        "export function broken(): number { return 'not a number'; }\n"
    )
    (unrelated / "p_0002_unrelated.test.ts").write_text(
        'test("unrelated failure", () => { throw new Error("not selected"); });\n'
    )

    def run(command, **kwargs):
        # Use Vitest directly in the temporary project, whose dependencies are linked
        # to the installed workspace instead of installed again by pnpm.
        if command[:3] == ["pnpm", "run", "test:ts"]:
            command = [
                "node",
                str(repository / "node_modules/vitest/vitest.mjs"),
                "run",
                command[-1],
            ]
        return subprocess.run(command, **kwargs)

    monkeypatch.setattr(submission, "__file__", str(tmp_path / "scripts" / "submission.py"))
    monkeypatch.setattr(
        submission,
        "preflight_submission",
        lambda root, language, problem_id: preflight_submission(
            root, language, problem_id, run=run
        ),
    )

    # An unrelated invalid solution or test must not prevent this submission.
    assert submission.main(["ts", "1"]) == 0
    assert capsys.readouterr().out == source.read_text().removeprefix("export")

    # Both runtimes support RegExp.escape, but the judge targets ES2024.
    source.write_text('export function solve(): string { return RegExp.escape("a.b"); }\n')
    assert submission.main(["ts", "1"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "judge compatibility check failed" in output.err
    assert "Property 'escape' does not exist" in output.err


def test_copy_only_prints_confirmation_without_dumping_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    make_source(tmp_path, "ts", "export function solve(): number { return 1; }\n")
    monkeypatch.setattr(submission, "__file__", str(tmp_path / "scripts" / "submission.py"))
    copied: list[str] = []
    monkeypatch.setattr(submission, "copy_to_clipboard", copied.append)

    assert submission.main(["ts", "1", "--copy-only", "--no-check"]) == 0

    assert capsys.readouterr().out == "Copied ts 1 submission to the clipboard.\n"
    assert copied == [" function solve(): number { return 1; }\n"]
