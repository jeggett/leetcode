import os
import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PYTHON_MTIME = 1_700_000_000
FAKE_LC = """\
#!/bin/sh
set -eu
test "$1" = test
case "$2" in
    "$PWD"/src/*) ;;
    *) echo "expected an absolute buffer path within the checkout" >&2; exit 2 ;;
esac
directory=${2%/*}
stem=${directory##*/}
case "$2" in
    *.ts)
        if test "$(cat "$directory/$stem.ts")" = slow; then
            touch slow-started
            for _ in 1 2 3 4 5 6 7 8 9 10; do
                test -f release-slow && break
                sleep 0.1
            done
            echo stale-result
            exit 0
        fi
        actual=$(cat "$directory/$stem.test.ts")
        ;;
    *.py)
        exec "$LC_TEST_PYTHON" -c '
import importlib
import os
import sys
from pathlib import Path

source = Path(sys.argv[1])
timestamp = int(os.environ["LC_TEST_PYTHON_MTIME"])
os.utime(source, (timestamp, timestamp))
sys.path.insert(0, str(source.parent))
solution = importlib.import_module(source.stem)
print(f"actual: python {solution.value()}")
' "$2"
        ;;
esac
printf 'actual: %s\\n' "$actual"
echo "diagnostic from stderr" >&2
test "$actual" != changed || exit 7
"""


def test_neovim_reruns_and_compares_current_problem(tmp_path: Path) -> None:
    nvim = shutil.which("nvim")
    if nvim is None:
        pytest.skip("requires Neovim 0.12 or newer")
    version = subprocess.run(
        [nvim, "--version"], capture_output=True, text=True, timeout=5, check=True
    )
    match = re.match(r"NVIM v(\d+)\.(\d+)", version.stdout)
    if match is None or tuple(map(int, match.groups())) < (0, 12):
        pytest.skip("requires Neovim 0.12 or newer")

    checkout = tmp_path / "checkout with spaces"
    launcher = checkout / "bin" / "lc"
    launcher.parent.mkdir(parents=True)
    launcher.write_text(FAKE_LC, encoding="utf-8")
    launcher.chmod(0o755)
    scripts = checkout / "scripts"
    scripts.mkdir()
    script = scripts / "leetcode.lua"
    shutil.copyfile(ROOT / "scripts" / script.name, script)
    shutil.copyfile(Path(__file__).with_name("nvim_workflow.lua"), checkout / "workflow.lua")
    source = checkout / "src" / "typescript" / "p_0001_two_sum" / "p_0001_two_sum.ts"
    source.parent.mkdir(parents=True)
    source.write_text("source\n", encoding="utf-8")
    source.with_suffix(".test.ts").write_text("baseline\n", encoding="utf-8")
    python = checkout / "src" / "python" / "p_0001_two_sum"
    python.mkdir(parents=True)
    python_source = python / "p_0001_two_sum.py"
    python_source.write_text("def value(): return 1\n", encoding="utf-8")
    (python / "test_p_0001_two_sum.py").touch()
    os.utime(python_source, (PYTHON_MTIME, PYTHON_MTIME))
    # Seed bytecode with a timestamp and size that also match the later edits.
    cache_name = f"{python_source.stem}.{sys.implementation.cache_tag}.pyc"
    py_compile.compile(
        str(python_source),
        cfile=str(python / "__pycache__" / cache_name),
        optimize=0,
        invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
        doraise=True,
    )
    env = {
        **os.environ,
        "LC_TEST_PYTHON": sys.executable,
        "LC_TEST_PYTHON_MTIME": str(PYTHON_MTIME),
    }
    for key in ("PYTHONPYCACHEPREFIX", "PYTHONDONTWRITEBYTECODE", "PYTHONOPTIMIZE"):
        env.pop(key, None)

    result = subprocess.run(
        [
            nvim,
            "--headless",
            "--clean",
            "-n",
            "-i",
            "NONE",
            "--cmd",
            "let maplocalleader=','",
            "-S",
            str(script),
            str(source),
            "-c",
            "luafile workflow.lua",
        ],
        cwd=checkout,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
