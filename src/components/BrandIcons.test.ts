import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { GithubIcon, SlackIcon } from "./BrandIcons";

describe("the GitHub and Slack marks lucide-react 1 dropped", () => {
  it("render as Lucide icons: one filled path, the Lucide class, size and aria-hidden", () => {
    for (const [Icon, name] of [[GithubIcon, "github"], [SlackIcon, "slack"]] as const) {
      const markup = renderToStaticMarkup(createElement(Icon, { size: 14, className: "shrink-0" }));
      expect(markup).toMatch(new RegExp(`^<svg[^>]*class="lucide lucide-${name} shrink-0"`));
      expect(markup).toContain('width="14"');
      expect(markup).toContain('height="14"');
      expect(markup).toContain('viewBox="0 0 24 24"');
      expect(markup).toContain('aria-hidden="true"');
      expect(markup.match(/<path\b/g)).toHaveLength(1);
      expect(markup).toContain('fill="currentColor"');
      expect(markup).toContain('stroke="none"');
    }
  });

  it("expose the LucideIcon display names", () => {
    expect((GithubIcon as { displayName?: string }).displayName).toBe("Github");
    expect((SlackIcon as { displayName?: string }).displayName).toBe("Slack");
  });
});
