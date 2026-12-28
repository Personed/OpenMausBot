import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { actionFor, BoopFaceAvatar } from "./BoopFaceAvatar";

describe("actionFor", () => {
  it("shows a bot's state as its expression", () => {
    expect(actionFor("working")).toBe("waiting-wave");
    expect(actionFor("sleeping")).toBe("sleep");
    expect(actionFor("celebrate")).toBe("bounce");
  });

  it("lets a one-shot motion play over the state", () => {
    expect(actionFor("idle", "success")).toBe("success");
    expect(actionFor("idle", "none")).toBe("idle");
  });
});

describe("BoopFaceAvatar", () => {
  it("draws the BoopFace element with the bot's marks and label", () => {
    const markup = renderToStaticMarkup(
      createElement(BoopFaceAvatar, { color: "green", label: "Mochi", kind: "bot", state: "working" }),
    );
    expect(markup).toContain("<boop-face");
    expect(markup).toMatch(/^<span data-avatar="mascot" data-avatar-kind="bot"/);
    expect(markup).toContain('aria-label="Mochi"');
    expect(markup).toContain('role="img"');
  });

  it("hides a decorative face from assistive tech", () => {
    const markup = renderToStaticMarkup(createElement(BoopFaceAvatar, { color: "green" }));
    expect(markup).not.toContain("data-avatar");
    expect(markup).toContain('aria-hidden="true"');
  });
});
