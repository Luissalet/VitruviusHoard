"""Source positions for rendered project templates and edits to their literal HTML."""
from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import PurePosixPath

_MARKER = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
_GENERATED_HTML = {"table", "form"}
_VOID = set("area base br col embed hr img input link meta param source track wbr".split())
_RAW = set("script style xmp iframe noembed noframes plaintext".split())
_TEXT_ONLY = _RAW | {"title", "textarea"}
_TAG_NAME = re.compile(r"<[^\t\n\f\r />]+")
_SPACE = "\t\n\f\r "
_ATTRIBUTE = re.compile(
    r"""[\t\n\f\r ]+(?P<name>[^\t\n\f\r "'<>/=]+)"""
    r"""(?:[\t\n\f\r ]*=[\t\n\f\r ]*(?:"(?P<double>[^"]*)"|'(?P<single>[^']*)'|(?P<bare>[^\t\n\f\r "'=<>\x60]+)))?"""
)
_ATTRIBUTE_NAME = re.compile(r"""[^\s"'<>/=\x00]+""")
_MAP_ATTRIBUTES = {"data-vsrc", "data-vgen"}
BOOKING_PUBLIC_PAGE = "public/index.html"


class SourceMapError(ValueError):
    def __init__(self, message, spanish):
        super().__init__(message)
        self.spanish = spanish


@dataclass
class _Tag:
    name: str
    start: int
    raw: str
    attrs: list
    top_level: bool
    parent: tuple[str, int] | None
    text: list[tuple[int, int]] = field(default_factory=list)
    end: int | None = None


class _HTML(HTMLParser):
    # Retain raw spans even for entities, and treat CSS and RCDATA as text.
    CDATA_CONTENT_ELEMENTS = tuple(_TEXT_ONLY)

    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0, *(match.end() for match in re.finditer("\n", source))]
        self.tags = []
        self.stack = []
        self.text = []
        self.feed(source)
        self.close()

    def parse_html_declaration(self, index):
        # Older parsers raise on unknown marked sections instead of treating them as comments.
        try:
            return super().parse_html_declaration(index)
        except AssertionError:
            return self.parse_bogus_comment(index)

    def _offset(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def location(self, filename, offset):
        line = bisect_right(self.lines, offset)
        return f"{filename}:{line}:{offset - self.lines[line - 1] + 1}"

    def _open(self, name, attrs, *, closed=False):
        parent = self.stack[-1] if self.stack else None
        tag = _Tag(name, self._offset(), self.get_starttag_text(), attrs, parent is None,
                   (parent.name, parent.start) if parent else None)
        self.tags.append(tag)
        if not closed and name not in _VOID:
            self.stack.append(tag)

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs, closed=True)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index].name == tag:
                close = self.source.find(">", self._offset())
                if close >= 0:
                    self.stack[index].end = close + 1
                del self.stack[index:]
                break

    def _data(self, start, end):
        parent = self.stack[-1] if self.stack else None
        if parent:
            self._append_span(parent.text, start, end)
        if parent is None or parent.name not in _TEXT_ONLY:
            self._append_span(self.text, start, end)

    @staticmethod
    def _append_span(spans, start, end):
        if spans and spans[-1][1] == start:
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))

    def handle_data(self, data):
        start = self._offset()
        self._data(start, start + len(data))

    def _entity(self, token):
        start = self._offset()
        end = start + len(token)
        self._data(start, end + self.source.startswith(";", end))

    def handle_entityref(self, name):
        self._entity("&" + name)

    def handle_charref(self, name):
        self._entity("&#" + name)


def _control_kind(tag, attrs):
    kind = (attrs.get("type") or "").lower()
    if tag == "button":
        return kind if kind in {"reset", "button"} else "submit"
    if tag == "input":
        if kind in {"submit", "image", "reset", "button"}:
            return "submit" if kind == "image" else kind
        return None if kind == "hidden" else "input:" + (kind or "text")
    return tag if tag in {"select", "textarea"} else None


