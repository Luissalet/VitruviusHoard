"""Local still lifes for the ceramic shop. All coordinates are in the SVG view box."""
from random import Random


def _texture():
    # A repeatable fleck pattern, with a second layer of fine clay grains.
    r = Random(53)
    specks = []
    for radius, count in (("1.45", 13), (".86", 50), (".45", 180)):
        dots = "".join(f"M{r.randrange(161)} {r.randrange(139)}h.2" for _ in range(count))
        specks.append(f'<path d="{dots}" stroke="#3a1c0c" stroke-width="{radius}" stroke-linecap="round"/>')
    return '<pattern id="fleck" patternUnits="userSpaceOnUse" width="161" height="139">' + "".join(specks) + "</pattern>"


def _ramp(name, colors, direction=""):
    stops = "".join(f'<stop offset="{position}%" stop-color="#{color}"/>' for position, color in colors)
    return f'<linearGradient id="{name}" {direction}>{stops}</linearGradient>'


def _oval(x, y, rx, ry, fill, extra=""):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" {extra}/>'


def _shade(x, y, rx, ry):
    return _oval(x, y, rx, ry, "url(#shade)")


# Each piece is centred on x=0. The baseline is y=0.
def _cup():
    body = "M-135 -208Q-134 -108 -120 -47C-111 16 103 16 118 -44Q133 -113 135 -208Z"
    loop = "M118 -164C240 -240 247 -60 119 -62"
    glaze = _ramp("ivory", [(0, "d2bca0"), (12, "feefcd"), (30, "fff6e2"), (57, "ebdaba"),
                             (79, "ae977c"), (95, "90765f"), (100, "b69b79")])
    inside = _ramp("tea", [(0, "7a6148"), (39, "ac9071"), (92, "fceccc"), (100, "d4b28f")])
    return f"""<defs>{glaze}{inside}
<linearGradient id="ear" x2=".95" y2=".6">
<stop stop-color="#635141"/><stop offset=".36" stop-color="#e4d1aa"/>
<stop offset=".58" stop-color="#fff5da"/><stop offset="1" stop-color="#906e50"/></linearGradient>
<clipPath id="cup"><path d="{body}"/></clipPath></defs>
{_shade(82, -4, 272, 42)}{_shade(12, -1, 150, 25)}
<path d="{loop}" fill="none" stroke="#75553c" stroke-width="31"/>
<path d="{loop}" transform="translate(-2 -4)" fill="none" stroke="url(#ear)" stroke-width="29"/>
<path d="M142 -181Q208 -211 219 -155" fill="none" stroke="#fff9eb" stroke-width="2.5" opacity=".8"/>
<path fill="#8f5e3a" d="M-94 -24h188v14C80 10 -77 12 -94 -10Z"/>
<path d="{body}" fill="url(#ivory)"/>
<path d="{body}" fill="url(#fleck)" opacity=".74"/>
<g clip-path="url(#cup)" fill="none">
<path d="M-132 -60 Q0 5 132 -60" stroke="#8e572a" stroke-width="25" opacity=".3"/>
<path d="M-133 -50 Q0 14 133 -50" stroke="#c99059" stroke-width="7" opacity=".65"/>
<path d="M-94 -184Q-98 -143 -86 -84" stroke="white" opacity=".37" stroke-width="7"/>
</g>
{_oval(0, -208, 135, 32, "#f7e5c4")}
{_oval(0, -209, 127, 26, "url(#tea)")}
{_oval(0, -209, 127, 26, "url(#fleck)", 'opacity=".36"')}
<path d="M-132 -209 C-127 -245 80 -251 127 -218" fill="none" stroke="#fffae7" stroke-width="4"/>"""


