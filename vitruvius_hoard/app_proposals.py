"""What an agent wants to change in an application, kept apart and shown on the piece itself.

The store, the routes and the common tools are the family's (``hoard_link.fam_proposals``). Here is what an application project
is for them: its files, cut into changes by element (``proposal_cuts``), and a **branch** where the ordinary editing tools run
for real: a throw-away copy of the project's current source with the waiting changes already in place. Nothing reaches the
project until the person keeps a change, and keeping one goes through the project's own history.

:meth:`ProjectProposals.shown` is what the canvas paints: for every waiting change, where it goes in the page that is open
(by source position) and what to put there, so that before and after are seen on the element without a second preview.
"""

from __future__ import annotations

import contextlib
import json
import re
import tempfile
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Optional, Sequence

from .app_projects import AppProjects
from .app_source_map import _HTML
from .hoard_link import fam_proposals as fp
from .hoard_link.agentkit import AppError
from .hoard_link.atomic import write_json_atomic
from .sites.tools import REHEARSED as SITE_TOOLS
from .look.repair import rules
from .proposal_cuts import in_english, cuts, enclosing, named, noun, tag_changes, with_labels

KIND = "project"
TEXT = (".html", ".css", ".js", ".json", ".md", ".svg", ".txt")
#: the ordinary tools that only touch a project's source, and the reads that must see the branch
REHEARSED = frozenset({
    "app_project_canvas_operate", "app_project_canvas_edit", "app_project_patch", "app_project_update", "app_project_edit_source",
    "app_project_edit_template_data", "app_project_get", "app_project_source_count", "design_house_apply",
}) | SITE_TOOLS
MODES = ("propose", "direct")
_branch: ContextVar[Any] = ContextVar("vitruvius_branch", default=None)


def project_uri(project_id: str) -> str:
    return f"hoard://vitruvius/{KIND}/{project_id}"


# ------------------------------------------------------------------------------------------------ the branch

class _Canvas:
    """The open canvas as the branch sees it: it can be read, but nobody waits for it nor moves a cursor on it."""

    def __init__(self, live: Any):
        self._live = live

    def wait_for_revision(self, *_a: Any, **_k: Any) -> None:
        return None

    def prepare_edit(self, *_a: Any, **_k: Any) -> None:
        return None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._live, name)


class BranchProjects(AppProjects):
    """The projects of the app with one of them copied, the first time it is touched, to a folder that goes away."""

    def __init__(self, live: AppProjects, folder: Path):
        super().__init__(folder, live.host_port, token_name=live.token_name)
        self.live = live
        self.canvas = _Canvas(live.canvas)

    def _load_index(self, id: str, *, include_archived: bool = False):
        root = self._project_path(id)
        if not (root / "project-index.json").is_file():
            with self.live.lock:
                source, index = self.live._load_index(id, include_archived=include_archived)
                snapshot = self.live._read_snapshot(source, index["revision"])
            (root / "revisions" / index["revision"]).mkdir(parents=True)
            write_json_atomic(root / "revisions" / index["revision"] / "snapshot.json", snapshot)
            write_json_atomic(root / "project-index.json", {**index, "revisions": [index["revision"]], "history": []})
        return super()._load_index(id, include_archived=include_archived)

    def media_folder(self, id: str):
        return self.live.media_folder(id)       # a picture is stored once, and only the pages that name it show it

    def get(self, id: str, revision: Optional[str] = None):
        try:
            return super().get(id, revision)
        except LookupError:
            if revision:                        # an earlier revision, to find where a piece was
                return self.live.get(id, revision)
            raise

    # The turn of the conversation and its count of rejected edits are the live ones: the agent is the same.
    def edit_turn(self, id: str):
        return self.live.edit_turn(id)

    def record_edit_rejection(self, *args: Any, **kwargs: Any):
        return self.live.record_edit_rejection(*args, **kwargs)

    def reset_edit_rejections(self, turn: str):
        return self.live.reset_edit_rejections(turn)


class BranchServices:
    """The app's services with the branch in place of the projects."""

    def __init__(self, live: Any, folder: Path):
        self._live = live
        self.app_projects = BranchProjects(live.app_projects, folder)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._live, name)


# ------------------------------------------------------------------------------------------------ the document

def _order(name: str) -> tuple[int, str]:
    """What others lean on goes first: styles, scripts and the common layout, then the pages."""
    return (0 if name.endswith((".css", ".js", ".svg")) else 1 if name == "layout.html" else 2, name)


def _editable(name: str, text: Any) -> bool:
    return name.endswith(TEXT) and name != "server.py" and isinstance(text, str) and len(text) < 1_500_000


