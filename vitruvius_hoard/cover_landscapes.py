"""Original print-style landscapes. Integer geometry and local state keep the SVG reproducible."""
from random import Random


def _path(d, color, extra=""):
    return f'<path fill="{color}" d="{d}"{extra}/>'


def _coast(r, x, palette):
    sea, ridge, ink = palette
    yield f'<rect y="445" width="900" height="635" fill="{sea}"/>'
    # Broken horizontal marks follow the sun down to the near shore.
    for i in range(85):
        y = 450 + i * 6
        dx = r.randint(-55 - i, 55 + i)
        width = r.randint(6, 74)
        yield _path(f"M{x+dx-width//2} {y}h{width}l-9 {r.randint(1,5)}h-{width}Z", "#fff2bc", ' opacity=".63"')
    for i in range(88):
        y = r.randrange(452, 935)
        yield _path(f"M{r.randrange(-100,850)} {y}l{r.randint(20,180)} -2l-15 3Z", "#ebf2da", ' opacity=".48"')
    # Two headlands, their lit edges, bands of surf and a line of houses.
    tip = r.randrange(220, 320)
    yield _path(f"M0 340Q88 316 200 400L{tip} 429l60 36H0Z", ridge, ' opacity=".8"')
    yield _path(f"M900 318Q790 327 715 394L610 428L545 477H900Z", ridge)
    yield _path("M900 350L753 416L704 483L640 510L900 534Z", ink)
    yield _path("M900 364L788 438L770 471L716 499L789 430Z", sea)
    yield _path("M660 510L900 531V543L634 519L777 520Z", "#f3ecd2")
    yield _path("M0 369L208 414L300 465L324 533L423 585L0 648Z", ink)
    yield _path("M0 378L201 420L278 467L306 538L260 518L241 461L196 471Z", ridge)
    for i in range(9):
        a = 38 + i * 24
        b = 384 + i * 6
        h = r.randint(9, 29)
        yield _path(f"M{a} {b}v-{h}h19v{h+4}Z", "#fff1ce")
        yield _path(f"M{a-2} {b-h}l12 -8l11 8Z", "#cf5938")
    yield _path("M0 653L428 583L379 602L0 669ZM0 680L233 642L165 663Z", "#f7edd1")
    for a, b, scale in [(r.randint(420, 540), 712, 1), (r.randint(560, 660), 587, .45)]:
        yield f'<g transform="translate({a} {b}) scale({scale})">'
        yield _path("M-60 0H63L42 15H-40ZM-1 -147H2V3H-1Z", ink)
        yield _path("M-6 -143V-9H-70Q-31 -66 -6 -143Z", "#fff1cd")
        yield _path("M8 -115L61 -16L8 -8Z", "#ffae58")
        yield _path("M-1 -144L-30 -136L-1 -130Z", "#ed5e37")
        yield _path("M-94 15L99 19L-53 22ZM-47 29L15 25L50 31Z", "#f7edd1")
        yield "</g>"
    yield _path("M900 733Q779 724 615 870L326 1080H900Z", ridge)
    yield _path("M0 733Q126 829 243 840L650 1080H0Z", ink)
    yield _path("M900 811L611 927L485 1080H900Z", ink)
    # Large lanceolate leaves frame the foreground.
    for origin, sign in ((20, 1), (881, -1)):
        for i in range(3):
            height = r.randint(220, 395)
            w = r.randint(58, 252)
            yield f'<g transform="translate({origin} 1070) scale({sign} 1)">'
            color = [ink, ridge, sea][i]
            yield _path(f"M0 0L{w} -{height}L8 0Z", color)
            for k in range(2, 10):
                a, b = w * k // 10, -(height * k // 10)
                yield _path(f"M{a} {b}q17 -74 -26 -104q-3 63 26 104q70 -12 97 -48q-64 4 -97 48", color)
            yield "</g>"


