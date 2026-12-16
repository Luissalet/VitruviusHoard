"""The live canvas's view of the copilot relay: Vitruvius's own stream hook for the shared relay.

The shared relay (``hoard_link.copilot.make_copilot_router``) hands every streamed answer to ``stream_hook``. On the
panel's own turn streams (``/api/chat_stream`` and its resumes) this module keeps only well-formed edit shapes, records
the first round's tool report and edit shapes on the project the run was started for, and credits the panel with the
controls an app-project tool removed (``removal_receipt``). While the stream is open, the pieces selected when the person
sent the turn stay the target of the agent's calls that name none. Everything else passes through untouched."""
import json
import logging
import math
import re


async def observe_removals(chunks, projects, project, *, diagnose=False):
    """Filter edit shapes on every delivery and record diagnostics on the original turn."""
    from starlette.concurrency import run_in_threadpool
    from .app_projects import AppProjects

    first_report = diagnose
    async def record(recorder, *args):
        try:
            await run_in_threadpool(recorder, project, *args)
        except (LookupError, ValueError):
            pass  # The project may have been archived while the turn ran.
        except OSError:
            logging.getLogger(__name__).warning("Could not save panel data (storage_error)")

    async def inspect(line):
        nonlocal first_report
        if not line.startswith(b"data:"):
            return line
        try:
            event = json.loads(line[5:])
        except (ValueError, RecursionError):
            if re.search(rb'"type"\s*:\s*"panel_edit_shape"', line):
                return None
            return line
        if not isinstance(event, dict):
            return line
        kind = event.get("type")
        if kind == "panel_edit_shape":
            shape = AppProjects.validate_panel_edit_shape(event)
            if shape is None:
                return None
            clean = {"type": kind, **shape}
            if diagnose and project is not None:
                await record(projects.record_panel_edit_shape, clean)
            return b"data: " + json.dumps(clean, separators=(",", ":")).encode("ascii") + line[len(line.rstrip(b"\r\n")):]
        if project is not None and len(line) <= 512 * 1024:
            if kind == "tool_output":
                receipt = removal_receipt(event, project)
                if receipt is not None:
                    await record(projects.credit_assistant_removal, *receipt)
            elif kind == "panel_tools" and first_report:
                first_report = False
                await record(projects.record_panel_tools, event)
        return line

    # The producer emits one JSON object per data line. Wait for that line,
    # since a diagnostic may arrive split anywhere across transport chunks.
    pending = bytearray()
    discard_separator = False
    async for chunk in chunks:
        *lines, tail = chunk.split(b"\n")
        for part in lines:
            pending.extend(part)
            pending.append(10)
            line = bytes(pending)
            pending.clear()
            if discard_separator and line in (b"\n", b"\r\n"):
                discard_separator = False
                continue
            output = await inspect(line)
            discard_separator = output is None
            if output is not None:
                yield output
        pending.extend(tail)
    if pending:
        output = await inspect(bytes(pending))
        if output is not None:
            yield output


def removal_receipt(event, project):
    try:
        if (event.get("exit_code") != 0
                or not isinstance(event.get("call_id"), str) or not event["call_id"]
                or not re.fullmatch(r"mcp__[A-Za-z0-9_-]+__app_project_(update|patch|edit_source|canvas_edit|add_voice_assistant|refresh_voice_assistant)",
                                    event.get("tool", ""))):
            return None
        output = event["output"]
        receipt = json.loads(output) if isinstance(output, str) else output
        undo = (receipt.get("undo") or {}).get("arguments") or {}
        ts = receipt.get("updated_ts", undo.get("expected_updated_ts"))
        revision = receipt.get("revision")
        if (receipt.get("id", undo.get("id")) == project and receipt.get("changed") is not False
                and isinstance(revision, str) and re.fullmatch(r"[a-f0-9]{20}", revision)
                and type(ts) is float and math.isfinite(ts)):
            return revision, ts
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        return None
    return None


async def stream_hook(chunks, turn):
    """Filter edit shapes and credit removals on the panel's own turn streams (``RelayTurn`` from the shared relay)."""
    if turn.route != "/api/chat_stream" and not turn.resume:
        async for chunk in chunks:
            yield chunk
        return
    request = turn.request
    services = getattr(request.app.state, "services", None) if request is not None else None
    projects = getattr(services, "app_projects", None)
    project = turn.project if projects is not None and isinstance(turn.project, str) \
        and re.fullmatch(r"[a-f0-9]{16}", turn.project) else None
    diagnose = turn.method == "POST" and not turn.replay  # the report belongs to the stream that opens a run
    from .canvas_intents import hold, release

    held, finished = project and hold(project, resumed=turn.resume), False
    try:
        async for chunk in observe_removals(chunks, projects, project, diagnose=diagnose):
            yield chunk
        finished = True
    finally:
        if held:
            release(project, held, finished=finished)