@dataclass(frozen=True)
class FormControl:
    kind: str
    name: str | None
    element_id: str | None
    fragment: str
    label: str | None = None

    @property
    def label_ref(self):
        return f"label:{self.label}" if self.label and not (self.element_id or self.name) else None

    def matches(self, ref):
        return ref in (self.element_id, self.name)


@dataclass(eq=False)
class FormControls:
    index: int
    element_id: str | None
    name: str | None
    controls: list[FormControl] = field(default_factory=list)
    hidden_controls: list[FormControl] = field(default_factory=list)
    identifiers: set[str] = field(default_factory=set)

    @property
    def key(self):
        return ("id", self.element_id) if self.element_id else ("name", self.name) if self.name else None

    @property
    def ref(self):
        return self.element_id or self.name or f"@{self.index}"

    def matches(self, ref):
        return ref in (self.element_id, self.name, f"@{self.index}") or (
            self.element_id is not None and ref == f"#{self.element_id}"
        )

    def control_ref(self, control):
        for ref in (control.element_id, control.name):
            if ref and sum(other.matches(ref) for other in self.controls) == 1:
                return ref
        if control.label_ref and sum(
            other.label == control.label for other in (*self.controls, *self.hidden_controls)
        ) == 1:
            return control.label_ref
        return None

    def has_label(self, label):
        return any(control.label == label for control in (*self.controls, *self.hidden_controls))


def _control_label(source, text, label, control):
    if label.end is None:
        return ""
    content = []
    first = bisect_left(text, (label.start,))
    control_end = control.end if control.end is not None else control.start + len(control.raw)
    for index in range(first, len(text)):
        start, end = text[index]
        if start >= label.end:
            break
        if end <= control.start or start >= control_end:
            content.append(unescape(source[start:end]))
    return " ".join("".join(content).split())


def _form_controls(source):
    forms, ids, owners = {}, {}, {}
    explicit_labels = defaultdict(list)
    controls, inert = [], set()
    parsed = _HTML(source)
    wrapping_labels, last_child = {}, {}
    occupied_labels = set()
    for tag in parsed.tags:
        parent = tag.parent[1] if tag.parent else None
        if tag.name in {"template", "noscript"} or parent in inert:
            inert.add(tag.start)
            continue
        attrs = dict(tag.attrs)
        if tag.name == "label" and attrs.get("for"):
            explicit_labels[attrs["for"]].append(tag)
        previous = last_child.get(parent)
        last_child[parent] = tag
        wrapper = wrapping_labels.get(parent)
        wrapping_labels[tag.start] = tag if tag.name == "label" else wrapper
        owner = owners.get(parent)
        if tag.name == "form" and owner is None:
            owner = tag.start
            form_id, form_name = attrs.get("id"), attrs.get("name")
            if form_id:
                ids.setdefault(form_id, owner)
            forms[owner] = FormControls(len(forms) + 1, form_id, form_name)
        owners[tag.start] = owner
        kind = _control_kind(tag.name, attrs)
        if kind or tag.name == "input":
            explicit_owner = (attrs["form"] or "") if "form" in attrs else None
            label = wrapper
            if wrapper is not None:
                occupied_labels.add(wrapper.start)
            elif previous and previous.name == "label" and previous.start not in occupied_labels:
                label = previous
            if label is not None and "for" in dict(label.attrs):
                label = None
            controls.append((owner, explicit_owner, kind, tag, attrs, label))

    for owner, explicit_owner, kind, tag, attrs, implicit_label in controls:
        if explicit_owner is not None:
            owner = ids.get(explicit_owner)
        if owner not in forms:
            continue
        form = forms[owner]
        name, element_id = attrs.get("name"), attrs.get("id")
        form.identifiers.update(ref for ref in (element_id, name) if ref)
        labels = list(explicit_labels.get(element_id, ()))
        if implicit_label is not None:
            labels.append(implicit_label)
        label = " ".join(filter(None, (_control_label(source, parsed.text, item, tag)
                                       for item in sorted(labels, key=lambda item: item.start)))) or None
        fragment = source[tag.start:tag.end] if tag.end is not None else tag.raw
        control = FormControl(kind or "input:hidden", name, element_id, fragment, label)
        (form.controls if kind else form.hidden_controls).append(control)
    return list(forms.values())


