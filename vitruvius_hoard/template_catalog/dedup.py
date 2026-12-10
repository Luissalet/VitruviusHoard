"""Distinguish repeated components from similarly named starters."""

from collections import defaultdict
from PIL import Image

from .catalog import read_json, record_path
from .markup import page_shape, slug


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
                self.add(row, page_shape(document["pages/index.html"]), path)

    def bucket(self, row, shape):
        return slug(row["category"]), shape[1]

    def exact_match(self, row, shape):
        return min(self.exact[shape[0]] - {row["id"]}, default=None)

    def visual_match(self, row, shape, thumbnail):
        words = shape[2]
        candidates = self.near.get(self.bucket(row, shape), {})
        if row["kind"] != "block" or len(words) < 6 or not candidates:
            return None
        image = picture_hash(thumbnail)
        for id, (other, other_image) in candidates.items():
            if id != row["id"] and len(words & other) / len(words | other) >= .9:
                if (image ^ other_image).bit_count() <= 4:
                    return id
        return None

    def add(self, row, shape, thumbnail):
        self.exact[shape[0]].add(row["id"])
        if row["kind"] == "block":
            self.near[self.bucket(row, shape)][row["id"]] = shape[2], picture_hash(thumbnail)
