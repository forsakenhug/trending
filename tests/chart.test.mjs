import assert from "node:assert/strict";
import test from "node:test";

import { crc32, expand, renderChart, shardOf } from "../proxy/functions/chart.mjs";

test("shard matches the Python build (zlib.crc32 % 1024)", () => {
  assert.equal(crc32("torvalds/linux"), 2055713681);
  assert.equal(shardOf("Torvalds/Linux"), 913);
});

test("expand rebuilds totals and dates", () => {
  const entry = { repo: "a/b", start: "2026-12-01", first: 10, gains: [1, 2, 3] };
  assert.deepEqual(expand(entry, 100), [
    { day: "2026-12-01", total: 10 },
    { day: "2026-12-02", total: 11 },
    { day: "2026-12-03", total: 13 },
    { day: "2026-12-04", total: 16 },
  ]);
  assert.deepEqual(expand(entry, 2).map((p) => p.day), ["2026-12-03", "2026-12-04"]);
});

test("chart is well-formed and escapes names", () => {
  const svg = renderChart({ repo: "a/<b>", start: "2026-12-01", first: 10, gains: [5, 5] }, 30, "auto");
  assert.ok(svg.startsWith("<svg") && svg.endsWith("</svg>"));
  assert.ok(svg.includes("a/&lt;b&gt;") && !svg.includes("<b>"));
  assert.ok(svg.includes("+10 in 2 days"));
});

test("a single data point renders a message, not a broken chart", () => {
  const svg = renderChart({ repo: "a/b", start: "2026-12-01", first: 10, gains: [] }, 30, "dark");
  assert.ok(svg.includes("Tracking started 2026-12-01"));
});
