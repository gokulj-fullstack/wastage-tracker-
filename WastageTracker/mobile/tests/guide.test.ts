import test from "node:test";
import assert from "node:assert/strict";
import { displayRegionAt, guideInPhoto, photoPointAt } from "../src/features/wastage/guide.ts";

test("maps a matching preview to the same image region", () => {
  const result = guideInPhoto({ left: .1, top: .6, width: .8, height: .2 }, { width: 300, height: 400 }, { width: 1200, height: 1600 });
  assert.ok(Math.abs(result.left - .1) < 1e-9);
  assert.ok(Math.abs(result.top - .6) < 1e-9);
  assert.ok(Math.abs(result.width - .8) < 1e-9);
  assert.ok(Math.abs(result.height - .2) < 1e-9);
});
test("accounts for horizontal cover cropping", () => {
  const result = guideInPhoto({ left: 0, top: 0, width: 1, height: 1 }, { width: 300, height: 400 }, { width: 1600, height: 1200 });
  assert.ok(result.left > 0);
  assert.ok(result.width < 1);
  assert.equal(result.top, 0);
  assert.equal(result.height, 1);
});
test("tap location maps through a contained portrait photo", () => {
  const point = photoPointAt({ x: 150, y: 250 }, { width: 300, height: 500 }, { width: 1200, height: 1600 });
  assert.deepEqual(point, { x: .5, y: .5 });
  assert.equal(photoPointAt({ x: 150, y: 25 }, { width: 300, height: 500 }, { width: 1200, height: 1600 }), null);
});
test("selected display box stays inside the photo", () => {
  const region = displayRegionAt(.97, .96);
  assert.ok(region.left >= 0 && region.left + region.width <= 1);
  assert.ok(region.top >= 0 && region.top + region.height <= 1);
});
