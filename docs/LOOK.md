# Look

[Castellano](LOOK.es.md)

Two things that go together: a check that says, with measures, why a screen looks generated or is badly finished, and the design system of the family to build it well.

## Checking a screen

**Critique → Look**, or `design_look_check`. It opens the page in a browser at 1440 and 390 px (or the widths and schemes you ask for), measures the elements in the DOM and the colours in the picture, and needs no model.

It looks at gradients, glows, pills, rows of equal cards, figures in boxes, boxes inside boxes, oversized type, decorative capitals, subtitles that explain the screen, brochure phrases, emoji, extra accents, endless motion, hover lifts, contrast over what is really painted, cut or overlapping text, sideways scroll, small touch targets and untranslated or leaked text. Every fault carries the rule, the selector, the text, the box, the measured value and the fix, and is framed on the capture.

| Input | Use |
|---|---|
| `url`, `path`, `html` | A page, a local file or a piece of HTML |
| `project_id`, `page` | An application made here |
| `render_id` | A capture already made, when there is no page to open |
| `click`, `root`, `ignore` | Reach a screen, measure only a part, leave parts out |
| `press` | Press every button and report the ones that do nothing; requests that write are cut |
| `profile` | `hoard` for an app of the family, `app` for any application, `page` for a web page |

Mark a person's own content with `data-look="content"` and colours that are data with `data-look="data"`. Reports are kept: `design_look_reports` with `source` compares the same screen before and after.

From a terminal: `python -m vitruvius_hoard.look URL --out folder`; `--sections 8` also goes through the pages of its menu.

## Check the family

**Critique → Family**, or `design_look_family`. Asks the Hub for the open applications and opens each one; **With their sections** (`sections`) also visits the pages of its menu, without pressing anything that makes or removes. It works in the background and can be stopped.

Each application keeps its picture, its score, the one it had before and its worst section, as a list or as a wall of screens. **Shared faults** gathers the same fault on the same piece in two applications or more: it usually comes from the shared package, so one change mends them all. Press it to see only the applications that have it.

`action` is `start`, `read` or `stop`; `apps` limits the review to a few, and opens the ones that are closed. When it ends it emits `vitruvius.look.family`, which a rule of the Hub can pick up.

## Correcting it

`design_look_fix` works on an application made here. For each fault that one line can correct it finds the declaration that writes the measured value (through custom properties too) and proposes a change of that line: a flat colour for a gradient, the system radius for a pill, ink dark enough to read, no glow, no lift on hover, normal case, still motion, larger targets. The changes wait on the canvas, each over its element with its measure. What needs judgement comes back in `by_hand`.

## The family's design system

**Design systems → Hoard**, or `design_house_system`. It is read from the theme file every app of the family uses, so it cannot drift from it: surfaces, inks, signals and type in dark and light, radii, heights, motion, glass, the tone of each app, the rules, 18 pieces in HTML and four starting screens (list and detail, editor with proposals, board of things, viewer).

`design_house_apply` creates an application from one of the screens, or dresses an existing application with the theme; also from the canvas, in **Project → Dress in the Hoard theme**. The theme goes in with its fonts and the application's stylesheets are said with it: each surface, ink, line, size, corner, shadow and control takes the variable that does the same job. Texts, layout, photographs, drawings (stripes, grids, a landscape made of gradients) and colours that are data stay, with the ink they carry. Dressing it twice changes nothing, and one undo takes it off. When an agent does it in a conversation, the canvas shows the page already dressed and each stylesheet is one change to keep or discard.

Four of the five starters (all but the booking one) and the 31 original templates, measured in dark with `design_look_check` before and after, go from 7-51 points to 0-23. The only low-contrast text is one drawn on a poster. The rest needs judgement: equal cards, a subtitle that explains, several main actions, or is the drawing of the application itself.