def load(svc: Any, project_id: str) -> Optional[dict[str, Any]]:
    try:
        project = svc.app_projects.get(project_id)
    except (LookupError, ValueError):
        return None
    return {"files": [{"id": name, "text": project["files"][name]} for name in sorted(project["files"], key=_order)
                      if _editable(name, project["files"][name])]}


_DEFINED = (re.compile(r'\bid="([^"{}\s]+)"'), re.compile(r"\.(-?[A-Za-z_][\w-]*)(?=[^{}]*\{)"), re.compile(r"\[(data-[\w-]+)"), re.compile(r"(--[\w-]+)\s*:"),
            re.compile(r"@keyframes\s+([\w-]+)"), re.compile(r"\b(data-canvas-[\w-]+)"))


def _defines(change: Mapping[str, Any]) -> set[str]:
    """The names a style, a script or a piece of the common layout brings that were not there before."""
    path = fp.split_path(str(change["path"]))
    name = path[1] if len(path) > 1 else ""
    after = change.get("after")
    text = after.get("text", "") if isinstance(after, dict) else str(after or "")
    before = str(change.get("before") or "")
    if not name.endswith((".css", ".js", ".svg")) and name != "layout.html":
        return set()
    out = {found for pattern in _DEFINED for found in pattern.findall(text) if found not in before}
    if change["op"] == "insert":
        out.add(name.rsplit("/", 1)[-1])
    return {n for n in out if len(n) > 2}


