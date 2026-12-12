"""An original illustrated valley, drawn in a single 860 by 680 coordinate space."""
from random import Random


def _pines(rng, x, y, width, height, count, size):
    trees = []
    for _ in range(count):
        dx, dy = rng.randrange(-100, 101), rng.randrange(-100, 101)
        if dx * dx + dy * dy > 10000:
            continue
        tx, ty = x + dx * width // 100, y + dy * height // 100
        scale = rng.randrange(65, 135) * size / 1000
        shade = rng.choice(("#194738", "#386749", "#527647", "#265c46"))
        trees.append((ty, f'<use href="#fir" transform="translate({tx} {ty}) scale({scale:.2f})" color="{shade}"/>'))
    return "".join(tag for _, tag in sorted(trees))


def _village():
    cottages = [(383, 346, 8), (409, 340, -8), (454, 337, 15), (478, 352, 19), (399, 361, -11),
                (439, 366, 9), (465, 379, 17), (410, 390, -7), (428, 399, 0), (450, 395, 12),
                (557, 455, 8), (578, 466, 14), (698, 283, -7), (155, 411, -10)]
    return "".join(f'<use href="#home" transform="translate({x} {y}) rotate({turn})"/>' for x, y, turn in cottages)


def landscape():
    rng = Random(621)
    woods = "".join(_pines(rng, *cluster) for cluster in [
        (94, 195, 115, 40, 35, 7), (300, 198, 41, 32, 16, 5), (612, 189, 84, 31, 28, 6),
        (819, 247, 91, 126, 54, 10), (34, 313, 96, 65, 34, 11),
        (188, 320, 49, 37, 16, 9), (332, 362, 35, 25, 8, 8), (434, 305, 37, 12, 9, 6),
        (588, 276, 53, 26, 19, 7), (709, 393, 60, 32, 20, 9),
        (275, 458, 73, 58, 25, 11), (158, 542, 110, 67, 38, 13),
        (725, 534, 77, 61, 29, 13), (817, 507, 100, 152, 49, 14),
        (387, 580, 40, 42, 17, 12), (265, 657, 162, 85, 49, 17),
        (652, 648, 126, 72, 41, 17), (837, 681, 115, 110, 36, 22), (54, 667, 121, 104, 51, 22),
    ])
    contours = "".join(
        f'<path d="M-40 {194+i*11}C142 {69+i*15} 234 {320+i*8} 376 {208+i*9}'
        f'S630 {238+i*11} 910 {148+i*10}"/>' for i in range(56)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="680" viewBox="0 0 860 680">
<defs>
 <pattern id="rows" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(32)">
  <path d="M0 0V8" stroke="#a5803e" stroke-width="2" opacity=".54"/>
 </pattern>
 <pattern id="rock" width="5" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(26)">
  <path d="M0 0V8" stroke="#173d37" stroke-width="2" opacity=".57"/>
 </pattern>
 <pattern id="grain" width="83" height="69" patternUnits="userSpaceOnUse">
  <path d="{"".join(f'M{rng.randrange(83)} {rng.randrange(69)}h.2' for _ in range(105))}"
    stroke="#513d16" stroke-linecap="round" stroke-width=".92"/>
 </pattern>
 <g id="fir">
  <path d="M-9 0L4 -3L13 -1L0 2Z" fill="#243f28" opacity=".38"/>
  <path d="M0 0V-10" stroke="#604729" stroke-width="2.3"/>
  <path d="M0 -30L-6 -15L-3 -16L-9 -5L-5 -6L-8 -3L0 -5L8 -3L5 -7L9 -6L3 -17L6 -16Z"
    fill="currentColor" stroke="#1b4335" stroke-width=".9"/>
  <path d="M0 -29L6 -16L3 -17L9 -6L5 -7L8 -3L1 -5Z" fill="#0d312b" opacity=".55"/>
  <path d="M-6 -8L-1 -16M-4 -16L0 -28" stroke="#d2cd77" fill="none" stroke-width="1.25" opacity=".8"/>
 </g>
 <g id="home" stroke="#573d26" stroke-width="1.4" stroke-linejoin="round">
  <path d="M-13 2l27 -4 5 5 -19 5z" fill="#58512d" stroke="none" opacity=".38"/>
  <path d="M-11 0v-10l11 -2L11 -6v8L0 5z" fill="#fff1cd"/>
  <path d="M0 -4L11 -6v8L0 5z" fill="#977142"/>
  <path d="M-13 -8l6 -9 14 -1 6 11 -14 3 -6 -10z" fill="#bb502e"/>
  <path d="M-6 2v-5m10 3v-3"/>
 </g>
 <path id="ridge" d="M-15 158L55 96L104 124L198 30L226 66L238 62L326 145L363 124L421 166L519 94L546 106L634 27L672 70L690 60L801 151L877 111V245H-15Z"/>
 <path id="water" d="M418 161C411 197 490 196 463 237S488 273 503 296C538 349 459 393 513 428S630 473 553 517S454 542 465 601S571 678 540 728"/>
</defs>
<path fill="#f3e5b9" d="M0 0H860V680H0Z"/>
<circle cx="380" cy="88" r="52" fill="#df7546"/>
<g fill="#fff4d6">
 <path d="M8 62h113Q98 46 77 54Q48 21 29 55Z M292 78h106q-22 -13 -37 -9q-21 -23 -40 2Z"/>
 <path d="M465 51h92q-15 -13 -28 -8q-21 -18 -33 0Z M699 39h100q-15 -6 -27 -6q-18 -26 -45 -3Z"/>
</g>
<path fill="#b3bf9c" d="M0 116L70 69L141 107L178 96L223 97L270 75L342 121L363 105L403 135L482 70L528 112L635 96L715 57L782 112L860 61V230H0Z"/>
<use href="#ridge" fill="#809783" stroke="#385748" stroke-width="2"/>
<use href="#ridge" fill="url(#rock)"/>
<path fill="#436557" d="M198 31l-13 59 -21 19 -13 45 -68 9z M634 28l-18 65 -41 34 -35 58 -56 -28z M691 61l-23 74 -14 -40z"/>
<g fill="#fff0cf">
 <path d="M124 106L198 31L225 67L238 63L280 104L224 83L234 108L200 75L190 101L178 82Z"/>
 <path d="M572 84L634 28L672 71L690 61L733 97L689 81L673 100L648 77L661 120L631 72L616 98L613 74Z"/>
</g>
<path fill="#688759" d="M0 143Q96 108 157 139T300 164T421 168Q510 156 534 161T673 125T860 141V362H0Z"/>
<path fill="#a2af66" d="M0 158C118 87 287 245 417 164C551 211 596 154 724 164Q832 165 860 131V680H0Z"/>
<path fill="#d3cf89" d="M0 238C129 170 288 168 421 164C375 202 608 222 682 202S835 198 860 261L860 493L604 680H0Z"/>
<path fill="#e1c776" d="M0 360Q162 289 268 351L201 460L0 511Z M545 221L660 240L620 368L524 337Z M550 406L706 385L754 488L619 543Z M335 252L428 232L468 286L312 317Z"/>
<path fill="url(#rows)" d="M0 360Q162 289 268 351L201 460L0 511Z M545 221L660 240L620 368L524 337Z M550 406L706 385L754 488L619 543Z M335 252L428 232L468 286L312 317Z"/>
<path fill="#9daa5c" d="M0 244Q61 181 146 248T233 349Q104 298 0 356Z M860 138Q746 189 769 317T687 432L860 568Z M0 492Q147 468 207 444T339 464Q411 485 438 581L480 680H0Z"/>
<path fill="#728d4e" d="M0 288L65 253L103 290L0 348Z M0 528Q187 464 308 516T437 680H0Z M860 377Q672 458 656 571L535 680H860Z"/>
<g fill="none" stroke="#816833" stroke-width="1.15" opacity=".37">{contours}</g>
<g fill="none" stroke-linecap="round" stroke-linejoin="round">
 <use href="#water" stroke="#465b45" stroke-width="24"/>
 <use href="#water" stroke="#feeab7" stroke-width="21"/>
 <use href="#water" stroke="#448e93" stroke-width="15"/>
 <path d="M499 533C430 561 401 586 437 633S475 659 480 693H564Q553 660 512 646T481 571L500 543Z" fill="#448e93"/>
 <use href="#water" stroke="#c3e6cb" stroke-dasharray="38 51 9 23 7 28" stroke-width="2.5"/>
 <path d="M437 594q5 -17 23 -26M456 612l14 19M496 651l21 8M481 659l24 14M470 641l11 8"
  stroke="#d7ebd5" stroke-width="2.7"/>
 <path d="M0 444C118 373 182 402 293 394S396 339 469 370S663 478 863 352" stroke="#997a46" stroke-width="11"/>
 <path d="M0 444C118 373 182 402 293 394S396 339 469 370S663 478 863 352" stroke="#f8eabd" stroke-width="7"/>
</g>
<path d="M389 331Q431 309 472 336T481 396L397 408L372 381Z" fill="#edd698"/>
{woods}
<g stroke="#613820" stroke-width="2" fill="#db9751">
 <path d="M483 360l37 -5v13l-37 5Z M474 382h41v14h-41Z"/>
 <path d="M490 359l2 13m6 -14l2 13m6 -14l2 13M483 382v14m9 -14v14m10 -14v14"/>
</g>
{_village()}
<g stroke="#523922" stroke-linejoin="round" stroke-width="2">
 <path d="M418 367v-33l8 -11 9 11v35l-10 3z" fill="#fff2ce"/>
 <path d="M425 338l10 -4v35l-10 3z" fill="#be9b63"/>
 <path d="M414 334l12 -35 12 35 -13 5z" fill="#8f3828"/>
 <path d="M429 341v8m-8 -8v7"/>
</g>
<g fill="#17382e" font-family="Georgia,serif" text-anchor="middle" stroke="#f4eac3" stroke-width="5" paint-order="stroke">
 <text x="154" y="146" font-size="21" font-style="italic">Peña Alba</text>
 <text x="408" y="446" font-size="17" letter-spacing="2">OLMEDA</text>
 <text x="645" y="505" font-size="22" font-style="italic" transform="rotate(-25 645 505)">Río Claro</text>
</g>
<path d="M0 0H860V680H0Z" fill="url(#grain)" opacity=".42"/>
</svg>"""
