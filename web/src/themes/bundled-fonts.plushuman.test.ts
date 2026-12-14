import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import { FONT_CHOICES } from "./fonts";
import { BUILTIN_THEMES } from "./presets";

// The shipped build fetches no font: no built-in theme and no entry of the font picker carries a stylesheet
// URL, and the face a stack leads with is declared by the bundled sheet (public/fonts/fonts.css, linked by
// index.html) or by index.css (the terminal's JetBrains Mono). A theme or a font upstream adds later fails
// here until its files are bundled.
const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const FONTS = path.join(WEB, "public/fonts");
const sheet = readFileSync(path.join(FONTS, "fonts.css"), "utf8");
const declared = new Set(
  [...(sheet + readFileSync(path.join(WEB, "src/index.css"), "utf8")).matchAll(/font-family:\s*'([^']+)';/g)].map(
    (match) => match[1],
  ),
);

/** The quoted family a stack leads with: a web font. A stack that leads with a keyword is a system stack. */
const leadingFace = (stack: string | undefined): string[] => {
  const match = /^\s*"([^"]+)"/.exec(stack ?? "");
  return match ? [match[1]] : [];
};

const themes = Object.values(BUILTIN_THEMES).map((theme) => ({ name: theme.name, typography: theme.typography }));

describe("the dashboard's fonts ship with it", () => {
  it("links the bundled sheet and no font host", () => {
    const html = readFileSync(path.join(WEB, "index.html"), "utf8");
    expect(html).toContain('<link rel="stylesheet" href="/fonts/fonts.css" />');
    expect(html).not.toMatch(/fonts\.(googleapis|gstatic)\.com/);
  });

  it("every face of the sheet is a file beside it", () => {
    const files = [...sheet.matchAll(/url\('\.\/([\w.-]+\.woff2)'\)/g)].map((match) => match[1]);
    expect(files.length).toBeGreaterThan(0);
    expect(files.filter((name) => !existsSync(path.join(FONTS, name)))).toEqual([]);
    expect(sheet).not.toContain("://");
  });

  it.each(themes)("theme $name leads with bundled faces and fetches no stylesheet", ({ typography }) => {
    expect(typography.fontUrl).toBeUndefined();
    const faces = [typography.fontSans, typography.fontMono, typography.fontDisplay].flatMap(leadingFace);
    expect(faces.filter((family) => !declared.has(family))).toEqual([]);
  });

  it.each(FONT_CHOICES)("font choice $id leads with a bundled face and fetches no stylesheet", ({ fontUrl, stack }) => {
    expect(fontUrl).toBeUndefined();
    expect(leadingFace(stack).filter((family) => !declared.has(family))).toEqual([]);
  });

  it("the picker still offers its web fonts", () => {
    expect(FONT_CHOICES.flatMap(({ stack }) => leadingFace(stack)).length).toBeGreaterThanOrEqual(11);
  });
});
