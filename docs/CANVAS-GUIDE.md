# Canvas guide

The Canvas is the desk where an application or a page is put together: you see the real page, change it with handles and menus, and the agent works on the same page at the same time. [Castellano](CANVAS-GUIDE.es.md) · [API and MCP reference](APP_CANVAS.md)

<img src="screenshots/canvas.png" width="760" alt="The Canvas with four changes an agent proposes, each marked on its element">

## Start

The Canvas reopens the last application. With none, or from **Project → New application**, there are three ways in:

- **Choose a template.** The gallery sorts applications, pages and blocks into categories with their counts (Dashboards and data, Shop, Account and sign-in, Forms…). Search, filter and scroll: more load on their own. The detail panel shows the desktop and phone views, the styles, the brand colour, the name and the language. **Create and open in Canvas** stays in sight, and a double click on a template creates it directly.
- **Describe what you want.** “A drum machine in light mode with brand colour #69fbd3, without tables” returns three proposals with their reasons, the controls they cover and the ones you ruled out.
- **Start blank.** **Add first piece** opens the pieces drawer.

## The desk

- **Modes.** **Select** (V) to work on the page, **Navigate** (N) to use it as a visitor and **Comment** to pin notes.
- **Pieces drawer** at the left and **panel** at the right, with Conversation (and history), Design, Elements, Sizes, Changes and Site. Both open and close from the toolbar.
- **Talk** (the microphone in the toolbar): press and speak, or hold it. What was understood shows as steps, and whatever changes something waits for your yes. It is only offered when a speech engine is reachable through the Hub.
- **Zoom.** Ctrl + wheel, Ctrl with +, − and 0, or the percentage menu. On a touch screen, two fingers zoom and move the page (from 768 px wide). **Fit** shows the whole width. Zoom keeps the CSS width, so breakpoints stay where they are.
- **Phone beside** opens the same page at 390 px next to the canvas. Changes appear in both views and a click in either selects the same piece.
- **Check sizes** (the **Sizes** tab) measures the saved home page at 320, 390, 768 and 1440 px and locates clipped text, overlaps and overflow.

On a phone the panels are bottom sheets.

## Pieces

The drawer has three tabs:

- **Basic:** buttons, fields, text, icons, images, cards, bars, lists, tables and scroll areas.
- **Blocks:** 336 blocks from the library (heroes, pricing, menus, footers, product cards, tables, schedules, sign-in forms, players…). A block joins the open page with its structure, styles and behaviour, and takes the project's paper, ink, accent and typeface. Clear **In the project's colours** to keep the original ones. It adapts to the room it is given, inside a column as well.
- **My pieces:** anything you saved from the menu of a selection. They work in every project and can be renamed and deleted.

Click a piece to add it next to the selection, or drag it into place. With **Auto**, buttons, fields, icons and text go inside the selection, the top bar goes to the start of the page, and cards, lists and blocks go below. **Before**, **Inside** and **After** decide it by hand.

Ctrl+C, Ctrl+X and Ctrl+V copy, cut and paste the selection, between projects too. Deleting a block takes its styles and scripts with it.

## Select and move

- Click to pick a piece, Shift + click to add others, and **Rectangle select** to surround several.
- The dotted handle nests and reorders: the outline marks the container and the line marks the position. The four-way arrow moves a piece with guides.
- **Elements** shows the page tree. You can drag there too, and **Move to another layer…** does the same from the keyboard.
- Arrow keys move one pixel and Shift + arrow moves ten. Delete removes, Ctrl+D duplicates, Ctrl+Z undoes and Ctrl+Shift+Z redoes.
- Double-click a text to type in it.
- The right button opens the piece's menu: copy, save to My pieces, change its look or move it.

## Change the look

Everything is in **Design**:

- **Shape and size:** corners, pill, circle; fixed, flexible or fit-to-content width; scroll; pin to the window or to another piece.
- **Appearance and material:** fill, border, text, gradients with both ends and the angle, and the project's colours, which stay linked to the theme.
- **Glass** in five variants: frosted, clear, lens (bends what is behind it at the edges), reflective and tinted, with sliders for blur, veil, reflection and refraction. Also matte, metal, paper, neon, relief, outline and aurora, and a light that follows the pointer.
- **Texture:** blueprint, waves, contours or graphite.
- **Motion:** on entrance (Fade, Rise, Left, Right, Zoom, Focus, Uncover), on hover (Lift, Tilt, Shine, Press, Underline), continuous (Float, Heartbeat, Marquee, Gradient) and with the scroll (Parallax, Grow, Progress). **Cascade** brings in the children of a container one after another. Point at a tile to see its effect, then adjust duration, delay and intensity. In **Navigate** the page moves as a visitor will see it.
- **Image and framing:** embed a local file, write its alternative text and adjust the crop.
- **Copy style** and **Paste style** repeat the look of a piece on others.
- **Align and distribute** arranges a selection of several pieces.

**Typefaces** mixes heading and body fonts, and the project's colours can come from an image, a reference or a brand.

## Work with the agent

In **Conversation**, common orders about the selection apply at once and without a model:

- material and shape: “frosted glass”, “make it metal”, “make it a pill”, “round the corners”
- size: “make it wider”, “300 px wide”, “make the size flexible”
- place: “add a scroll”, “pin this here”, “put this inside that”, “put these buttons in a row to the right of the title”
- pieces: “add a button inside that says Pay”, “add a pricing section below”, “duplicate this”, “delete it”
- motion: “lift on hover”, “slower”, “remove the motion”

The reply says what changed, for example “width 365 px → 754 px”. If the style is saved but does not show, because a page rule sets it or the piece already looked like that, the reply says so. Orders and replies work in English and Spanish. Other requests go to the agent with the selection you had when you sent them, and you can keep selecting other pieces while it works: “this” still means what it meant. Its named cursor travels to what it edits, and the changes of both appear in the same history. If both of you change the same measure at once, you can keep yours or take the agent's when you let go.

## Changes that wait for you

By default what an agent changes is applied directly. In the **Changes** tab, **The assistant's changes → Wait for your yes** makes each change wait instead: **Changes to decide** in the toolbar says how many there are, each one is numbered on its element, and the tab lists them with their reason and shows the page before and after.

- **Keep** (A) or **Discard** (X) one at a time, or use **Keep all** and **Discard all**. J and K go from one to the next, and Z undoes the last decision.
- A change on another page of the site says which one, and choosing it opens that page.
- When you discard one you can say why; the agent reads it the next time.
- Kept changes are saved as a new revision, so they can be undone like any other.

**Critique → Look** can send its measured fixes here too, one change per fault. See [Look](LOOK.md).

## Save and take it with you

Every change is a version with its author; what you keep at once is one step, however many files it touches. **History** can undo one step or return to an earlier version, and **Compare revisions** shows the differences. **Export** produces a standalone ZIP with the styles, blocks, licences, motion and data, which runs without Vitruvius.
