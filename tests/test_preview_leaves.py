"""The server of a preview does not outlive the app that opened it, not even when the app is killed."""
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from vitruvius_hoard.hoard_link import proc

ROOT = Path(__file__).resolve().parents[1]


def alive(pid):
    return proc.pid_alive(pid)


@pytest.mark.parametrize("killed", [True, False])
def test_the_server_of_a_preview_ends_with_the_app(tmp_path, killed):
    child = tmp_path / "server.py"
    child.write_text("import os, runpy, time\nrunpy.run_path(os.environ['VITRUVIUS_PREVIEW_SOURCE_MAP'])\ntime.sleep(120)\n", encoding="utf-8")
    app = tmp_path / "app.py"
    app.write_text(textwrap.dedent("""
        import os, subprocess, sys, time
        env = {**os.environ, "VITRUVIUS_PREVIEW_PARENT": str(os.getpid())}
        print(subprocess.Popen([sys.executable, sys.argv[1]], env=env).pid, flush=True)
        time.sleep(float(sys.argv[2]))
    """), encoding="utf-8")
    env = {**os.environ, "VITRUVIUS_PREVIEW_SOURCE_MAP": str(ROOT / "vitruvius_hoard" / "app_source_map.py")}
    process = subprocess.Popen([sys.executable, str(app), str(child), "60" if killed else "1.5"], env=env, stdout=subprocess.PIPE, text=True)
    pid = int(process.stdout.readline())
    time.sleep(1)
    assert alive(pid)
    if killed:
        process.kill()
    process.wait(timeout=10)
    limit = time.monotonic() + 10
    while alive(pid) and time.monotonic() < limit:
        time.sleep(0.2)
    assert not alive(pid)
