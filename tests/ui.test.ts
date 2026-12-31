import { it, expect } from "vitest";
import { time, groups, size, progressStatus } from "../src/ui";
it("shows complementary stage percentages and waits for the final unit", () => {
  expect(progressStatus(12, 31)?.text).toBe("39% complete · 61% remaining");
  expect(progressStatus(0, 31)?.text).toBe("0% complete · 100% remaining");
  expect(progressStatus(999, 1000)?.text).toBe("99% complete · 1% remaining");
  expect(progressStatus(31, 31)?.text).toBe("100% complete · 0% remaining");
  expect(progressStatus(1, 0)).toBeNull();
  expect(progressStatus(-1, 4)?.value).toBe(0);
  expect(progressStatus(11, 10)?.value).toBe(10);
});
import { validInstagramLink } from "../src/imports";
it("seeks without losing hours or milliseconds", () => {
  expect(time(5500)).toBe("00:05.500");
  expect(time(3661000)).toBe("01:01:01.000");
});
it("displays large sizes", () => expect(size(1073741824)).toBe("1.0 GB"));
it("routes all destinations without duplicates", () => {
  const pages = groups.flatMap((x) => x.pages);
  expect(pages).toHaveLength(31);
  expect(new Set(pages).size).toBe(pages.length);
  expect(pages).toEqual(
    expect.arrayContaining([
      "Scene to AI Prompt",
      "SEO Generator",
      "Voice Studio",
    ]),
  );
  for (const group of groups)
    expect(group.icons).toHaveLength(group.pages.length);
});
it("accepts Instagram video permalinks and blocks other pages", () => {
  expect(
    validInstagramLink("https://www.instagram.com/reel/Ab-C_1/?igsh=sample"),
  ).toBe(true);
  expect(validInstagramLink("https://instagram.com/creator/p/Ab123/")).toBe(
    true,
  );
  expect(validInstagramLink("https://instagram.com/share/reel/Ab123/")).toBe(
    true,
  );
  expect(validInstagramLink("https://instagram.com/reels/audio/123/")).toBe(
    false,
  );
  expect(validInstagramLink("https://instagram.com.example.com/p/abc/")).toBe(
    false,
  );
  expect(validInstagramLink("https://me@instagram.com/reel/abc/")).toBe(false);
});
import { remaining, parseTime } from "../src/review";
it("limits completion to the available modules", () => {
  const p = { pending: ["vision", "script", "assets", "transcription"] };
  const state = {
    system: { tools: { "whisper-cli": true, "llama-server": true } },
    models: {
      small: { installed: true },
      vision: { installed: true },
      projector: { installed: false },
    },
  };
  const opts = { runtime: "llama.cpp", model: "small" };
  expect(remaining(p, state, opts).ready).toEqual([
    "script",
    "assets",
    "transcription",
  ]);
  expect(remaining(p, state, opts).blocked).toEqual(["vision"]);
  state.models.projector.installed = true;
  expect(remaining(p, state, opts).blocked).toEqual([]);
});
it("looks up times without dropping hours or fractions", () => {
  expect(parseTime("01:03:08.5")).toBe(3788500);
  expect(parseTime("05:03,017")).toBe(303017);
  expect(parseTime("05:64")).toBeUndefined();
  expect(parseTime("S021")).toBeUndefined();
});
