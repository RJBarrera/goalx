import assert from "node:assert/strict";
import test from "node:test";
import { normalizeMatchForm } from "./matchFormContract.js";

const response = {
  success: true,
  competition: "league-a",
  teams: ["A", "B"],
  fields: [
    { name: "date", type: "date", required: true, group: "identification" },
    { name: "home_team", type: "string", required: true, group: "teams" },
    { name: "away_team", type: "string", required: true, group: "teams" },
    { name: "home_goals", type: "integer", required: true, group: "teams" },
    { name: "away_goals", type: "integer", required: true, group: "teams" },
  ],
  derivedFields: [{ name: "total_cards", type: "integer", group: "cards" }],
};

test("normalizes the API fields and calculated fields", () => {
  const form = normalizeMatchForm(response, "league-a");
  assert.equal(form.fields[1].type, "team");
  assert.equal(form.fields[3].type, "number");
  assert.deepEqual(form.derivedFields, [{ name: "total_cards", type: "number" }]);
});

test("rejects stale competitions and incomplete or unknown schemas", () => {
  assert.throws(() => normalizeMatchForm(response, "league-b"));
  assert.throws(() => normalizeMatchForm({ ...response, fields: response.fields.slice(0, 3) }, "league-a"));
  assert.throws(() => normalizeMatchForm({ ...response, derivedFields: [{ name: "unknown" }] }, "league-a"));
});
