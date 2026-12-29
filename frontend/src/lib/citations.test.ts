/** Tests for turning citation markers into links. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { linkCitations } from "./citations.ts";

test("markers become links, and code is unchanged", () => {
  assert.equal(linkCitations("A [1][2]."), "A [1](#source-1)[2](#source-2).");
  assert.equal(linkCitations("Use `x[1]` [2]."), "Use `x[1]` [2](#source-2).");
  assert.equal(linkCitations("```\nx[1]\n``` [1]"), "```\nx[1]\n``` [1](#source-1)");
});
