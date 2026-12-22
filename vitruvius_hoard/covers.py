"""A picture of every application, for lists and previews: ``data/covers/<project>-<revision>.jpg``.

One background thread opens each project in its own throwaway runtime (the one page checks use, with a copy of its data), takes the top of
its first page and keeps it until the revision changes. Asking for a cover never waits for one."""

from __future__ import annotations

import logging
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger("vitruvius_hoard.covers")
WIDTH, HEIGHT = 1200, 750  # what is seen of the page; the file keeps half of it at double density


class Covers:
    def __init__(self, services: Any):
        self.services = services
        self.folder = Path(services.config.data_dir) / "covers"
        self._waiting: dict[tuple[str, str], None] = {}  # (project, revision), in the order they were asked for
        self._failed: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def file(self, project_id: str, revision: str) -> Path:
        return self.folder / f"{project_id}-{revision[:20]}.jpg"

    def get(self, project_id: str, revision: Optional[str] = None) -> tuple[Optional[Path], bool]:
        """(picture, whether it is of this revision). An older picture is better than none while the new one is made."""
        if not re.fullmatch(r"[0-9a-f]{8,64}", project_id):
            raise LookupError(f"Unknown project '{project_id}'.")
        revision = revision or self.services.app_projects.get(project_id)["revision"]
        path = self.file(project_id, revision)
        if path.is_file():
            return path, True
        self._ask(project_id, revision)
        kept = sorted(self.folder.glob(project_id + "-*.jpg"), key=lambda p: p.stat().st_mtime) if self.folder.is_dir() else []
        return (kept[-1] if kept else None), False

    def _ask(self, project_id: str, revision: str) -> None:
        with self._lock:
            if time.time() - self._failed.get((project_id, revision), 0) < 600:
                return
            mine = [key for key in self._waiting if key[0] == project_id]
            if (project_id, revision) not in self._waiting and len(mine) > 1:  # two are enough to compare; older asks are stale
                del self._waiting[mine[0]]
            self._waiting[(project_id, revision)] = None
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._work, name="covers", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        while True:
            with self._lock:
                if not self._waiting:
                    self._thread = None
                    return
                project_id, revision = next(iter(self._waiting))
                del self._waiting[(project_id, revision)]
            try:
                self.make(project_id, revision)
            except Exception:  # noqa: BLE001 - a project that does not start has no cover; its page still says why
                log.info("No cover for project %s", project_id, exc_info=True)
                self._failed[(project_id, revision)] = time.time()

    def make(self, project_id: str, revision: str) -> Path:
        from PIL import Image

        path = self.file(project_id, revision)
        if path.is_file():
            return path
        projects = self.services.app_projects
        work = Path(tempfile.mkdtemp(prefix="vitruvius-cover-"))
        try:
            with projects.assay_preview(project_id, revision, deadline=time.monotonic() + 20) as url:
                result = self.services.app_browser.capture(url=url, widths=[WIDTH], full_page=False, wait_ms=900, out_dir=work, local_preview=True)
            files = result.get("files") or []
            if not files:
                raise RuntimeError(result.get("error") or "no capture")
            self.folder.mkdir(parents=True, exist_ok=True)
            with Image.open(files[0]["path"]) as shot:
                picture = shot.convert("RGB").crop((0, 0, shot.width, min(shot.height, round(shot.width * HEIGHT / WIDTH))))
            picture.thumbnail((960, 600), Image.LANCZOS)
            part = path.with_suffix(".part")
            picture.save(part, "JPEG", quality=84)
            part.replace(path)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        # The last ones stay: two revisions are compared side by side.
        for old in sorted(self.folder.glob(project_id + "-*.jpg"), key=lambda f: f.stat().st_mtime, reverse=True)[4:]:
            old.unlink(missing_ok=True)
        return path
