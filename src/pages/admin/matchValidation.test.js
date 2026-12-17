import assert from "node:assert/strict";
import test from "node:test";
import { prepareMatchValues, validateMatch } from "./matchValidation.js";

const fields = [
  { name: "date", type: "date", required: true },
  { name: "home_team", type: "team", required: true },
  { name: "away_team", type: "team", required: true },
  { name: "home_shots_total", type: "number", required: true },
  { name: "home_sont", type: "number", required: true },
  { name: "referee", type: "text", required: false },
];
const teams = ["A", "B"];
const valid = { date: "2024-02-29", home_team: "A", away_team: "B", home_shots_total: "10", home_sont: "4", referee: "" };

test("validates and prepares typed input without missing optional values", () => {
  assert.equal(validateMatch(fields, valid, teams), "");
  assert.deepEqual(prepareMatchValues(fields, valid), {
    date: "2024-02-29", home_team: "A", away_team: "B", home_shots_total: 10, home_sont: 4,
  });
});

test("rejects unknown or duplicate teams and impossible shot counts", () => {
  assert.equal(validateMatch(fields, { ...valid, home_team: "C" }, teams), "invalidForm");
  assert.equal(validateMatch(fields, { ...valid, away_team: "A" }, teams), "sameTeams");
  assert.equal(validateMatch(fields, { ...valid, home_sont: "11" }, teams), "shotsInvalid");
});

test("rejects impossible dates and non-integer statistics", () => {
  assert.equal(validateMatch(fields, { ...valid, date: "2023-02-29" }, teams), "invalidForm");
  assert.equal(validateMatch(fields, { ...valid, home_sont: "1.5" }, teams), "invalidForm");
  assert.equal(validateMatch(fields, { ...valid, home_sont: "" }, teams), "invalidForm");
});

test("enforces backend integer, aggregate and referee limits", () => {
  const extra = [
    { name: "fixture_id", type: "number", required: true },
    { name: "home_corners", type: "number", required: true },
    { name: "away_corners", type: "number", required: true },
  ];
  const values = { ...valid, fixture_id: "1", home_corners: "2147483647", away_corners: "0" };
  assert.equal(validateMatch([...fields, ...extra], values, teams), "");
  assert.equal(validateMatch([...fields, ...extra], { ...values, fixture_id: "0" }, teams), "invalidForm");
  assert.equal(validateMatch([...fields, ...extra], { ...values, away_corners: "1" }, teams), "invalidForm");
  assert.equal(validateMatch([...fields, ...extra], { ...values, home_corners: "2147483648" }, teams), "invalidForm");
  assert.equal(validateMatch(fields, { ...valid, referee: "a".repeat(201) }, teams), "invalidForm");
});
