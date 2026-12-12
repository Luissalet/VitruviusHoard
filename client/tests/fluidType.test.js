import test from "node:test";
import assert from "node:assert/strict";
import { fluidSize, pixelsAt, savedSize } from "../src/canvas/fluidType.js";

test("the two endpoints match the canvas and render recipe", () => {
  assert.equal(fluidSize("42", "96"), "clamp(42px, calc(26.571429px + 4.821429vw), 96px)");
  assert.equal(fluidSize(20, 20), "20px");
  assert.deepEqual([240, 320, 390, 768, 1440, 1920].map(w => pixelsAt(42, 96, w)), [42, 42, 45.4, 63.6, 96, 96]);
});

test("reopen exact saved endpoints without reading children or unrelated style values", () => {
  const css = fluidSize(33, 121);
  const title = '<h1 id="cover" style="color: red; font-size: ' + css + ';">Heading</h1>';
  assert.deepEqual(savedSize(title), {from_px: 33, to_px: 121});
  assert.equal(savedSize('<div>' + title + '</div>'), null);
  assert.equal(savedSize(title.replace("font-size", "line-height")), null);
  assert.equal(savedSize(title.replace("33px", "24px")), null);
  assert.equal(savedSize(title.replace(';">', '; font: 15px Arial;">')), null);
  assert.equal(savedSize(title.replace("style=", "data-style=")), null);
});

test("incomplete or inverted endpoints never become CSS", () => {
  for (const [a, b] of [["", 80], [12, 321], [11, 80], [60, 34], [18, "18px"], [18.5, 96]]) {
    assert.equal(fluidSize(a, b), null);
  }
});