def _control_counts(controls):
    counts = Counter()
    for control in controls:
        counts[(control.kind, None)] += 1
        if control.name:
            counts[(control.kind, control.name)] += 1
    return counts


def _anonymous_form_pairs(before, after):
    def changed(forms, opposite):
        matches = Counter(frozenset(_control_counts(form.controls).items()) for form in opposite)
        remaining = []
        for form in forms:
            signature = frozenset(_control_counts(form.controls).items())
            if matches[signature]:
                matches[signature] -= 1
            else:
                remaining.append((form, {control.name for control in form.controls if control.name}))
        return remaining

    old_forms = changed(before, after)
    new_forms = changed(after, before)
    if len(old_forms) == len(new_forms) == 1:
        yield old_forms[0][0], new_forms[0][0]
        return

    matches = [(old, new) for old, old_names in old_forms for new, new_names in new_forms if old_names & new_names]
    old_counts = Counter(old for old, _ in matches)
    new_counts = Counter(new for _, new in matches)
    for old, new in matches:
        if old_counts[old] == new_counts[new] == 1:
            yield old, new


def _unchanged_anonymous_forms(before, after, label_forms):
    # The installed guard skips equal signatures. Resolve label declarations in
    # those forms only when the original and resulting form pair is unambiguous.
    def by_signature(forms):
        grouped = defaultdict(list)
        for form in forms:
            grouped[frozenset(_control_counts(form.controls).items())].append(form)
        return grouped

    new = by_signature(after)
    for signature, original in by_signature(before).items():
        current = new.get(signature, ())
        if len(original) == len(current) == 1 and original[0].ref in label_forms:
            yield original[0], current[0]


def form_control_edits(before, after, *, include_removed=False, label_forms=()):
    """Pair retained literal forms using their identity or the existing anonymous-form checks."""
    before_forms, after_forms = _form_controls(before), _form_controls(after)

    def grouped(forms):
        counts = Counter(form.key for form in forms)
        unique = {form.key: form for form in forms if form.key is not None and counts[form.key] == 1}
        return unique, [form for form in forms if form.key is None]

    old_named, old_anonymous = grouped(before_forms)
    new_named, new_anonymous = grouped(after_forms)
    retained = [(form, new_named[key]) for key, form in old_named.items() if key in new_named]
    retained.extend(_anonymous_form_pairs(old_anonymous, new_anonymous))
    if label_forms:
        retained.extend(_unchanged_anonymous_forms(old_anonymous, new_anonymous, label_forms))
    if include_removed:
        matched = {old for old, _ in retained}
        for old in before_forms:
            if old not in matched and old.key is not None and not any(new.key == old.key for new in after_forms):
                retained.append((old, None))
    return retained


def missing_form_control(before, after, *, preserve_ids=False):
    """Report the first lost control, preferring its actual removed fragment."""
    if preserve_ids:
        old_ids = Counter(control.element_id for control in before if control.element_id)
        new_ids = {control.element_id for control in after}
        for control in before:
            if control.element_id and old_ids[control.element_id] == 1 and control.element_id not in new_ids:
                return control, control.name
    missing = _control_counts(before) - _control_counts(after)
    if not missing:
        return None
    kind, name = next((key for key in missing if key[1]), next(iter(missing)))
    candidates = [control for control in before if control.kind == kind and (not name or control.name == name)]
    current = Counter(control.fragment for control in after if control.kind == kind and (not name or control.name == name))
    for control in candidates:
        if (control.element_id and sum(item.element_id == control.element_id for item in before) == 1
                and not any(item.element_id == control.element_id for item in after)):
            return control, name
    for control in candidates:
        if not current[control.fragment]:
            return control, name
        current[control.fragment] -= 1
    return candidates[0], name


