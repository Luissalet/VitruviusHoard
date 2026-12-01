"""Recover typographic delimiters in HTML attributes without rewriting literal text."""

import re

from .app_source_map import _TEXT_ONLY


_PAIRS = {'«': '»', '»': '»', '“': '”', '”': '”'}
_DOUBLE_QUOTES = str.maketrans(dict.fromkeys(_PAIRS, '"'))
_SPACE = " \t\n\r\f"
_RAW_TEXT = _TEXT_ONLY | {"noscript"}
_MARKUP = re.compile(r"<!--|<!\[CDATA\[|<![a-zA-Z]|<\?|</[a-zA-Z]|<([a-zA-Z][a-zA-Z0-9:._-]*)(?=[ \t\n\r\f/>])")
_NAME = re.compile(r"""[^ \t\n\r\f<>=/"'`«»“”]+""")
_BARE = re.compile(r"[^ \t\n\r\f<>]+")
_PLAIN_VALUE = re.compile(r"""[^"'«»“”<>]*""")
_UNPAIRED_QUOTE = re.compile(r'[«»“”](?=[ \t\n\r\f/>])[^<>]*>')
_MIXED_NEXT_ATTRIBUTE = re.compile(rf"[«»“”][{_SPACE}]+{_NAME.pattern}[{_SPACE}]*=[{_SPACE}]*\Z")


def _spaces(source, index):
    while index < len(source) and source[index] in _SPACE:
        index += 1
    return index


def _ends_value(source, close):
    return close >= 0 and source[close + 1:close + 2] in ("", "/", ">", *_SPACE)


def _mixed_close(source, start, close):
    # A straight quote can belong to the following attribute, as in
    # title="before» data-note="after". Keep genuine quoted value text intact.
    if close >= 0 and (match := _MIXED_NEXT_ATTRIBUTE.search(source, start + 1, close)):
        return match.start()
    if not _ends_value(source, close):
        end = source.find(">", start + 1)
        if end >= 0 and (match := _UNPAIRED_QUOTE.search(source, start + 1, end + 1)):
            if "<" not in source[start + 1:match.start()]:
                return match.start()
    return None


def _tag_quotes(source, index):
    quotes = []
    possible_mixed = []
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
        if opener in _PAIRS:
            close = _PLAIN_VALUE.match(source, index + 1).end()
            if source[close:close + 1] != _PAIRS[opener] or not _ends_value(source, close):
                return index, [(index, None, attribute.group())]
            quotes.append((index, close, attribute.group()))
            index = close + 1
        elif opener in ('"', "'"):
            close = source.find(opener, index + 1)
            if (mixed := _mixed_close(source, index, close)) is not None:
                issue = (mixed, None, attribute.group())
                if not _ends_value(source, close):
                    return index, [issue]
                possible_mixed.append(issue)
            if close < 0:
                break
            index = close + 1
        else:
            value = _BARE.match(source, index)
            if not value:
                break
            index = value.end()
    # An incomplete tag cannot establish that the smart quotes delimit its value.
    return index, possible_mixed or [(start, None, name) for start, _, name in quotes]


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
                    if end is not None for position in (start, end)]
    if not replacements:
        return source, 0
    characters = list(source)
    for position in replacements:
        characters[position] = '"'
    return "".join(characters), len(replacements)


def invalid_attribute_quote(source):
    if any(quote in source for quote in _PAIRS):
        return next(((start, name) for start, _, name in _quote_spans(source)), None)
    return None


def match_html_literal(source, old):
    """Search equal-width quote translations and keep offsets in the original."""
    haystack = source.translate(_DOUBLE_QUOTES)
    needle = old.translate(_DOUBLE_QUOTES)
    first = haystack.find(needle)
    if first < 0:
        return -1, 0, 0
    if haystack.find(needle, first + 1) >= 0:
        # count() is non-overlapping; the extra search also rejects overlaps.
        return first, max(2, haystack.count(needle)), 0
    original = source[first:first + len(old)]
    return first, 1, sum(before != after for before, after in zip(original, old))


def literal_positions(source, old, *, html=False):
    """Yield match offsets in source order, including overlaps."""
    haystack = source.translate(_DOUBLE_QUOTES) if html else source
    needle = old.translate(_DOUBLE_QUOTES) if html else old
    start = haystack.find(needle)
    while start != -1:
        yield start
        following = haystack.find(needle, start + 1)
        if start < following < start + len(needle):
            # Repeated searches over a long overlap revisit the same text.
            yield from _matches_after_overlap(haystack, needle, start)
            return
        start = following


def _matches_after_overlap(source, literal, matched_at):
    """Continue an overlapping search using the literal's prefix lengths."""
    prefix = [0] * len(literal)
    matched = 0
    for index in range(1, len(literal)):
        while matched and literal[matched] != literal[index]:
            matched = prefix[matched - 1]
        if literal[matched] == literal[index]:
            matched += 1
        prefix[index] = matched

    matched = prefix[-1]
    for index in range(matched_at + len(literal), len(source)):
        while matched and literal[matched] != source[index]:
            matched = prefix[matched - 1]
        if literal[matched] == source[index]:
            matched += 1
        if matched == len(literal):
            yield index - len(literal) + 1
            matched = prefix[matched - 1]


def recovered_quotes(source, old, start):
    """How many typographic quotes of the original the literal ``old`` replaces at ``start``."""
    return sum(before != after for before, after in zip(source[start:start + len(old)], old))
