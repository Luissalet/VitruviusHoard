# Third-party notices

## Isometric figure kit (MIT)

`vitruvius_hoard/diagrams/iso.py` is a Python port of the maths and drawing primitives of an MIT-licensed isometric figure
kit written in JavaScript: the camera and projection, the fit to the canvas, extruded solids with their visible faces and
four tones, cylinders, ticks, coils, knurls, seams and text on faces. The painter's order, the brand tones, the frame, the
parametric pieces and the gates in `vitruvius_hoard/diagrams/isometric.py` are new code written for this project, guided by the
same craft rules (tone hierarchy with one lit piece, lines that end on something).

```
MIT License

Copyright (c) 2026 Ryan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Design rules and themes (see NOTICE)

The registry in `vitruvius_hoard/rules/` is original Python guided by the descriptions of an Apache-2.0 detector set (impeccable,
Copyright 2025 Paul Bakaus, https://github.com/pbakaus/impeccable) and by the gate list of an MIT design skill (hallmark,
Copyright (c) 2026 Hallmark contributors, https://github.com/Nutlope/hallmark). `vitruvius_hoard/themes.json` holds theme headers
from the second one as data. The MIT licence text is the same as above with that copyright line; the Apache-2.0 text is at
https://www.apache.org/licenses/LICENSE-2.0 and covers the studied material. No source file was copied; the root `NOTICE` lists
what was used and how.

```
MIT License

Copyright (c) 2026 Hallmark contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files
(the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE
FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Sound effects library (earshot, MIT)

Optional dependency used for the sound track of motion compositions (its effect bank and kit only). Not copied into this repository;
installed with `pip install --no-deps` from https://github.com/Leonxlnx/earshot at commit 591fa3e028032e6dce56620a20e932e35667e8d8.

```
MIT License

Copyright (c) 2026 Leon Lin

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files
(the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE
FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Site audit checklist (claude-seo, MIT)

The structure of `site_audit` (categories, weights, severities, phased plan, report shape) follows the open audit skill claude-seo,
Copyright (c) 2026 agricidaniel, https://github.com/AgriciDaniel/claude-seo. No source file was copied; the checks are original code.
The MIT licence text is the same as above with that copyright line.

## Slop audit, presets and Figma import (see NOTICE 5-8)

- **unslop** by Damir Sokolovsky (@heydamir), https://github.com/heydamir/unslop, licensed under Creative Commons Attribution 4.0
  (https://creativecommons.org/licenses/by/4.0/). The sign list, the heavy / light / none decision, the order of the fix passes and
  the direction brief guided the `unslop/` rules and `vitruvius_hoard/slop_audit.py`. The wording and the code here are original;
  the signs were reworded and turned into measurements of the rendered page.
- **hallmark** (MIT): the many-widths lint idea (sloplint) and the theme headers from which 50 presets are computed.
- **shadcn/ui** (MIT): the `registry-item.json` shape and the theme variable names served by `/api/design/registry/*`.
- **Figma-Context-MCP** by GLips (MIT): the idea of a compact layout/style reduction of a Figma frame; `vitruvius_hoard/figma.py`
  is original code.

## Web guides (Apache License 2.0)

`vitruvius_hoard/webguide/guides/` contains the guide collection of the Modern Web Guidance project of the Chrome team
(https://github.com/GoogleChrome/modern-web-guidance, revision 64a6d708f5a43f2cd3fde5d4d7db3905ba1bdf65), unmodified. The licence is in
`vitruvius_hoard/webguide/LICENSE-Apache-2.0.txt`; provenance in `vitruvius_hoard/webguide/UPSTREAM.md`.

## Component catalogue index (MIT)

`vitruvius_hoard/craft/threeui_catalog.json` indexes the component catalogue of ThreeUI Community, Copyright (c) 2026 Meng To
(https://github.com/MengTo/threeui), MIT License; see `vitruvius_hoard/craft/THIRD_PARTY.md`.

## Swift demangling test vectors

`theseus_tests/fixtures/swift_manglings.txt` is an unmodified copy of `test/Demangle/Inputs/manglings.txt`
from https://github.com/swiftlang/swift at tag `swift-6.4.1-RELEASE`. It is used only as test data to check
the demangler output against the expectations of the Swift project's own test suite.

Copyright Apple Inc. and the Swift project authors.
Licensed under the Apache License, Version 2.0 with Runtime Library Exception
(https://swift.org/LICENSE.txt). See https://swift.org/CONTRIBUTORS.txt for the list of Swift project authors.

## Control style sets (MIT)

`vitruvius_hoard/craft/ui_sets/` carries the control scripts of three MIT-licensed sets, unchanged, each with its own `LICENSE` file beside them:

- Sakuga VFX: https://github.com/finktheartist/sakuga-vfx @ `c3dabb173928a3ad2372183103caf2e6f50953d0`, © 2026 Justin Finkelman.
- Rubber Hose UI: https://github.com/finktheartist/rubber-hose-ui @ `9608c12ca34057ad5ebfd64d88f9bc0194df6c2c`, © 2026 Justin Finkelman.
- Pixel Worlds: https://github.com/finktheartist/pixel-worlds @ `efe6b5ae51de9b493030cffe96c1833caa49b14b`, © 2026 Justin Finkelman.

The anime effects pack at https://github.com/kanaworksai-hue/kanaworks-sakuga-vfx is not included. Its assets are under the KanaWorks_AI VFX Asset License 1.0 (free below one million dollars of annual revenue; the credit `VFX: KanaWorks_AI (@KanaWorks_AI)` is required wherever they are used; redistribution as an asset pack is not allowed), so they are downloaded on demand with `ui_set_fetch` together with a `CREDIT.txt`.

## tinycss2

BSD 3-Clause License

Copyright (c) 2013-2020, Simon Sapin and contributors.
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

* Neither the name of the copyright holder nor the names of its
  contributors may be used to endorse or promote products derived from
  this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

## Canvas snapping guidelines

Adapted from Moveable. The following notice applies to the nearest-guideline calculation.

MIT License

Copyright (c) 2019 Daybrush

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