def _peaks(r, palette):
    light, ridge, ink = palette
    for i in range(12):
        x = i * 85 - 48
        y = r.randint(335, 480)
        yield _path(f"M{x-224} 673L{x} {y}l26 38l53 24L{x+202} 669Z", light)
        yield _path(f"M{x} {y}l26 38l53 24l103 146L{x} {y+55}Z", ridge, ' opacity=".45"')
    x, y = r.randint(460, 564), r.randint(234, 310)
    yield f'<g transform="translate({x} {y})">'
    yield _path("M-640 527L-204 175L-171 167L-125 91L-92 83L0 0L74 109L130 157L165 240L271 140L500 359V611H-640Z", ridge)
    yield _path("M0 0L-92 83L-125 91L-171 167L-204 175L-411 345L-167 241L-71 162L-98 222L-43 169L-108 357L-15 211L19 197Z", light)
    yield _path("M0 0L-92 83L-125 91L-171 167L-106 112L-87 119L-41 64L-49 113L-15 77L20 127L19 71L74 109Z", "#fff1d2")
    yield _path("M0 0L39 132L31 164L95 279L54 156L101 187L90 152L165 240L130 157L74 109Z", ink)
    yield _path("M271 140L165 240L56 389L155 326L216 251L193 329L285 188Z", light)
    yield _path("M271 140L185 221L253 185L241 208L272 195L318 185Z", "#fff1d2")
    yield "</g>"
    yield _path("M0 437L130 528L213 550L434 713L561 721L900 561V1080H0Z", ridge)
    yield _path("M0 647Q263 796 562 747L760 705L900 1080H0Z", light)
    yield _path("M475 745C-117 788 916 817 370 889Q105 940 360 1080H719C132 903 797 935 642 837Q612 816 388 793Q302 780 475 745Z", "#ffdb9a")
    for side in (0, 900):
        sign = 1 if not side else -1
        yield f'<g transform="translate({side} 0) scale({sign} 1)">'
        yield _path("M0 610L361 869L0 985Z", ink)
        for i in range(38):
            a = i * 9
            h = r.randint(50, 180) * (410-a) // 410
            yield _path(f"M{a} {620+a*70//100}l-14 3l14 -{h}l22 {h+21}Z", ink)
        yield _path("M0 837Q121 915 288 939L387 1080H0Z", ink)
        for i in range(6):
            a = 5 + i * 56
            h = r.randint(290, 420) * (370-a) // 370
            y = 936 + i * 22 - h
            yield f'<g transform="translate({a} {y}) scale({h/400:.3f})">'
            yield _path("M0 0L-38 123L-17 114L-61 212L-28 201L-80 311L-50 302L-91 389H90L46 302L72 314L29 189L59 209L19 108L30 124Z", ink)
            yield _path("M0 0L30 124L19 108L59 209L29 189L72 314L46 302L9 240L33 258L0 137L25 161Z", ridge)
            yield "</g>"
        yield "</g>"


def landscape(scene, seed):
    r = Random(seed)
    coast = scene == "coast"
    colors = ([
        ("#f6dfaa", "#f78144", "#369c9e", "#206871", "#103e48"),
        ("#ffd4a2", "#e6593d", "#54ab9d", "#267470", "#103f49"),
        ("#ffce99", "#f35e41", "#5697ac", "#315b76", "#142f48"),
    ] if coast else [
        ("#ffca99", "#f56441", "#d57876", "#704969", "#292a4e"),
        ("#f5cb92", "#de533b", "#d08753", "#82434c", "#31283e"),
        ("#fdbea0", "#fdfaaf", "#c26469", "#644868", "#232540"),
    ])[seed % 3]
    sky, sun, *palette = colors
    x = r.randint(326, 530) if coast else r.randint(257, 406)
    y = r.randint(215, 326)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1080" viewBox="0 0 900 1080">',
             '<defs><pattern id="grain" width="31" height="23" patternUnits="userSpaceOnUse">'
             '<path fill="#fff" d="M1 3h2v1H1zM23 17h2v2h-2zM9 10h3v1H9zM17 6h1v2h-1zM4 20h1v2H4z"/>'
             '<path d="M5 8h2v1H5zM29 7h1v3h-1zM15 15h2v2h-2zM19 22h3v1h-3z"/></pattern></defs>',
             f'<rect width="900" height="1080" fill="{sky}"/>',
             f'<circle cx="{x}" cy="{y}" r="{r.randint(119,163)}" fill="{sun}"/>']
    for i in range(15):
        a = r.choice([r.randint(-180, 90), r.randint(550, 916)])
        b = r.randrange(55, 390)
        parts.append(_path(f"M{a} {b}q67 -3 110 -16q33 -14 77 3l156 10Z", "#fff3d4", ' opacity=".72"'))
    for i in range(6):
        a = x + 70 + (i % 3) * 65 + r.randint(-7, 7)
        b = y - 81 + (i // 3) * 48 - (i % 3) * 19 + r.randint(-10, 10)
        parts.append(_path(f"M{a} {b}q12 -1 21 5q9 -12 28 -12q-19 6 -28 18q-8 -8 -21 -11", palette[2]))
    parts.extend(_coast(r, x, palette) if coast else _peaks(r, palette))
    parts.extend(['<rect width="900" height="1080" fill="url(#grain)" opacity=".135"/>', '</svg>'])
    return "\n".join(parts) + "\n"
