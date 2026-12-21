"""Values of a record as a person reads them on the page, and back."""

from __future__ import annotations

import re
from datetime import date

TYPES = ("text", "long", "price", "number", "date", "image", "link", "yesno")
_MONTHS = {
    "es": "ene feb mar abr may jun jul ago sept oct nov dic".split(),
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
}
_SYMBOLS = {"EUR": "€", "USD": "$", "GBP": "£"}
_IMAGE = re.compile(r"^(?:data:image/|\S+\.(?:png|jpe?g|webp|avif|gif|svg)(?:\?\S*)?$)", re.I)
_LINK = re.compile(r"^(?:https?://|mailto:|tel:)\S+$", re.I)
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ].*)?$")


def _grouped(value, decimals, lang):
    text = f"{value:,.{decimals}f}"
    if lang == "en":
        return text
    text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    whole = text.split(",")[0].lstrip("-")
    return text.replace(".", "") if len(whole) == 5 and decimals == 0 else text


def number(value):
    """A number from what somebody typed: 1.284,50 €, 1,284.50, 12 kg… None when it is not one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    text = re.sub(r"[^\d.,\-]", "", str(value or ""))
    if not re.search(r"\d", text) or re.search(r"\d-\d", str(value)):
        return None
    comma, dot = text.rfind(","), text.rfind(".")
    if comma >= 0 and dot >= 0:
        text = text.replace(".", "").replace(",", ".") if comma > dot else text.replace(",", "")
    elif comma >= 0:
        text = text.replace(",", ".") if text.count(",") == 1 and len(text) - comma != 4 else text.replace(",", "")
    elif dot >= 0 and (text.count(".") > 1 or (len(text) - dot == 4 and not text.startswith("0"))):
        text = text.replace(".", "")
    try:
        found = float(text)
    except ValueError:
        return None
    return int(found) if found == int(found) else found


def shown(value, field, lang="es"):
    """The text a visitor reads."""
    if value is None or value == "":
        return ""
    kind = field.get("type", "text")
    if kind in {"price", "number"}:
        found = number(value)
        if found is None:
            return str(value)
        if kind == "number":
            decimals = 0 if found == int(found) else min(3, len(f"{found:.6f}".rstrip("0").split(".")[1]))
            return _grouped(found, decimals, lang) + (f" {field['unit']}" if field.get("unit") else "")
        symbol = _SYMBOLS.get(field.get("currency") or "EUR", field.get("currency") or "€")
        amount = _grouped(found, 2, lang)
        return f"{symbol}{amount}" if lang == "en" else f"{amount} {symbol}"
    if kind == "date":
        found = _ISO.match(str(value))
        if not found:
            return str(value)
        year, month, day = map(int, found.groups())
        return f"{day} {_MONTHS[lang if lang in _MONTHS else 'en'][min(12, max(1, month)) - 1]} {year}"
    if kind == "yesno":
        yes = value if isinstance(value, bool) else str(value).strip().lower() in {"1", "si", "sí", "yes", "true", "x", "verdadero"}
        return ("Sí" if yes else "No") if lang != "en" else ("Yes" if yes else "No")
    return str(value)


def read(text, field, lang="es"):
    """What to store for a text written on the page in place of a value."""
    kind = field.get("type", "text")
    if kind in {"price", "number"}:
        found = number(text)
        return text if found is None else found
    if kind == "date":
        found = re.match(r"^(\d{1,2})\s+(\w+)\.?\s+(\d{4})$", text.strip())
        if found:
            months = [name.lower()[:3] for name in _MONTHS[lang if lang in _MONTHS else "en"]]
            name = found[2].lower()[:3]
            if name in months:
                return date(int(found[3]), months.index(name) + 1, int(found[1])).isoformat()
        found = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", text.strip())
        if found:
            try:
                return date(int(found[3]), int(found[2]), int(found[1])).isoformat()
            except ValueError:
                return text
    return text


def guess(label, values):
    """The kind of a column, from its heading and what it holds."""
    present = [str(value).strip() for value in values if str(value if value is not None else "").strip()]
    if not present:
        return "image" if re.search(r"foto|imagen|image|photo|picture", label, re.I) else "text"
    if all(_IMAGE.match(value) for value in present):
        return "image"
    if all(_LINK.match(value) for value in present):
        return "link"
    if all(_ISO.match(value) or re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", value) for value in present):
        return "date"
    numbers = [number(value) for value in present]
    amount = all(found is not None for found in numbers) and all(re.match(r"^[^\w]*[\d.,\s-]+\s*(?:€|\$|£|eur|euros)?$", value, re.I) for value in present)
    if amount and (re.search(r"precio|price|pvp|importe|coste|cost|tarifa|amount", label, re.I)
                   or all(re.search(r"[€$£]|eur", value, re.I) for value in present)):
        return "price"
    if amount and not re.search(r"ref|sku|c[oó]digo|code|tel|phone|cp|postal|isbn|a[nñ]o|year", label, re.I) and not any(
            re.match(r"^0\d", value) for value in present):
        return "number"
    if {value.lower() for value in present} <= {"si", "sí", "no", "yes", "true", "false", "x", "verdadero", "falso"}:
        return "yesno"
    if max(map(len, present)) > 140 or any("\n" in value for value in present):
        return "long"
    return "text"


def stored(value, kind):
    """A cell of a table as the record keeps it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    if kind in {"price", "number"}:
        found = number(value)
        return found if found is not None else str(value).strip()
    if kind == "date":
        return read(str(value).strip(), {"type": "date"})
    return value if isinstance(value, (int, float)) and kind == "yesno" else str(value).strip()
