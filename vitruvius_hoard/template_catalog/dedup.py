"""Distinguish repeated components from similarly named starters."""

from collections import defaultdict
from hashlib import sha256
from html.parser import HTMLParser

from PIL import Image

from .catalog import content, read_json, record_path
from .markup import page_shape


SCRIPT_FLAGS = {"async", "defer", "nomodule"}
CLASSIC_SCRIPT_TYPES = {"", "text/javascript", "application/javascript", "text/ecmascript", "application/ecmascript"}


class ScriptContent(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = []
        self.attributes = None
        self.body = ""

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            attributes = {}
            for name, value in attrs:
                if name not in {"data-vid", "data-vsrc"}:
                    attributes.setdefault(name, value or "")
            if "language" not in attributes and attributes.get("type", "").strip().lower() in CLASSIC_SCRIPT_TYPES:
                attributes.pop("type", None)
            self.attributes = tuple(sorted((name, "" if name in SCRIPT_FLAGS else value)
                                           for name, value in attributes.items()))
            self.body = ""

    def handle_data(self, data):
        if self.attributes is not None:
            self.body += data

    def handle_endtag(self, tag):
        if tag == "script" and self.attributes is not None:
            self.scripts.append((self.attributes, self.body.replace("\r\n", "\n").strip()))
            self.attributes = None


def local_scripts(files):
    for path, source in sorted(files.items()):
        if path.endswith(".html") and "<script" in source.lower():
            parsed = ScriptContent()
            parsed.feed(source)
            parsed.close()
            if parsed.scripts:
                yield path, parsed.scripts


def scripts_digest(assets):
    return {path: sha256(source.encode("utf-8")).hexdigest()
            for path, source in assets.items() if path.endswith(".js")}


def bundle_shape(files, assets=None):
    pages = [(path, page_shape(source)) for path, source in sorted(files.items())
             if path.startswith("pages/") and path.endswith(".html")]
    if len(pages) == 1:
        checksum, structure, words = pages[0][1]
    else:
        shapes = [(path, checksum, structure) for path, (checksum, structure, _) in pages]
        checksum = sha256(repr(shapes).encode()).hexdigest()
        structure = sha256(repr([(path, structure) for path, _, structure in shapes]).encode()).hexdigest()
        words = set().union(*(words for _, (_, _, words) in pages))
    scripts = list(local_scripts(files))
    modules = sorted((path, digest) for path, digest in (assets or {}).items() if path.endswith(".js"))
    if scripts or modules:
        behavior = sha256(repr((scripts, modules)).encode()).hexdigest()
        checksum = sha256((checksum + behavior).encode()).hexdigest()
        structure = sha256((structure + behavior).encode()).hexdigest()
    return checksum, structure, words


def picture_hash(thumbnail):
    with Image.open(thumbnail) as image:
        pixels = list(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    return sum(int(pixels[row * 9 + col] > pixels[row * 9 + col + 1]) << (row * 8 + col)
               for row in range(8) for col in range(8))


def picture_pair(large, small):
    return picture_hash(large), picture_hash(small) if small and small.is_file() else None


def visual_group(row, shape):
    kind = row["kind"]
    if kind == "block" or kind == "page" and len(row.get("pages", [])) <= 1:
        return kind, shape[1]
    return None


class Duplicates:
    def __init__(self, root, installed):
        self.exact = defaultdict(set)
        self.near = defaultdict(dict)
        self.originals = set()
        self.entries = {}
        for id, row in installed.items():
            if row["origin"] == "original":
                document = content(root, row, "original", sample="original")
                assets = scripts_digest(document)
            elif row.get("source_key"):
                path = record_path(root, id).parent / (row["source_key"] + ".json")
                if not path.is_file():
                    continue
                document, assets = read_json(path), row.get("assets")
            else:
                continue
            thumbnail = root / "thumbnails" / ((row.get("thumbnail_key") or "") + ".webp")
            mobile = root / "thumbnails" / ((row.get("thumbnail_mobile_key") or "") + ".webp")
            self.add(row, bundle_shape(document, assets), thumbnail, mobile)

    def exact_match(self, row, shape):
        return min(self.exact[shape[0]] - {row["id"]}, key=lambda id: (id not in self.originals, id), default=None)

    def visual_match(self, row, shape, thumbnail, mobile=None):
        words = shape[2]
        group = visual_group(row, shape)
        candidates = self.near.get(group, {})
        if len(words) < 6 or not candidates:
            return None
        image, narrow = picture_pair(thumbnail, mobile)
        whole_page = row["kind"] == "page"
        matches = []
        for id, (other, (other_image, other_narrow)) in candidates.items():
            if id == row["id"] or (whole_page and (narrow is None or other_narrow is None)):
                continue
            overlap = len(words & other) / len(words | other)
            distance = (image ^ other_image).bit_count()
            mobile_distance = (narrow ^ other_narrow).bit_count() if narrow is not None and other_narrow is not None else 0
            if overlap >= (.95 if whole_page else .9) and distance <= 4 and mobile_distance <= 4:
                matches.append((id not in self.originals, -overlap, distance, mobile_distance, id))
        return min(matches)[-1] if matches else None

    def add(self, row, shape, thumbnail, mobile=None):
        id = row["id"]
        previous = self.entries.get(id)
        if previous is not None:
            fingerprint, group = previous
            self.exact[fingerprint].discard(id)
            if group is not None:
                self.near[group].pop(id, None)
        self.exact[shape[0]].add(id)
        if row.get("origin") == "original":
            self.originals.add(id)
        group = visual_group(row, shape)
        self.entries[id] = shape[0], group
        if group is not None and thumbnail.is_file():
            self.near[group][id] = shape[2], picture_pair(thumbnail, mobile)