def _apply(source, edits):
    parts = []
    cursor = 0
    for start, end, value in sorted(edits):
        parts.extend((source[cursor:start], value))
        cursor = end
    parts.append(source[cursor:])
    return "".join(parts)


def _tag_end(tag):
    return tag.start + _TAG_NAME.match(tag.raw).end()


def _annotation(tag, vsrc, marker=None):
    position = _tag_end(tag)
    attributes = f' data-vsrc="{escape(vsrc, quote=True)}"'
    if marker:
        attributes += f' data-vgen="{marker}"'
    return position, position, attributes


def render_template(root, path, values):
    """Annotate openings and generated fragment roots before emitting rendered HTML."""
    source = path.read_bytes().decode("utf-8")
    filename = path.relative_to(root).as_posix()
    parsed = _HTML(source)
    edits = [_annotation(tag, parsed.location(filename, tag.start)) for tag in parsed.tags]
    text_spans = iter(parsed.text)
    span = next(text_spans, None)
    for match in _MARKER.finditer(source):
        name = match[1]
        if name not in values:
            continue
        value = values[name]
        if name in _GENERATED_HTML:
            while span and span[1] <= match.start():
                span = next(text_spans, None)
            if span and span[0] <= match.start() and match.end() <= span[1]:
                vsrc = parsed.location(filename, match.start())
                fragment = _HTML(value)
                value = _apply(value, [_annotation(tag, vsrc, name) for tag in fragment.tags if tag.top_level])
        edits.append((match.start(), match.end(), value))
    return _apply(source, edits)


def annotate_booking_text(source):
    """Map literal text in the booking home, leaving the script-owned subtrees alone."""
    parsed = _HTML(source)
    generated = set()
    edits = []
    for tag in parsed.tags:
        attrs = dict(tag.attrs)
        if ("data-label" in attrs or attrs.get("id") in {"catalogue", "description", "results", "confirmation"}
                or tag.parent and tag.parent[1] in generated):
            generated.add(tag.start)
        elif tag.name not in _TEXT_ONLY and _direct_text_spans(source, tag):
            edits.append(_annotation(tag, parsed.location(BOOKING_PUBLIC_PAGE, tag.start)))
    return _apply(source, edits)


def first_changed_source(filename, old, new):
    """Find the first edited opening tag or owning literal text node in the old HTML."""
    offset = next((i for i, (a, b) in enumerate(zip(old, new)) if a != b), min(len(old), len(new)))
    parsed = _HTML(old)
    for tag in reversed(parsed.tags):
        if tag.start <= offset < tag.start + len(tag.raw) or any(
            start <= offset <= end for start, end in tag.text
        ):
            return parsed.location(filename, tag.start)
    return None


def source_count(rendered, vsrc):
    """Count actual markup attributes, excluding strings in comments and raw text."""
    return sum(next((value for name, value in tag.attrs if name == "data-vsrc"), None) == vsrc
               for tag in _HTML(rendered).tags)


def source_position(vsrc):
    match = re.fullmatch(r"(.+):([1-9][0-9]*):([1-9][0-9]*)", vsrc)
    if match:
        filename, line, column = match.groups()
        path = PurePosixPath(filename)
        if (filename in ("layout.html", BOOKING_PUBLIC_PAGE) or
                path.parts[:1] == ("pages",) and path.suffix == ".html" and
                filename == path.as_posix() and ".." not in path.parts and
                "\\" not in filename and ":" not in filename):
            return filename, int(line), int(column)
    raise SourceMapError("Expected a source position in layout.html, pages/**/*.html or public/index.html",
                         "Se esperaba una posición en layout.html, pages/**/*.html o public/index.html")


