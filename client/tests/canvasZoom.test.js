import assert from "node:assert/strict";
import test from "node:test";
import { deskLayout, revealSpan, stepZoom, wheelZoom, zoomKey, zoomedScroll } from "../src/canvas/zoom.js";

test("auto width keeps a desktop layout and fits it when the panels leave less room", () => {
  const desk = { choice: "fit", chosen: 0, minimum: 960, enabled: true };
  assert.deepEqual(deskLayout({ ...desk, stage: 1200 }), { page: 1200, zoom: 1 });
  assert.deepEqual(deskLayout({ ...desk, stage: 720 }), { page: 960, zoom: .75 });
  assert.deepEqual(deskLayout({ ...desk, stage: 720, chosen: 1440 }), { page: 1440, zoom: .5 });
  assert.deepEqual(deskLayout({ ...desk, stage: 720, chosen: 390 }), { page: 390, zoom: 1 });
  assert.deepEqual(deskLayout({ ...desk, stage: 720, choice: 1.5 }), { page: 960, zoom: 1.5 });
  assert.deepEqual(deskLayout({ ...desk, stage: 358, enabled: false, choice: 2 }), { page: 358, zoom: 1 });
});

test("steps go to the next stop from any value and stay inside the limits", () => {
  assert.equal(stepZoom(1, 1), 1.1);
  assert.equal(stepZoom(1, -1), .9);
  assert.equal(stepZoom(.62, 1), .67);
  assert.equal(stepZoom(4, 1), 4);
  assert.equal(stepZoom(.25, -1), .25);
  const out = wheelZoom(1, 100);
  assert.ok(out < .85 && out > .8);
  assert.ok(Math.abs(wheelZoom(out, -100) - 1) < 1e-9);
});

test("only Ctrl or Cmd with plus, minus or zero asks for a zoom", () => {
  assert.equal(zoomKey({ ctrlKey: true, key: "+" }), 1);
  assert.equal(zoomKey({ metaKey: true, key: "=" }), 1);
  assert.equal(zoomKey({ ctrlKey: true, key: "-" }), -1);
  assert.equal(zoomKey({ ctrlKey: true, key: "0" }), 0);
  assert.equal(zoomKey({ key: "0" }), null);
  assert.equal(zoomKey({ ctrlKey: true, altKey: true, key: "0" }), null);
});

test("a zoom without a pointer keeps the selected piece in view, its start first", () => {
  const desk = { stage: 1000, page: 1000, zoom: 2 };
  assert.equal(revealSpan({ ...desk, scroll: 500, x: 50, w: 900 }), 84);
  assert.equal(revealSpan({ ...desk, scroll: 500, x: 300, w: 100 }), 500);
  assert.equal(revealSpan({ ...desk, scroll: 0, x: 600, w: 100 }), 416);
});

test("the page point under the pointer stays there", () => {
  const stage = 1000, page = 1000, x = 300;
  const scroll = zoomedScroll({ stage, page, from: 1, to: 2, scroll: 0, x });
  assert.equal((scroll + x) / 2, 300);
  // At half size the page is centred with 250 px at each side: the pointer at 400 is over its point 300.
  assert.equal((zoomedScroll({ stage, page, from: .5, to: 2, scroll: 0, x: 400 }) + 400) / 2, 300);
});
