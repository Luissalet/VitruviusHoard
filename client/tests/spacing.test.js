import assert from "node:assert/strict";
import test from "node:test";
import { spacingValue } from "../src/canvas/spacing.js";

test("spacing reads each edge of older preview snapshots and preserves signed margins", () => {
  const piece = {computed: {margin: "8px auto -3px", padding: "2px 6px"}};
  assert.deepEqual(spacingValue([piece], "margin", "left"), {initial: 0, text: "auto", mixed: false});
  assert.equal(spacingValue([piece], "margin", "bottom").initial, -3);
  assert.equal(spacingValue([piece], "padding", "left").initial, 6);
  assert.equal(spacingValue([piece], "padding", "all").mixed, true);
});

test("computed sides take priority and common edges stay editable across a selection", () => {
  const pieces = [{computed: {margin: "8px", marginRight: "-4px"}}, {computed: {margin: "8px"}}];
  assert.equal(spacingValue(pieces, "margin", "right").mixed, true);
  assert.deepEqual(spacingValue(pieces, "margin", "left"), {initial: 8, mixed: false, text: "8px"});
});