def _generated(marker):
    return SourceMapError(
        f"Comes from {{{{{marker}}}}}. Change it in the project fields or styles.",
        f"Viene de {{{{{marker}}}}}. Cámbialo en los campos o los estilos del proyecto.",
    )


def _reject_marker(raw):
    marker = _MARKER.search(raw)
    if marker:
        raise _generated(marker[1])


def _conflict():
    return SourceMapError("The source position no longer points to the expected HTML tag. Open the current preview.",
                          "La posición ya no apunta a la etiqueta HTML esperada. Abre la vista previa actual.")


def _literal(value):
    # An authored literal containing template syntax must display exactly as typed.
    return _MARKER.sub(lambda match: "&#123;&#123;" + match[1] + "}}", escape(value, quote=True))


def _direct_text_spans(source, tag):
    return [(start, end) for start, end in tag.text if source[start:end].strip(_SPACE)]


def project_text_field(source, tag, index):
    """Recognise a complete text binding, excluding mixed text and generated markup."""
    spans = _direct_text_spans(source, tag)
    if tag.name not in _RAW and 0 <= index < len(spans):
        start, end = spans[index]
        marker = _MARKER.fullmatch(source[start:end].strip(_SPACE))
        if marker and marker[1] in {"name", "description"}:
            return marker[1]
    return None


def _text_edit(source, tag, change):
    if tag.name in _RAW:
        raise SourceMapError("Edit script or style contents in the source file.",
                             "Edita el contenido de scripts o estilos en el fichero fuente.")
    spans = _direct_text_spans(source, tag)
    if "index" in change:
        index = change["index"]
        if not 0 <= index < len(spans):
            raise _conflict()
        start, end = spans[index]
        _reject_marker(source[start:end])
    else:
        for start, end in spans:
            _reject_marker(source[start:end])
        if len(spans) != 1:
            raise SourceMapError("This tag needs a single direct literal text node. Edit the source file.",
                                 "La etiqueta necesita un solo nodo de texto literal directo. Edita el fichero fuente.")
        start, end = spans[0]
    raw = source[start:end]
    start += len(raw) - len(raw.lstrip(_SPACE))
    end -= len(raw) - len(raw.rstrip(_SPACE))
    raw_value = source[start:end]
    old = unescape(raw_value)
    if "original" in change and unescape(raw_value.replace("\r\n", "\n").replace("\r", "\n")) != change["original"]:
        raise _conflict()
    value = change["value"]
    if old == value:
        return source
    return source[:start] + _literal(value) + source[end:]


def _attributes(tag):
    start = _TAG_NAME.match(tag.raw).end()
    end = len(tag.raw) - 1
    attributes = []
    for match in _ATTRIBUTE.finditer(tag.raw, start, end):
        if match.start() != start:
            break
        attributes.append(match)
        start = match.end()
    if tag.raw[start:end].strip(_SPACE) not in {"", "/"}:
        raise SourceMapError("The opening tag has ambiguous attribute syntax. Edit the source file.",
                             "La etiqueta de apertura tiene atributos ambiguos. Edita el fichero fuente.")
    return attributes


