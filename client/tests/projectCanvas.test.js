import test from "node:test";
import assert from "node:assert/strict";
import { followPresence, presenceRecord } from "../src/pages/projectCanvas.js";

const call = {
  type: "canvas/presence", id: "edit-1", actor: { id: "assistant", name: "Assistant" }, revision: "before",
  target: { box: null, sources: ["pages/index.html:5:1"] }, expires_at: 10_000,
};

test("an edit presence is sent again for the refreshed revision while its cursor is still shown", () => {
  const record = presenceRecord(call, 9_000);
  assert.deepEqual(record, { id: "edit-1", actor: call.actor, target: call.target, revision: "before", until: 14_000 });
  assert.deepEqual(followPresence(record, "after", 12_000), {
    type: "canvas/presence", id: "follow-edit-1", actor: call.actor, target: call.target, revision: "after",
    expires_at: 13_500,
  });
});

test("no repeated presence for the same revision, after the cursor faded, or without a revision", () => {
  const record = presenceRecord(call, 9_000);
  assert.equal(followPresence(record, "before", 12_000), null);
  assert.equal(followPresence(record, "after", 14_000), null);
  assert.equal(followPresence(record, undefined, 12_000), null);
  assert.equal(followPresence(null, "after", 12_000), null);
});

test("only a well-formed edit presence is remembered", () => {
  assert.equal(presenceRecord({ ...call, type: "dock/call" }), null);
  assert.equal(presenceRecord({ ...call, target: undefined }), null);
  assert.equal(presenceRecord({ ...call, revision: 3 }), null);
  assert.equal(presenceRecord({ ...call, expires_at: undefined }, 500).until, 4_500);
});
