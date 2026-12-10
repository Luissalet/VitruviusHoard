import test from "node:test";
import assert from "node:assert/strict";
import { preferredRecommendation } from "../src/canvas/templateRecommendations.js";

const counter = {id: "counter", feature_coverage: {requested: 1, matched: 0}};
const keypad = {id: "keypad", feature_coverage: {requested: 1, matched: 1}};

test("a requested control takes priority over an unrelated template", () => {
  assert.equal(preferredRecommendation([counter, keypad]), keypad);
  assert.equal(preferredRecommendation([counter]), undefined);
  assert.equal(preferredRecommendation([]), undefined);
});

test("descriptions without specific controls and older results keep their suggested order", () => {
  const landing = {id: "landing", feature_coverage: {requested: 0, matched: 0}};
  const older = {id: "older"};
  assert.equal(preferredRecommendation([landing, older]), landing);
  assert.equal(preferredRecommendation([older, landing]), older);
});
