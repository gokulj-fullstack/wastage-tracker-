import test from "node:test";
import assert from "node:assert/strict";
import { parseScale } from "../src/features/wastage/parseScale.ts";
test("valid scale digits with explicit kilograms", () => {
  assert.equal(parseScale("1.250 kg"), "1.250");
  assert.equal(parseScale("0.85 kg"), "0.850");
  assert.equal(parseScale("12.750\nkg"), "12.750");
  assert.equal(parseScale("2.450", true), "2.450");
});
test("reject ambiguous or invalid readings", () => {
  for (const s of [
    "",
    "0.000",
    "1.250",
    "250 g",
    "1.250 lb",
    "1.250 kg 2.450 kg",
    "51",
    "1.2.3",
    "O.85",
    "1.250\n2.250",
    "9O",
    "-1",
  ])
    assert.equal(parseScale(s), null, s);
  assert.equal(parseScale("250 g", true), null);
  assert.equal(parseScale("2.450 1.500", true), null);
});