def _attribute_edit(source, tag, change):
    name = "class" if change["kind"] == "class" else change["name"].lower()
    if not _ATTRIBUTE_NAME.fullmatch(name) or name in _MAP_ATTRIBUTES:
        raise SourceMapError("Invalid or reserved HTML attribute.", "Atributo HTML no válido o reservado.")
    matches = [match for match in _attributes(tag) if match["name"].lower() == name]
    if len(matches) > 1:
        raise SourceMapError("The opening tag repeats this attribute. Edit the source file.",
                             "La etiqueta repite este atributo. Edita el fichero fuente.")
    match = matches[0] if matches else None
    group = next((group for group in ("double", "single", "bare") if match and match[group] is not None), None)
    raw = match[group] if group else ""
    _reject_marker(raw)
    old = unescape(raw)
    value = change["value"]
    if change["kind"] == "class":
        if not value or re.search(r"[\t\n\f\r \x00]", value):
            raise SourceMapError("Supply a single CSS class.", "Indica una sola clase CSS.")
        classes = re.findall(r"[^\t\n\f\r ]+", old)
        present = value in classes
        if (change["operation"] == "add") == present:
            return source
        value = " ".join(classes + [value] if change["operation"] == "add" else [item for item in classes if item != value])
    if value is None:
        if not match:
            return source
        start, end = match.span()
        replacement = ""
    elif group and value == old:
        return source
    elif group:
        start, end = match.span(group)
        replacement = _literal(value)
        if group == "bare" and (not replacement or re.search(r"[\t\n\f\r =\x60]", replacement)):
            replacement = '"' + replacement + '"'
    elif match:
        start = end = match.end()
        replacement = f'="{_literal(value)}"'
    else:
        position = _tag_end(tag)
        return source[:position] + f' {name}="{_literal(value)}"' + source[position:]
    return _apply(source, [(tag.start + start, tag.start + end, replacement)])


def source_tag(source, line, column, expected_tag):
    """Find the literal opening tag at a preview source position."""
    parsed = _HTML(source)
    if not 1 <= line <= len(parsed.lines) or column < 1:
        raise _conflict()
    offset = parsed.lines[line - 1] + column - 1
    if line < len(parsed.lines) and offset >= parsed.lines[line]:
        raise _conflict()
    marker = _MARKER.match(source, offset)
    if marker:
        raise _generated(marker[1])
    tag = next((tag for tag in parsed.tags if tag.start == offset), None)
    if tag is None or tag.name != expected_tag.lower():
        raise _conflict()
    return tag


def is_direct_text_edit(before, after, line, column, expected_tag):
    """Check that these snapshots differ only inside one literal direct text node."""
    try:
        old = source_tag(before, line, column, expected_tag)
        new = source_tag(after, line, column, expected_tag)
    except SourceMapError:
        return False
    if old.name in _RAW or len(old.text) != len(new.text):
        return False
    for (start, end), (next_start, next_end) in zip(old.text, new.text):
        old_text, new_text = before[start:end], after[next_start:next_end]
        if (start == next_start and old_text != new_text and not _MARKER.search(old_text)
                and not _MARKER.search(new_text) and before[:start] == after[:next_start]
                and before[end:] == after[next_end:]):
            return True
    return False



def _is_project_field_edit(source, location, field, before, after):
    if location is None or {key for key in before.keys() | after.keys()
                            if before.get(key) != after.get(key)} != {field}:
        return False
    try:
        tag = source_tag(source, *location)
    except SourceMapError:
        return False
    return any(project_text_field(source, tag, index) == field
               for index in range(len(_direct_text_spans(source, tag))))


