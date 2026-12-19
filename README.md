# LeetCode solutions

TypeScript and Python solutions with colocated tests and a repository-local
`lc` command for scaffolding, testing, and preparing submissions.

## Quick start

Install and activate [mise](https://mise.jdx.dev/getting-started.html).
On WSL, keep the checkout in the Linux filesystem. Review `mise.toml`, then
run these commands from the repository root.

```sh
./bin/setup --trust
lc doctor
lc list missing
lc test 268
```

Setup trusts the project configuration, installs both Node runtimes and
the other pinned tools, and syncs dependencies. If Git has a custom
`core.hooksPath`, setup leaves it in place and skips Lefthook installation.
Mise adds `bin/` to `PATH`. Use `./bin/lc` if your shell cannot find `lc`.
See [the repository guide](CLAUDE.md) for individual installation commands.

## Daily workflow

Find an existing solution by ID or by words in its directory name. Search
ignores case and accepts spaces, hyphens and underscores between words.

```sh
lc list py good pairs
lc test 1512
lc ls 27
lc test py 27
```

For a new problem, start with its URL. The final command runs local checks
and copies the source to your clipboard for pasting into LeetCode.

```sh
lc https://leetcode.com/problems/search-insert-position/
# Implement the solution, review example tests, and add edge cases.
lc test 35
lc ready
lc copy 35
```

URL scaffolding fetches the official signature and writes the solution and
test files. Clear JSON examples become runnable assertions. Mutation, nodes,
special judging, or ambiguous examples keep a skipped template to edit.
Review the tests and add edge cases before `lc ready`.
It refuses existing problem IDs. Use `lc py URL` for Python.
Scaffolding never changes Git branches or requires a clean worktree; use
ordinary Git commands when you want a separate problem branch.

For offline work, design-class problems, or unsupported judge types:

```sh
lc new py 1 Two Sum
lc new ts 1512 Number of Good Pairs \
  --signature 'numIdenticalPairs(nums: number[]): number'
```

Manual scaffolding only writes files. It accepts `--url URL` and
`--signature SIGNATURE`. Replace all generated markers before `lc ready`.

### Editors

With Neovim 0.12 or newer, `lc edit 268` opens the solution, runs its tests
and reruns them on save. Use `<localleader>t` to switch between source and
test, `<localleader>r` to rerun, and `<localleader>d` to compare the last two
runs. Only `lc edit` loads these mappings.

For VS Code, accept the workspace extension recommendations and select
`.venv` as the Python interpreter. Workspace tasks cover scaffolding, tests,
watch mode, formatting, and validation.

## Commands

`LANG` accepts `ts`/`typescript` or `py`/`python`.

| Command | Action |
| --- | --- |
| `lc list [LANG] [ID\|WORDS...]` | Find local problems by ID or title |
| `lc edit [LANG] [ID]` | Open a solution in Neovim and test on save |
| `lc test [LANG] [ID\|PATH]` | Run the selected or current problem |
| `lc test all` | Run both complete test suites |
| `lc test LANG` | Run one language's complete suite |
| `lc watch [ID\|PATH]` | Watch TypeScript tests |
| `lc submit [LANG] [ID]` | Check and print judge-ready source |
| `lc copy [LANG] [ID]` | Check, print, and copy the submission |
| `lc incomplete` | Find generated scaffold markers |
| `lc ready` | Require complete scaffolds and run all checks |
| `lc check` | Run format, lint, types, tests, and judge checks |
| `lc format [LANG]` | Apply formatting |
| `lc format [LANG] --check` | Check formatting without edits |
| `lc lint [LANG]` | Run linters |
| `lc typecheck` | Check TypeScript types |
| `lc doctor` | Find missing tools and mismatched dependency versions |

Tests accept a solution or test file path, relative to the calling directory.
Use `--` to pass runner options: `lc test py 1512 -- -q` or
`lc test 268 -- -t missing`. `lc test --watch` is equivalent to `lc watch`.

Without an explicit target, `lc` detects the current problem from the caller's
problem directory, then a matching `feat/p-####-slug` branch. If no problem is
detected, `lc test` runs all tests and `lc submit` requires an ID. For an
existing ID, `test`, `edit`, `submit` and `copy` choose the local language.
When both exist, TypeScript wins unless you specify `py`. Paths infer their
language. New scaffolds still default to TypeScript.

Submission checks require complete source and tests and a passing focused
suite, followed by judge compatibility checks for that problem. Other
unfinished problems do not block submission. `--no-check` skips that
preflight. `--copy` also copies the output;
`--copy-only` copies it and prints a confirmation instead of source. The
TypeScript renderer removes supported exports and rejects module dependencies.
Python source is emitted unchanged.

Use `lc test --help`, `lc new --help`, or `lc submit --help` for examples
and command options.

Aliases include `ls=list`, `t=test`, `w=watch`, `s=submission=submit`,
`r=ready`, `c=check`,
`f=fmt=format`, `fc=format-check`, `n=add=a=new`, `d=doctor`,
`types=typecheck`, and `test-all=test all`. `lc help` shows a short reference.
Existing pnpm scripts remain available for automation.

## Toolchain

`.node-version` is the authoritative Node.js pin. `mise.toml` enables
version files and pins pnpm, Python, and uv. Keep `.python-version` and
`package.json` consistent with the toolchain.
`pnpm-lock.yaml` and `uv.lock` lock dependencies.

TypeScript uses Vitest, Biome, and the ES2024 target. Python uses pytest and
Ruff. Pre-commit checks formatting and lint on staged files. GitHub Actions
runs the complete `ready` gate, including tests and judge compatibility.

The judge gate separately checks rendered TypeScript submissions using
TypeScript 7.0.2 and runs their tests on Node.js 26.12.1, matching LeetCode's
[documented environment](https://support.leetcode.com/hc/en-us/articles/360011833974-What-are-the-environments-for-the-programming-languages).
The compiler uses `--strict false --alwaysStrict --strictBindCallApply`
and `--strictFunctionTypes --target ES2024`.
`.judge-node-version` pins that extra runtime; development keeps using
`.node-version`. Python solutions are also tested with Python 3.14 in an
isolated uv environment; uv downloads that interpreter if needed.
`pnpm judge:check` runs both compatibility gates; `pnpm judge:py` runs Python.

`lc doctor` checks that the version files, `mise.toml` and `package.json`
agree. It also checks installed tools and dependencies, including the judge
Node runtime, and suggests repairs without installing anything. CI runs
these checks before the full `ready` gate.

Dependabot opens weekly package and GitHub Actions updates. Runtime and
package-manager pins are updated together manually; see
[CLAUDE.md](CLAUDE.md) for the maintenance commands. Development uses current
stable tools while judge compatibility stays pinned to LeetCode.

## Layout and conventions

Each problem lives in `src/LANGUAGE/p_####_<slug>/`. TypeScript uses
`<stem>.ts` and `<stem>.test.ts`; Python uses `<stem>.py` and `test_<stem>.py`.
Workflow implementation is in `scripts/`, with tests in `tests/`.

Keep solutions compatible with the judge's signature and input constraints.
Use named TypeScript exports and explicit `.js` extensions in test imports.
Judge types live in `src/typescript/judge-types.d.ts`; reusable test helpers
live in `src/typescript/data_structures/` and `src/python/data_structures/`.
TypeScript's `tree.ts` provides `TreeNode`, `treeFromLevelOrder`, and
`treeToLevelOrder`; the existing `LinkedList` API remains available.
Python's `helpers.py` converts lists and level-order trees to and from judge
node shapes. Import these helpers in tests; submitted solutions use the
judge-provided nodes.

Test supplied examples and meaningful boundaries, including mutation behavior.
Add failed judge inputs as regression tests. Document time and auxiliary-space
complexity, run `lc ready`, and commit the focused change. See
[CLAUDE.md](CLAUDE.md) for repository maintenance guidance.

## License

[MIT](LICENSE).