def _bowl():
    body = "M-217 -167C-208 -75 -125 -4 -62 -4H62C126 -4 208 -75 217 -167Z"
    outer = _ramp("slate", [(0, "2f5558"), (8, "477777"), (28, "5b8b8b"), (48, "315859"),
                            (72, "193033"), (90, "112426"), (100, "304143")])
    inner = _ramp("lagoon", [(0, "102729"), (56, "23484a"), (89, "568889"), (100, "32504f")])
    flutes = "".join(f"M{x} -162Q{x * .94:.1f} -55 {x * .27:.1f} 0" for x in range(-216, 217, 8))
    return f"""<defs>{outer}{inner}
<clipPath id="bowl"><path d="{body}"/></clipPath>
<linearGradient id="foot" x2="0" y2="1"><stop stop-color="#102426" stop-opacity="0"/>
<stop offset="1" stop-color="#0d1315" stop-opacity=".85"/></linearGradient></defs>
{_shade(92, -4, 305, 46)}{_shade(3, -1, 151, 28)}
<path fill="#7e4c2b" d="M-81 -20H81V-6C51 6 -51 6 -81 -6Z"/>
<path d="{body}" fill="url(#slate)"/>
<g clip-path="url(#bowl)" fill="none">
<path d="{flutes}" stroke="#abc1aa" stroke-width="2" opacity=".22"/>
<path d="{flutes}" transform="translate(2)" stroke="#071b18" stroke-width="3" opacity=".28"/>
</g>
<path d="{body}" fill="url(#foot)"/>
<path d="{body}" fill="url(#fleck)" opacity=".65"/>
{_oval(0, -167, 217, 53, "#bb8650")}
{_oval(0, -168, 212, 49, "url(#lagoon)")}
{_oval(0, -168, 212, 49, "url(#fleck)", 'opacity=".48"')}
<path d="M-212 -164C-238 -217 106 -240 198 -185" fill="none" stroke="#f8d5a5" stroke-width="3"/>
<path d="M-215 -163C-190 -106 151 -92 213 -158" fill="none" stroke="#213e40" stroke-width="5"/>"""


def _plate():
    lip = _ramp("ochre", [(0, "e6915d"), (32, "d17540"), (68, "a64b29"), (94, "6c2f1e"),
                          (100, "b76436")], 'x2=".68" y2="1"')
    well = _ramp("glaze", [(0, "79321e"), (38, "a54b2b"), (79, "d97c46"), (100, "f09b63")],
                 'x2=".8" y2=".8"')
    rings = "".join(f'<circle r="{r}" fill="none" stroke="#ffbea0" opacity=".31"/>' for r in range(165, 208, 5))
    return f"""<defs>{lip}{well}</defs>
{_shade(10, -5, 194, 34)}
<g transform="translate(0 -216)">
<circle cx="7" r="217" fill="#76381d"/>
<circle r="216" fill="url(#ochre)" stroke="#f5bf83" stroke-width="3"/>
{rings}
<circle r="153" fill="url(#glaze)" stroke="#963f20" stroke-width="4"/>
<circle r="146" stroke="#f0a575" stroke-width="2" opacity=".52" fill="none"/>
<circle r="216" fill="url(#fleck)" opacity=".6"/>
<path d="M-212 -16A213 213 0 0 1 36 -210" stroke="#ffe0a6" stroke-width="3" fill="none"/>
</g>"""


def _scene(width, height, horizon, pieces):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs>{_texture()}
<radialGradient id="shade"><stop stop-color="#2b170d" stop-opacity=".83"/>
<stop offset=".55" stop-color="#472516" stop-opacity=".46"/><stop offset="1" stop-color="#472516" stop-opacity="0"/></radialGradient>
<linearGradient id="wall" x2=".65" y2="1"><stop stop-color="#f8e9d1"/><stop offset="1" stop-color="#ba9876"/></linearGradient>
<linearGradient id="stone" x2="1" y2=".1"><stop stop-color="#f3e5ce"/><stop offset="1" stop-color="#c1a68d"/></linearGradient></defs>
<rect width="100%" height="100%" fill="url(#wall)"/>
<rect y="{horizon}" width="100%" height="100%" fill="url(#stone)"/>
<path fill="#563722" opacity=".115" d="M0 0H{width * .53:.0f}L0 {horizon - 18}Z"/>
<path fill="#fff5dd" opacity=".33" d="M{width} 0V{horizon}L{width * .35:.0f} {horizon}L{width * .58:.0f} {height}H0V{horizon}Z"/>
<rect width="100%" height="100%" fill="url(#fleck)" opacity=".13"/>
{pieces}
</svg>
"""


def artwork():
    cup, bowl, plate = _cup(), _bowl(), _plate()
    return {
        "assets/mesa.svg": _scene(900, 555, 320, f"""
<g transform="translate(492 464) rotate(-8) scale(.96 .95)">{plate}</g>
<g transform="translate(259 476) scale(.96)">{bowl}</g>
<g transform="translate(590 508) scale(.97)">{cup}</g>"""),
        "assets/cal.svg": _scene(600, 480, 258, f'<g transform="translate(249 382) scale(1.13)">{cup}</g>'),
        "assets/pizarra.svg": _scene(600, 480, 244, f'<g transform="translate(300 372) scale(1.11)">{bowl}</g>'),
        "assets/arcilla.svg": _scene(600, 480, 286, f'<g transform="translate(308 436) rotate(-3) scale(.9)">{plate}</g>'),
    }