def text_edit_proofs(filename, selected, neighbors, edits, read_source, *, binding=None):
    """Map anchors through unchanged source and verified edits to literal or bound text."""
    current = read_source(selected)
    if current is None:
        return []
    if binding is not None:
        field, field_edits, read_fields = binding
        current_value = read_fields(selected).get(field)
        if not isinstance(current_value, str) or not current_value.strip():
            return []
    sources = {selected: current}
    pending = [selected]
    edited_slots = set()
    locations = {}

    def anchors(source):
        if source not in locations:
            parsed = _HTML(source)
            locations[source] = [
                (parsed.location(filename, tag.start), tag.name,
                 (f"{tag.parent[0]}|{parsed.location(filename, tag.parent[1])}" if tag.parent else None),
                 tuple(source[start:end] for start, end in tag.text))
                for tag in parsed.tags
            ]
        return locations[source]

    while pending:
        revision = pending.pop()
        source = sources[revision]
        for other in neighbors.get(revision, ()):
            if other in sources:
                continue
            previous = read_source(other)
            if previous is None:
                continue
            edge = frozenset((revision, other))
            literal_edit = edits.get(edge)
            if previous != source and (literal_edit is None or not is_direct_text_edit(source, previous, *literal_edit)):
                continue
            edit = literal_edit if binding is None and previous != source else None
            if binding is not None:
                before, after = read_fields(revision), read_fields(other)
                value = after.get(field)
                if not isinstance(value, str) or not value.strip():
                    continue
                if before.get(field) != value:
                    edit = field_edits.get(edge)
                    if previous != source or not _is_project_field_edit(source, edit, field, before, after):
                        continue
            if edit:
                line, column, _ = edit
                position = f"{filename}:{line}:{column}"
                edited_slots.add(next(index for index, entry in enumerate(anchors(source)) if entry[0] == position))
            sources[other] = previous
            pending.append(other)

    if not edited_slots:
        return []
    proofs = []
    new = anchors(current)
    for revision, source in sources.items():
        unchanged = (source == current if binding is None else read_fields(revision).get(field) == current_value)
        if unchanged:
            continue
        old = anchors(source)
        for slot in edited_slots:
            position, tag, parent, text = old[slot]
            new_position, _, new_parent, new_text = new[slot]
            if binding is not None or text != new_text:
                proofs.append((revision, position, tag, new_position, parent, new_parent))
    return proofs


def sample_source_edit(source, file):
    """Provide a positional example from a real, editable element in this file."""
    parsed = _HTML(source)
    for tag in parsed.tags:
        if tag.name in _RAW or any(name == "data-vgen" for name, _ in tag.attrs):
            continue
        line = bisect_right(parsed.lines, tag.start)
        column = tag.start - parsed.lines[line - 1] + 1
        name = "data-edit-example"
        new_value = "example" if dict(tag.attrs).get(name) != "example" else "edited"
        change = {"kind": "attribute", "name": name, "value": new_value}
        try:
            if edit_source(source, line, column, tag.name, change) != source:
                return {"vsrc": f"{file}:{line}:{column}", "tag": tag.name, "change": change}
        except SourceMapError:
            continue
    return None


def edit_source(source, line, column, expected_tag, change):
    """Apply a single positional change, preserving bytes outside the target span."""
    tag = source_tag(source, line, column, expected_tag)
    if change["kind"] == "text":
        return _text_edit(source, tag, change)
    return _attribute_edit(source, tag, change)


def _launch_legacy_preview():
    """Keep the retained server's routing and add the template hook to its renderer."""
    import runpy
    import sys
    from functools import partial

    from app_runtime import render_page

    server, *arguments = sys.argv[1:]
    sys.argv = [server, *arguments]
    main = runpy.run_path(server)["main"]
    main.__globals__["render_page"] = partial(render_page, render_template=render_template)
    main()


def leave_with(parent: int) -> None:
    """End this preview when the app that opened it is gone, also when it was cut off and could not close it."""
    import os
    import sys
    import threading
    import time

    first = os.getppid()

    def watch():
        if sys.platform == "win32":
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.restype = ctypes.c_void_p
            kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            handle = kernel.OpenProcess(0x00100000, False, parent)  # SYNCHRONIZE
            if not handle:
                return
            kernel.WaitForSingleObject(handle, 0xFFFFFFFF)
        else:
            while os.getppid() == first:
                time.sleep(2)
        os._exit(0)

    threading.Thread(target=watch, name="leave-with-parent", daemon=True).start()


if __name__ in ("<run_path>", "__main__"):  # inside the server of a preview
    import os as _os
    if _os.environ.get("VITRUVIUS_PREVIEW_PARENT", "").isdigit():
        leave_with(int(_os.environ["VITRUVIUS_PREVIEW_PARENT"]))

if __name__ == "__main__":
    _launch_legacy_preview()
