"""Distinguish repeated components from similarly named starters."""

from collections import defaultdict
from hashlib import sha256
from PIL import Image

from .catalog import read_json, record_path
from .markup import page_shape


def bundle_shape(files):
    pages = [(path, page_shape(source)) for path, source in sorted(files.items())
             if path.startswith("pages/") and path.endswith(".html")]
    if len(pages) == 1:
        return pages[0][1]
    shapes = [(path, checksum, structure) for path, (checksum, structure, _) in pages]
    return (sha256(repr(shapes).encode()).hexdigest(),
            sha256(repr([(path, structure) for path, _, structure in shapes]).encode()).hexdigest(),
            set().union(*(words for _, (_, _, words) in pages)))


def picture_hash(thumbnail):
    with Image.open(thumbnail) as image:
        pixels = list(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    return sum(int(pixels[row * 9 + col] > pixels[row * 9 + col + 1]) << (row * 8 + col)
               for row in range(8) for col in range(8))


class Duplicates:
    def __init__(self, root, installed):
        self.exact = defaultdict(set)
        self.near = defaultdict(dict)
        for id, row in installed.items():
            if row["origin"] != "imported" or not row.get("source_key") or not row.get("thumbnail_key"):
                continue
            source = record_path(root, id).parent / (row["source_key"] + ".json")
            path = root / "thumbnails" / (row["thumbnail_key"] + ".webp")
            if source.is_file() and path.is_file():
                document = read_json(source)
                self.add(row, bundle_shape(document), path)

    def exact_match(self, row, shape):
        return min(self.exact[shape[0]] - {row["id"]}, default=None)

    def visual_match(self, row, shape, thumbnail):
        words = shape[2]
        candidates = self.near.get(shape[1], {})
        if row["kind"] != "block" or len(words) < 6 or not candidates:
            return None
        image = picture_hash(thumbnail)
        matches = []
        for id, (other, other_image) in candidates.items():
            overlap = len(words & other) / len(words | other)
            distance = (image ^ other_image).bit_count()
            if id != row["id"] and overlap >= .9 and distance <= 4:
                matches.append((-overlap, distance, id))
        return min(matches)[2] if matches else None

    def add(self, row, shape, thumbnail):
        self.exact[shape[0]].add(row["id"])
        if row["kind"] == "block":
            self.near[shape[1]][row["id"]] = shape[2], picture_hash(thumbnail)
