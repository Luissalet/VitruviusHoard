"""A small block is framed around its content in the gallery (template_catalog/render.py)."""

from PIL import Image

from vitruvius_hoard.template_catalog.render import fit_block


def test_a_small_block_fills_its_frame_and_sits_in_the_middle():
    page = Image.new("RGB", (1180, 800), "white")
    page.paste(Image.new("RGB", (200, 40), "#4f46e5"), (40, 30))
    framed = fit_block(page)
    assert framed.width < 500 and abs(framed.width / framed.height - 1.6) < .02
    box = Image.eval(framed.convert("L"), lambda v: 255 if v < 200 else 0).getbbox()
    middle = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    assert abs(middle[0] - framed.width / 2) <= 2 and abs(middle[1] - framed.height / 2) <= 2


def test_an_empty_capture_is_left_as_it_is():
    page = Image.new("RGB", (390, 300), "white")
    assert fit_block(page).size == (390, 300)
