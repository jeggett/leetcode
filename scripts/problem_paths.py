"""Resolve a solution's conventional directory and file paths."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

LANGUAGE_DIRECTORIES = {"ts": "typescript", "py": "python"}
PROBLEM_DIRECTORY = re.compile(r"p_([0-9]+)_.+")


class ProblemPathError(ValueError):
    """Raised when a problem cannot be resolved unambiguously."""


@dataclass(frozen=True)
class ProblemPaths:
    """The conventional paths associated with one problem implementation."""

    language: str
    problem_id: str
    directory: Path

    @property
    def stem(self) -> str:
        """Return the shared solution/test filename stem."""
        return self.directory.name

    @property
    def title(self) -> str:
        """Return the local slug as searchable words."""
        return self.stem.split("_", 2)[2].replace("_", " ")

    @property
    def source_path(self) -> Path:
        """Return the implementation source path."""
        extension = "py" if self.language == "py" else "ts"
        return self.directory / f"{self.stem}.{extension}"

    @property
    def test_path(self) -> Path:
        """Return the canonical colocated test path."""
        if self.language == "py":
            return self.directory / f"test_{self.stem}.py"
        return self.directory / f"{self.stem}.test.ts"


def normalize_problem_id(value: str) -> str:
    """Return a positive numeric problem ID padded to at least four digits."""
    number = value.strip().removesuffix(".")
    if not number.isdecimal():
        raise ProblemPathError("problem ID must be a positive integer")
    try:
        problem_id = int(number)
    except ValueError as error:
        raise ProblemPathError("problem ID must be a positive integer") from error
    if problem_id <= 0:
        raise ProblemPathError("problem ID must be a positive integer")
    return f"{problem_id:04d}"


def language_directory(root: Path, language: str) -> Path:
    """Return the solutions directory for a supported language."""
    try:
        return root / "src" / LANGUAGE_DIRECTORIES[language]
    except KeyError as error:
        raise ProblemPathError("language must be 'py' or 'ts'") from error


def matching_problem_directories(directory: Path, problem_id: str) -> list[Path]:
    """Return canonical directories for one normalized problem ID."""
    return sorted(path for path in directory.glob(f"p_{problem_id}_*") if path.is_dir())


def directory_problem_id(name: str) -> str | None:
    """Recognize only directories that can be looked up by their padded ID."""
    match = PROBLEM_DIRECTORY.fullmatch(name)
    if not match:
        return None
    try:
        problem_id = normalize_problem_id(match[1])
    except ProblemPathError:
        return None
    return problem_id if match[1] == problem_id else None


def preferred_language(root: Path, problem_number: str) -> str:
    """Prefer TypeScript for shared IDs, even if its files need repair."""
    problem_id = normalize_problem_id(problem_number)
    for language in LANGUAGE_DIRECTORIES:
        if matching_problem_directories(language_directory(root, language), problem_id):
            return language
    raise ProblemPathError(f"no local problem found for ID {problem_id}. Run 'lc list' to search")


def find_problems(root: Path, language: str | None, query: str) -> list[ProblemPaths]:
    """Find local implementations by exact ID or case-insensitive title fragments."""
    query = query.strip()
    target = normalize_problem_id(query) if query.removesuffix(".").isdecimal() else None
    terms = [] if target else re.findall(r"[^\s_-]+", query.casefold())
    languages = (language,) if language else LANGUAGE_DIRECTORIES
    matches = []
    for lang in languages:
        for directory in sorted(language_directory(root, lang).glob("p_*")):
            problem_id = directory_problem_id(directory.name)
            if not problem_id or (target and problem_id != target) or not directory.is_dir():
                continue
            paths = ProblemPaths(lang, problem_id, directory)
            title = paths.title.casefold()
            if all(term in title for term in terms):
                matches.append(paths)
    return sorted(matches, key=lambda match: int(match.problem_id))


def resolve_problem_paths(root: Path, language: str, problem_number: str) -> ProblemPaths:
    """Resolve exactly one canonical problem directory for an ID and language."""
    problem_id = normalize_problem_id(problem_number)
    solutions_directory = language_directory(root, language)
    matches = matching_problem_directories(solutions_directory, problem_id)
    if not matches:
        raise ProblemPathError(f"no {language} problem directory found for ID {problem_id}")
    if len(matches) > 1:
        names = ", ".join(path.name for path in matches)
        raise ProblemPathError(
            f"multiple {language} problem directories found for ID {problem_id}: {names}"
        )
    return ProblemPaths(language=language, problem_id=problem_id, directory=matches[0])


def require_source_path(paths: ProblemPaths) -> Path:
    """Return an existing implementation source path or raise a clear error."""
    if not paths.source_path.is_file():
        raise ProblemPathError(f"solution source is missing: {paths.source_path}")
    return paths.source_path


def require_test_path(paths: ProblemPaths) -> Path:
    """Return the existing canonical test path or raise a clear error."""
    if not paths.test_path.is_file():
        raise ProblemPathError(f"solution test is missing: {paths.test_path}")
    return paths.test_path


def resolve_test_path(
    root: Path, caller_cwd: Path, value: str, language: str | None = None
) -> tuple[str, str]:
    """Resolve a source or test path from the caller to its existing test file."""
    root = root.resolve()
    path = (caller_cwd / value).resolve()
    if not path.is_relative_to(root):
        raise ProblemPathError("test path must be inside this repository")
    inferred = {".py": "py", ".ts": "ts"}.get(path.suffix)
    if inferred is None:
        raise ProblemPathError("test path must end in .py or .ts")
    if language is not None and language != inferred:
        raise ProblemPathError("test path extension does not match the selected language")
    paths = ProblemPaths(inferred, "", path.parent)
    if path == paths.source_path:
        path = require_test_path(paths)
    elif inferred == "py" and not path.name.startswith("test_"):
        path = path.with_name(f"test_{path.name}")
    elif inferred == "ts" and not path.name.endswith(".test.ts"):
        path = path.with_suffix(".test.ts")
    path = path.resolve()
    if not path.is_relative_to(root):
        raise ProblemPathError("test path must be inside this repository")
    if not path.is_file():
        raise ProblemPathError(f"solution test is missing: {path}")
    return inferred, path.relative_to(root).as_posix()
