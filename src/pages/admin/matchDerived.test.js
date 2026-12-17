import assert from "node:assert/strict";
import test from "node:test";
import { deriveMatchValues } from "./matchDerived.js";

test("derives totals and remaining shots from captured statistics", () => {
  assert.deepEqual(deriveMatchValues({
    home_corners: "4", away_corners: "3",
    home_cards: "2", away_cards: "1",
    home_shots_total: "10", home_sont: "4",
    away_shots_total: "0", away_sont: "0",
  }), {
    total_corners: 7, total_cards: 3, home_shots_off: 6, away_shots_off: 0,
  });
});

test("does not derive from missing, invalid or inconsistent inputs", () => {
  assert.deepEqual(deriveMatchValues({
    home_corners: "", away_corners: "3",
    home_cards: "-1", away_cards: "1",
    home_shots_total: "2", home_sont: "3",
    away_shots_total: "3.5", away_sont: "1",
  }), {
    total_corners: "", total_cards: "", home_shots_off: "", away_shots_off: "",
  });
});
