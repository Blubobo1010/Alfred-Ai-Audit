import { describe, expect, it } from "vitest";

import { BUILTIN_THEMES } from "./presets";

// No dashboard theme of this build is named after Nous: upstream's "Nous Blue" is named after the colour. Only
// the label and the description change; the id stays, so a theme saved before the rename still resolves. A theme
// upstream adds later under that name fails here.
describe("dashboard theme names", () => {
  it("no built-in theme shows the name", () => {
    const shown = Object.values(BUILTIN_THEMES).map((theme) => `${theme.label} ${theme.description}`);

    expect(shown.filter((text) => /nous/i.test(text))).toEqual([]);
  });

  it("the blue theme is called Cobalt, under the id upstream gave it", () => {
    expect(BUILTIN_THEMES["nous-blue"]?.label).toBe("Cobalt");
  });
});
