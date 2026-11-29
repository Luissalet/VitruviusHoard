"""Recover typographic delimiters in HTML attributes without rewriting literal text."""

import re

from .app_source_map import _TEXT_ONLY


_NESTED_PAIRS = {'«': '»', '“': '”'}
_PAIRS = {**_NESTED_PAIRS, '»': '»', '”': '”'}
_DOUBLE_QUOTES = str.maketrans(dict.fromkeys(_PAIRS, '"'))
_SPACE = " \t\n\r\f"
_RAW_TEXT = _TEXT_ONLY | {"noscript"}
_MARKUP = re.compile(r"<!--|<!\[CDATA\[|<![a-zA-Z]|<\?|</[a-zA-Z]|<([a-zA-Z][a-zA-Z0-9:._-]*)(?=[ \t\n\r\f/>])")
_NAME = re.compile(r"""[^ \t\n\r\f<>=/"'`«»“”]+""")
_BARE = re.compile(r"[^ \t\n\r\f<>]+")
_UNPAIRED_RIGHT = re.compile(r'[»”](?=[ \t\n\r\f/>])[^<>]*>')


def _spaces(source, index):
    while index < len(source) and source[index] in _SPACE:
        index += 1
    return index


def _typographic_close(source, index):
    """Find the outer delimiter while keeping paired quotes in the value."""
    expected = [_PAIRS[source[index]]]
    for offset in range(index + 1, len(source)):
        char = source[offset]
        if char in '<"':
            return -1
        if nested := _NESTED_PAIRS.get(char):
            expected.append(nested)
        elif char == expected[-1]:
            expected.pop()
            if not expected:
                return offset
    return -1


def _tag_quotes(source, index):
    quotes = []
    while index < len(source):
        index = _spaces(source, index)
        if source.startswith(">", index) or source.startswith("/>", index):
            return index + 1 + (source[index] == "/"), quotes
        attribute = _NAME.match(source, index)
        if not attribute:
            break
        index = _spaces(source, attribute.end())
        if not source.startswith("=", index):
            continue
        index = _spaces(source, index + 1)
        opener = source[index:index + 1]
        if opener in _PAIRS or opener in ('"', "'"):
            if opener in _PAIRS:
                close = _typographic_close(source, index)
                if close < 0 or source[close + 1:close + 2] not in ("", "/", ">", *_SPACE):
                    quotes.append((index, None, attribute.group()))
                    break
            else:
                close = source.find(opener, index + 1)
            if close < 0:
                end = source.find(">", index + 1)
                if opener == '"' and end >= 0:
                    wrong = _UNPAIRED_RIGHT.search(source, index + 1, end + 1)
                    if wrong and "<" not in source[index + 1:wrong.start()]:
                        quotes.append((wrong.start(), None, attribute.group()))
                break
            if opener != "'":
                quotes.append((index, close, attribute.group()))
            index = close + 1
        else:
            value = _BARE.match(source, index)
            if not value:
                break
            index = value.end()
    # An incomplete tag cannot establish that the smart quotes delimit its value.
    return index, [(start, None if source[start] in _PAIRS else end, name)
                   for start, end, name in quotes]


def _quote_spans(source):
    index = 0
    while match := _MARKUP.search(source, index):
        index = match.end()
        tag = match[1]
        if tag is None:
            prefix = match[0]
            ending = {"<!--": "-->", "<![CDATA[": "]]>", "<?": "?>"}.get(prefix, ">")
            end = source.find(ending, index)
            index = end + len(ending) if end >= 0 else len(source)
            continue
        index, quotes = _tag_quotes(source, index)
        yield from quotes
        if tag.lower() in _RAW_TEXT:
            closing_tag = re.compile(r"</" + re.escape(tag) + r"(?=[ \t\n\r\f>])", re.I)
            end_tag = closing_tag.search(source, index)
            index = end_tag.start() if end_tag else len(source)
        elif tag.lower() == "plaintext":
            return


def normalize_html_attribute_quotes(source):
    if not any(quote in source for quote in _PAIRS):
        return source, 0
    replacements = [position for start, end, _ in _quote_spans(source)
                    if end is not None and source[start] in _PAIRS for position in (start, end)]
    if not replacements:
        return source, 0
    characters = list(source)
    for position in replacements:
        characters[position] = '"'
    return "".join(characters), len(replacements)


def invalid_attribute_quote(source):
    if any(quote in source for quote in _PAIRS):
        return next(((start, name) for start, _, name in _quote_spans(source) if source[start] in _PAIRS), None)
    return None


def find_quote_equivalent_literal(source, old):
    """Count overlapping matches whose only differences are at source attribute delimiters."""
    if not any(quote in old for quote in ('"', *_PAIRS)):
        return -1, 0, 0
    canonical_source = source.translate(_DOUBLE_QUOTES)
    canonical_old = old.translate(_DOUBLE_QUOTES)
    start = canonical_source.find(canonical_old)
    if start < 0:
        return -1, 0, 0
    delimiters = {position for opening, closing, _ in _quote_spans(source)
                  if closing is not None for position in (opening, closing)}
    first, count, normalized = -1, 0, 0
    while start >= 0:
        differences = [start + offset for offset, (left, right) in
                       enumerate(zip(source[start:start + len(old)], old)) if left != right]
        if differences and all(position in delimiters for position in differences):
            if first < 0:
                first, normalized = start, len(differences)
            count += 1
        start = canonical_source.find(canonical_old, start + 1)
    return first, count, normalized
