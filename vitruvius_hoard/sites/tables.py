"""Rows for a collection: a file, what was copied from a sheet, or a table of another app through the hub."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 2000


def _headed(rows):
    rows = [["" if cell is None else cell for cell in row] for row in rows]
    rows = [row for row in rows if any(str(cell).strip() for cell in row)]
    if len(rows) < 2:
        raise ValueError("La tabla necesita una fila de títulos y al menos otra con datos / "
                         "The table needs a row of headings and at least one with data")
    if len(rows) - 1 > MAX_ROWS:
        raise ValueError(f"La tabla tiene {len(rows) - 1} filas y el máximo es {MAX_ROWS} / "
                         f"The table has {len(rows) - 1} rows and the limit is {MAX_ROWS}")
    width = max(len(row) for row in rows)
    rows = [[*row, *[""] * (width - len(row))] for row in rows]
    return [str(cell).strip() for cell in rows[0]], rows[1:]


def from_text(text):
    """Comma, semicolon or tab separated text, or a JSON list of objects."""
    text = text.lstrip("\ufeff")
    if text.lstrip()[:1] in "[{":
        try:
            return from_json(json.loads(text))
        except ValueError as error:
            if text.lstrip()[0] == "{" or text.lstrip().startswith("[{"):
                raise ValueError("El JSON no es una lista de fichas / The JSON is not a list of records") from error
    first = text.split("\n", 1)[0]
    separator = max("\t;,|", key=first.count)
    if not first.count(separator):
        separator = ","
    return _headed(csv.reader(io.StringIO(text), delimiter=separator))


def from_json(data):
    if isinstance(data, dict):
        if isinstance(data.get("columns"), list) and isinstance(data.get("rows"), list):
            columns = [column.get("name") or column.get("label") if isinstance(column, dict) else column for column in data["columns"]]
            rows = [[row.get(name) for name in columns] if isinstance(row, dict) else row for row in data["rows"]]
            return _headed([columns, *rows])
        data = next((value for value in data.values() if isinstance(value, list) and value and isinstance(value[0], dict)), None)
    if not isinstance(data, list) or not data or not all(isinstance(row, dict) for row in data):
        raise ValueError("El JSON no es una lista de fichas / The JSON is not a list of records")
    columns = list(dict.fromkeys(key for row in data for key in row if key != "id"))
    return _headed([columns, *[[row.get(key) if not isinstance(row.get(key), (dict, list)) else "" for key in columns] for row in data]])


def from_bytes(name, data, sheet=None):
    """A CSV, TSV, JSON, XLSX or ODS file. Returns (columns, rows, names of its sheets)."""
    if len(data) > MAX_BYTES:
        raise ValueError("El fichero supera 20 MB / The file is larger than 20 MB")
    suffix = Path(name).suffix.lower()
    if suffix in {".xlsx", ".xlsm"} or data[:2] == b"PK" and suffix != ".ods":
        from ..hoard_link.docs.readers_lite import read_xlsx

        units = [unit for unit in read_xlsx(data, max_rows=MAX_ROWS + 1) if unit.get("text")]
        if not units:
            raise ValueError("La hoja está vacía / The sheet is empty")
        chosen = next((unit for unit in units if unit.get("title") == sheet), units[0])
        columns, rows = _headed([line.split(" | ") for line in chosen["text"].split("\n")])
        return columns, rows, [unit.get("title") for unit in units]
    if suffix in {".xls", ".ods", ".pdf", ".docx"}:
        raise ValueError("Guarda la tabla como XLSX o CSV / Save the table as XLSX or CSV")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    return (*from_text(text), [])


# ------------------------------------------------------------------------------------------------ the hub

def _hub(path, timeout=20.0):
    from ..hoard_link import family
    from ..hoard_link._hubclient import fetch

    status, body = fetch(family._hub() + path, None, method="GET", timeout=timeout, headers=family._headers())
    if status is None:
        raise ValueError("El Hub no está en marcha. Ábrelo o trae la tabla en un fichero / "
                         "The hub is not running. Open it or bring the table as a file")
    if status != 200 or not isinstance(body, dict) or body.get("ok") is False:
        raise ValueError("El Hub no ha podido dar la tabla / The hub could not give the table")
    return body


def in_family(query=""):
    """The tables of the other apps that can fill a collection."""
    from urllib.parse import urlencode

    body = _hub("/api/things?" + urlencode({"type": "table", "q": query, "limit": 60}))
    return [{"uri": row["uri"], "title": row.get("title"), "app": row.get("app_name") or row.get("app"),
             "summary": row.get("summary"), "updated": row.get("updated"), "revision": row.get("revision")}
            for row in body.get("things", []) if any(str(kind).startswith("table") for kind in row.get("formats") or ["table"])]


def from_family(uri):
    """A table of another app: (columns, rows, {title, revision})."""
    from urllib.parse import urlencode

    body = _hub("/api/things/material?" + urlencode({"uri": uri, "type": "table/csv,table/json,table/tsv,table/xlsx"}), timeout=60.0)
    told = {"title": body.get("title") or "", "revision": body.get("revision")}
    if body.get("json") is not None:
        return (*from_json(body["json"]), told)
    if body.get("text"):
        return (*from_text(body["text"]), told)
    if body.get("path"):
        path = Path(body["path"])
        columns, rows, _ = from_bytes(path.name, path.read_bytes())
        return columns, rows, told
    raise ValueError("El Hub no ha podido dar la tabla / The hub could not give the table")
