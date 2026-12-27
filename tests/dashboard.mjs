import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { badges, csv, lookup, share, validate } from "../docs/counts.mjs";

const { stats, rows } = JSON.parse(readFileSync("docs/data/dashboard.json"));

test("the full download matches the repository CSV", () => {
  validate({ stats, rows });
  assert.equal(csv(rows), readFileSync("data/library_counts.csv", "utf8"));
});

test("case variants cannot silently replace an exact match", () => {
  const examples = [["PIL"], ["Requests"], ["requests"]];
  assert.deepEqual(lookup(examples, "pil"), [["PIL"]]);
  assert.deepEqual(lookup(examples, "requests"), [["requests"]]);
  assert.equal(lookup(examples, "REQUESTS").length, 2);
  assert.deepEqual(lookup(examples, "unknown"), []);
});

test("badges use the complete roster, dates, escaped labels and repository rank", () => {
  const sample = { totalRepos: 70011, lastDate: "2026-12-01" };
  const b = badges(["example_name", 26042, 64058, 3], sample);
  assert.match(b[0].markdown, /26,042 of 70,011/);
  assert.match(b[1].url, /example__name.*2026--12--01-37.20%25/);
  assert.match(b[2].url, /-%233-/);
  assert.equal(share(1, sample.totalRepos), "<0.01%");
});

test("reject stale, incomplete and inconsistent snapshots", () => {
  const small = { ...stats, uniquePackages: 2 };
  const a = ["x", 2, 4, 1];
  for (const invalid of [[], [a, a], [a, ["y", 2, 2, 2]], [a, ["y", 1, 0, 2]]]) {
    assert.throws(() => validate({ stats: small, rows: invalid }));
  }
  assert.throws(() => validate({ stats: { ...stats, totalRepos: 1 }, rows }));
});