def needs(change: Mapping[str, Any], waiting: Sequence[Mapping[str, Any]]) -> Iterable[str]:
    after = change.get("after")
    text = after.get("text", "") if isinstance(after, dict) else str(after or "")
    before = str(change.get("before") or "")
    for other in waiting:
        if any(re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", text) and n not in before for n in _defines(other)):
            yield other["id"]


def _themed(change: Mapping[str, Any]) -> bool:
    """A sheet that starts to speak with the family theme: it says nothing until the pages load the theme."""
    return change["op"] == "set" and "var(--hoard-" in str(change.get("after") or "") and "var(--hoard-" not in str(change.get("before") or "")


def _wears(change: Mapping[str, Any]) -> bool:
    """The page body that only gains the class of the theme."""
    classes = [re.search(r"""^<body\b[^>]*?\bclass\s*=\s*["']([^"']*)""", str(change.get(k) or "").strip(), re.I) for k in ("before", "after")]
    return bool(classes[1]) and set(classes[1].group(1).split()) - set(classes[0].group(1).split() if classes[0] else ()) == {"h"}


# ------------------------------------------------------------------------------------------------ the proposals of the app

class ProjectProposals(fp.Proposals):
    def __init__(self, data_dir: Path, services: Any, *, lang: str = "es", **options: Any):
        super().__init__(data_dir, app="vitruvius", ctx=lambda: _branch.get() or services(), sandbox=self._sandbox_of, **options)
        self.lang = lang
        self.kind(KIND, load=load, apply=self._apply, title=lambda svc, i: svc.app_projects.family_metadata(i)["name"],
                  label=self._place, url=lambda i, _path: f"/design/#/canvas/{i}", split=self._split, needs=needs)
        self.tools(self._catalogue(), call=self._run, rehearse=REHEARSED, things=self._things_of)

    @staticmethod
    def _catalogue() -> Sequence[Any]:
        from .agent_tools import TOOLS
        return TOOLS

    # ---- the family's hooks
    @contextlib.contextmanager
    def _sandbox_of(self, svc: Any) -> Iterator[None]:
        with tempfile.TemporaryDirectory(prefix="vitruvius-branch-", ignore_cleanup_errors=True) as folder:
            branch = BranchServices(svc, Path(folder))
            token = _branch.set(branch)
            try:
                yield None
            finally:
                _branch.reset(token)
                branch.app_projects.close()

    def _split(self, path: str, before: str, after: str) -> Optional[list[dict[str, Any]]]:
        parts = fp.split_path(path)
        if len(parts) != 3 or parts[0] != "files" or parts[2] != "text":
            return None
        return with_labels(parts[1], before, cuts(parts[1], before, after), self.lang)

    @staticmethod
    def _place(_doc: Any, path: str) -> str:
        parts = fp.split_path(path)
        return parts[1] if len(parts) > 1 else path

    def _apply(self, svc: Any, ref: fp.Ref, value: Any) -> None:
        projects = svc.app_projects
        name = ref.parts[1] if len(ref.parts) > 1 else ""
        current = projects.get(ref.id)
        gone = len(ref.parts) == 2 and value is fp.MISSING
        text = value.get("text", "") if isinstance(value, dict) else value
        if gone and name not in current["files"]:
            return
        if not name or not (gone or isinstance(text, str)):
            raise AppError("invalid_arguments", "Only the text of a file can be proposed.")
        author = {"kind": "person"}
        agent = self._agent_of(ref.change)
        if agent:
            author.update(via="proposal", agent=agent)
        projects.update(ref.id, {name: None if gone else text}, current["revision"], author=author, lang=self.lang)

    def _agent_of(self, change: Mapping[str, Any]) -> str:
        pid = str(change.get("id") or "").rsplit("-", 1)[0]
        row = self.db.one("SELECT agent FROM proposals WHERE id = ?", (pid,)) if pid else None
        return str(row["agent"] or "") if row is not None else ""

    @staticmethod
    def _things_of(_name: str, arguments: Mapping[str, Any], _result: Any) -> list[str]:
        ident = arguments.get("id") or arguments.get("project_id")
        return [project_uri(ident)] if isinstance(ident, str) and re.fullmatch(r"[a-f0-9]{16}", ident) else []

    def _run(self, svc: Any, name: str, arguments: dict[str, Any]) -> Any:
        """Run a tool. On the branch the revision asked for is the branch's own: nobody else writes there."""
        from .agent_tools import call_tool
        projects = svc.app_projects
        if isinstance(projects, BranchProjects):
            ident = str(arguments.get("id") or "")
            if "expected_revision" in arguments and arguments["expected_revision"]:
                arguments = {**arguments, "expected_revision": projects.get(ident)["revision"]}
            if name == "app_project_canvas_edit":
                projects.preview(ident)             # it counts the elements served, so the branch is served for a moment
        result = call_tool(svc, name, arguments, cap=False)
        if isinstance(projects, BranchProjects) and isinstance(result, dict):
            result = {k: v for k, v in result.items() if k not in ("undo", "preview", "preview_warning", "history", "revisions")}
            if "verified" in result:
                result["verified"] = {"measured": False, "note": "Está propuesto: la persona lo ve sobre la pieza, antes y después, y decide."}
            said = self.discarded_before(str(arguments.get("id") or ""))
            if said:
                result["discarded_before"] = said
        return result

    def discarded_before(self, ident: str, limit: int = 4) -> list[dict[str, str]]:
        """What the person did not want in this project and why, newest first, for whoever is about to propose again."""
        out: list[dict[str, str]] = []
        whole: dict[str, list[Any]] = {}             # a reason given for a whole decision is kept with the decision
        for row in self.db.query("SELECT id, proposal_id, label, why FROM changes WHERE uri = ? AND status = ? ORDER BY decided_ts DESC LIMIT 40", (project_uri(ident), fp.DISCARDED)):
            why = row["why"]
            if not why:
                pid = row["proposal_id"]
                if pid not in whole:
                    whole[pid] = self.db.query("SELECT why, discarded FROM decisions WHERE proposal_id = ? AND undone = 0 AND why != '' ORDER BY id DESC", (pid,))
                why = next((d["why"] for d in whole[pid] if row["id"] in json.loads(d["discarded"])), "")
            if why:
                out.append({"change": row["label"], "why": why})
            if len(out) == limit:
                break
        return out

    # ---- who proposes without saying so
    def plan(self, name: str, arguments: dict[str, Any], *, write: bool, mode: str = "", proposal: str = "", **rest: Any) -> Any:
        """An agent that works on the open canvas proposes, unless the person set that project to direct changes."""
        if write and not mode and not proposal and name in REHEARSED and not arguments.get("_mode") and not arguments.get("_proposal"):
            ident = str(arguments.get("id") or "")
            if arguments.get("operation") != "plan" and self._turn_proposes(ident):
                mode = "propose"
        return super().plan(name, arguments, write=write, mode=mode, proposal=proposal, **rest)

    def _turn_proposes(self, ident: str) -> bool:
        projects = self.context().app_projects
        try:
            turn, _lang = projects.edit_turn(ident)
            return turn is not None and projects.agent_edits(ident) == "propose"
        except (LookupError, ValueError):
            return False

    def turn_ended(self, ident: str) -> None:
        """The conversation finished its turn: what it left open is handed over."""
        for row in self.db.query("SELECT id FROM proposals WHERE uri = ? AND status = ?", (project_uri(ident), fp.OPEN)):
            if self._counts(row["id"])[fp.PENDING]:
                self.ready(row["id"])

    def _insert(self, pid: str, change: dict[str, Any]) -> dict[str, Any]:
        made = super()._insert(pid, change)
        if change["op"] == "set" and (re.search(r"<link\b[^>]*hoard-(theme|bridge)\.css", str(change.get("after") or "")) or _wears(change)):
            for other in self._changes(pid):
                if _themed(other) and other["status"] == fp.PENDING and other["uri"] == made["uri"] and other["path"] != made["path"]:
                    self._save(other, depends_on=[*other["depends_on"], made["id"]])
        return made

    # ---- deciding
    def decide(self, pid: str, *, keep: Any = None, discard: Any = None, **rest: Any) -> dict[str, Any]:
        """As the family's, and a style that only the discarded changes used goes with them."""
        if discard not in (None, "", [], "all"):
            changes = self._changes(pid)
            gone = {c["id"] for c in self._pick(changes, discard, (fp.PENDING, fp.STALE))}
            more = True
            while more:                                                          # a style may lean on another that leans on it
                more = False
                for change in changes:
                    users = [c for c in changes if change["id"] in c["depends_on"] and c["status"] != fp.DISCARDED]
                    if change["status"] == fp.PENDING and change["id"] not in gone and users and all(c["id"] in gone for c in users):
                        gone.add(change["id"])
                        more = True
            discard = [c["id"] for c in changes if c["id"] in gone]
        return self._as_one(pid, lambda: super(ProjectProposals, self).decide(pid, keep=keep, discard=discard, **rest))

    def undo(self, pid: str, *args: Any, **rest: Any) -> dict[str, Any]:
        return self._as_one(pid, lambda: super(ProjectProposals, self).undo(pid, *args, **rest))

    def _as_one(self, pid: str, work: Any) -> dict[str, Any]:
        """What is decided at once is one step of the project's history, however many files it saves."""
        row = self.db.one("SELECT uri FROM proposals WHERE id = ?", (pid,))
        ident = str(row["uri"] or "").rsplit("/", 1)[-1] if row is not None else ""
        projects = self.context().app_projects
        try:
            base = projects.get(ident)["revision"] if ident else ""
        except (LookupError, ValueError):
            base = ""
        out = work()
        if base:
            try:
                projects.fold(ident, base)
            except (LookupError, ValueError, OSError):
                pass                                                             # the changes are saved; only the list of steps is longer
        return out

    # ---- what the canvas paints
    def shown(self, ident: str, *, lang: str = "es") -> dict[str, Any]:
        """The proposals of a project with, for every change, its place in the open page and what goes there."""
        svc = self.context()
        project = svc.app_projects.get(ident)
        listed = self.list(uri=project_uri(ident), check=True)["proposals"]
        files: dict[str, str] = {}
        out = []
        for summary in listed:
            whole = self.get(summary["id"], check=False)
            changes = [self._view(c, project["files"], lang, files) for c in whole["changes"]]
            helps = {c["id"] for c in changes if c["support"]}
            for c in changes:
                c["needed_by"] = [o["n"] for o in changes if c["id"] in o["depends_on"]] if c["id"] in helps else []
            out.append({**{k: whole[k] for k in ("id", "title", "request", "summary", "agent", "status", "counts", "created_at", "ready_at")}, "changes": changes})
        return {"ok": True, "project": ident, "revision": project["revision"], "agent_edits": svc.app_projects.agent_edits(ident), "proposals": out, "files": files}

    def _view(self, change: Mapping[str, Any], files: Mapping[str, str], lang: str, sent: dict[str, str]) -> dict[str, Any]:
        out = {k: change[k] for k in ("id", "n", "op", "label", "reason", "status", "stale_reason", "depends_on", "undoable")}
        out.update({k: change.get(k) or "" for k in ("why", "decided_at")})
        if lang == "en" and self.lang == "es":
            out["label"] = in_english(out["label"])
        out.update(support=False, place=None, details=[], before=None, after=None, file="")
        if change["op"] == "call":
            return {**out, "tool": change["tool"], "after": change["after"]}
        parts = fp.split_path(change["path"])
        name = out["file"] = parts[1] if len(parts) > 1 else ""
        if len(parts) == 2:
            text = (change["after"] or {}).get("text", "") if isinstance(change["after"], dict) else ""
            if name.endswith(".css") and change["op"] == "insert" and change["status"] == fp.PENDING:
                sent[name] = re.sub(r"@font-face\s*\{[^{}]*\}", "", text)         # what the page needs to show it before it is saved; fonts weigh too much
            return {**out, "support": True, "after": text[:4000]}
        before, after = change["before"] or "", change["after"] or ""
        most = 200_000 if name.endswith(".css") else 20_000                       # a sheet that changes whole is painted whole
        out.update(before=before[:most], after=after[:most])
        text = files.get(name)
        spot = fp.locate(text, change["anchor"])[0] if text is not None and change["anchor"] and change["status"] == fp.PENDING else None
        if name.endswith(".css"):
            out["support"] = bool(change["op"] == "set" and not before.strip())
            out["details"] = [{**d, "name": noun(d, lang)} for d in _rule_changes(before, after)]
            if spot:
                sent[name] = text or ""
                whole = spot == (0, len(text or "")) and len(rules(after)) > 3
                out["place"] = {"kind": "css", "file": name, "start": spot[0], "end": spot[1], "selectors": ["body"] if whole else _selectors(after or before)}
            return out
        if not name.endswith(".html"):
            return out
        if re.match(r"<\w[^>]*>\s*\Z", before, re.S) and re.match(r"<\w[^>]*>\s*\Z", after, re.S):
            out["details"] = [{**d, "name": noun(d, lang)} for d in tag_changes(before, after)]
        if spot is None or text is None:
            return out
        place = _placed(text, name, spot, before, after)
        if place is None or place.get("head"):
            return {**out, "support": True, "place": place}
        holder = place.pop("_holder", None)
        if holder is not None:
            out["inside"] = named(holder.name, holder.attrs, text[holder.open_end:holder.end], lang)
        out["place"] = place
        if _wears(change):
            out["support"] = place["quiet"] = True                               # it goes with the sheets, not on its own
        return out


def _selectors(rule: str) -> list[str]:
    from .proposal_cuts import prelude, rules
    found = []
    for start, end in rules(rule)[:6]:
        head = prelude(rule[start:end])
        if head and not head.startswith("@"):
            found.append(head)
        elif "{" in rule[start:end]:
            inner = rule[start:end]
            found += _selectors(inner[inner.index("{") + 1:inner.rfind("}")])
    return found[:6]


def _rule_changes(before: str, after: str) -> list[dict[str, Any]]:
    from .proposal_cuts import declarations
    def body(rule: str) -> dict[str, str]:
        return declarations(rule[rule.index("{") + 1:rule.rfind("}")]) if "{" in rule and "{" not in rule[rule.index("{") + 1:] else {}
    left, right = body(before), body(after)
    return [{"property": p, "before": left.get(p), "after": right.get(p)} for p in dict.fromkeys([*left, *right]) if left.get(p) != right.get(p)]


def _placed(text: str, name: str, spot: tuple[int, int], before: str, after: str) -> Optional[dict[str, Any]]:
    """The place of a change in the served page, by the source position the preview writes on each element."""
    html = _HTML(text)
    at = lambda piece: html.location(name, piece.start)  # noqa: E731
    start, end = spot
    opening = bool(re.match(r"<\w", before))
    is_tag = opening and any(t.start == start and len(t.raw) == end - start for t in html.tags) and bool(re.match(r"<\w[^>]*>\s*\Z", after, re.S))
    if is_tag:
        path = enclosing(text, start, end, self_too=True)
        piece = path[-1]
        if any(p.name == "head" for p in path):
            return {"kind": "head", "head": True}
        fresh = _HTML(after).tags
        return {"kind": "tag", "at": at(piece), "tag": piece.name, "attrs": {k: v for k, v in (fresh[0].attrs if fresh else [])}, "_holder": piece}
    path = enclosing(text, start, end)
    holder = path[-1]
    if any(p.name == "head" for p in path):
        return {"kind": "head", "head": True, "html": after, "first": "stylesheet" not in text[:start]}
    kids = [i for i in holder.items if i.name]
    gone = [at(i) for i in kids if i.start >= start and i.end <= end and end > start]
    prev = [i for i in kids if i.end <= start]
    after_ = [i for i in kids if i.start >= end]
    whole = {"at": at(holder) if holder.name != "#page" else "", "prev": at(prev[-1]) if prev else "", "next": at(after_[0]) if after_ else "", "gone": gone, "html": after, "_holder": holder}
    if not gone and "<" not in after and "<" not in before:
        spans = [i for i in holder.items if not i.name and text[i.start:i.end].strip()]
        index = next((k for k, i in enumerate(spans) if i.start <= start and end <= i.end), 0)
        return {**whole, "kind": "text", "index": index, "alone": not kids, "before": before, "after": after}
    return {**whole, "kind": "nodes"}


def agent_edits_mode(value: Any) -> str:
    return value if value in MODES else MODES[0]
