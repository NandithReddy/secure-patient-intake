import { describe, expect, it } from "vitest";
import type { Span } from "../api";
import { chunk } from "./chunk";

const span = (start: number, end: number, category: string, text: string): Span => ({
  start,
  end,
  category,
  text,
});

describe("chunk", () => {
  it("returns a single plain chunk when there are no spans", () => {
    const out = chunk("hello world", []);
    expect(out).toHaveLength(1);
    expect(out[0].text).toBe("hello world");
    expect(out[0].span).toBeUndefined();
  });

  it("splits text around a span and tags it", () => {
    const out = chunk("SSN 123", [span(4, 7, "ID", "123")]);
    expect(out.map((c) => c.text)).toEqual(["SSN ", "123"]);
    expect(out[1].span?.category).toBe("ID");
  });

  it("keeps a trailing plain segment after the last span", () => {
    const out = chunk("a 123 b", [span(2, 5, "ID", "123")]);
    expect(out.map((c) => c.text)).toEqual(["a ", "123", " b"]);
  });

  it("drops an overlapping span instead of duplicating text", () => {
    const out = chunk("abcd", [span(0, 3, "NAME", "abc"), span(1, 4, "NAME", "bcd")]);
    // The second span starts before the cursor caught up; it must be skipped.
    expect(out.map((c) => c.text).join("")).toBe("abcd");
  });
});
