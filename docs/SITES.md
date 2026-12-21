# Sites with several pages

A site is made on the Canvas, on its real pages. [Español](SITES.es.md) · [Canvas guide](CANVAS-GUIDE.md)

## Pages

The button with the name of the open page lists the others and adds a new one. **Pages** shows them all at once, small:

- A click picks a page and shows the threads that leave it. Double-click or Enter opens it.
- Drag a page to change the order. From the keyboard, Alt + arrow.
- The “…” menu has the name, address, description for search engines, duplicate, the site menu and remove. Changing an address corrects the links that led to it.
- When the menu names pages that do not exist, **Create** makes them all in one go.
- Under each page is what it lacks: links that lead nowhere, or no page linking to it.

A new page takes the header and footer of the home page, which become linked pieces from then on, and joins the menu.

**Navigate** (N) walks the site as a visitor.

## Links

Select a button, a text, a picture or a card and drag the chain link of its bar. As it leaves the page the others come up below: let go over the one you want, or over **New page** to create it and link it. **Design → Link** does the same, and also takes a web address, an email or a section (`#hours`).

A linked `button` becomes a real link with the same look.

## Linked pieces

**Make a linked piece**, in Design or in the context menu, turns a header, a footer or a card into a shared design. It looks for elements made the same way on every page and links them too, keeping what each one said differently.

- Change any copy, with any tool, and all of them change.
- **Only here** lets this copy keep its text or picture, or its look. **In all** gives it back to the design.
- **Every copy with its own text and picture** is the usual choice for a card: only the look is shared.
- The panel lists the pages it is on and which copies have something of their own. **Linked**, in the drawer, gathers them, outlines the copies on the page and adds the missing ones.
- **Unlink** frees a copy and **Link again** joins it back, with its own words when they fit.

## Content

**Content** keeps products, posts or people in a table. Bring it from a CSV or XLSX file, from cells copied from a sheet, or from another app, such as a Nightingale dataset. Edit it in place and drop pictures on their cells.

- **Fill the selected card** repeats the card you have selected, one per record, with each field in its place. Without a card it makes a new list.
- **A page for each record** creates one for each, all with the same design. The cards lead to it.
- On the page, sort, filter or limit a list from **Design**. What you type on a card changes its record everywhere. Deleting a card takes it out of that list, not out of the table. Duplicating it adds a record.
- **Refresh** reads the source table again. Records are matched by their title, and what you added in fields of your own stays.

## In the project

All of it is project source with its history: `pages/`, the designs in `pieces/`, the tables in `content/`, and `site.json` with the order and names. Each copy is written out in full in its page, so the site needs nothing to run.

| | HTTP, under `/design/api/app-projects/{id}/site` | MCP |
| --- | --- | --- |
| Read the site | `GET` | `app_site` |
| Pages | `POST /pages` | `app_site_page` |
| Links | `POST /link` | `app_site_link` |
| Linked pieces | `POST /pieces` | `app_site_piece` |
| Content | `POST /content`, `GET /content/{collection}` | `app_site_content` |

### Actions

`app_site_page` takes `add`, `copy`, `rename`, `move`, `remove`, `menu` and `from_menu`. `app_site_piece` takes `link`, `unlink`, `relink`, `own`, `share`, `insert`, `rename`, `each` and `delete`. `app_site_content` takes `import`, `refresh`, `create`, `rows`, `fields`, `rename`, `place`, `detail`, `list` and `delete`. Every call is one undoable revision and returns `undo`. Pass `expected_revision` to refuse a change on a source that has moved on.

A copy is an element with `data-piece` and `data-copy`. `data-slot` names an element of the design and `data-own` says what the copy keeps there (`content`, `style`). A list is a container with `data-list` and `data-list-piece`, and each card has `data-record`. Any edit of the source, from the Canvas, a patch or an agent, goes through the same step on save: the change made inside a copy is taken to the design and written in the other copies.

Pictures of a collection are kept as files next to the project and named `/assets/media/…`. They are part of the preview and of the exported ZIP.
