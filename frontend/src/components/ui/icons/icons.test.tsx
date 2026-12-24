/**
 * UI-002 criterion 9: the thirteen Lucide icons of `components-shared.md` §3, copied
 * as inline SVG components (no `lucide-react` dependency). Each renders an
 * <svg aria-hidden="true"> drawn with currentColor, and Lucide's ISC licence
 * sits beside them in `icons/LICENSE`.
 *
 * Export names are the Lucide name in PascalCase plus `Icon`, all from
 * `src/components/ui/icons/index.ts`.
 *
 * FRONTEND-009 adds a fourteenth, lucide `chart-column`, for the Stats nav
 * item: `ChartColumnIcon`, in the same shape as the others and under the same
 * licence. Its four paths are pinned below as Lucide draws them.
 *
 * UI-009 adds the two pressed variants for the post card, so a pressed like or
 * repost is told apart by shape and not by colour alone (`accessibility.md`):
 * `HeartFilledIcon`, Lucide's heart path filled with currentColor, and
 * `Repeat2FilledIcon`, Lucide's repeat-2 paths drawn heavier than the default
 * stroke of 2. Both keep the shared frame (aria-hidden, currentColor only).
 *
 * UI-010 adds three for the stats and compose redesign, copied from Lucide like
 * the others: `circle-plus` (the floating new-post button), `paperclip` (attach)
 * and `circle-x` (clear). Same frame, same `size` and `className` props.
 *
 * FRONTEND-035 adds lucide `log-out` for Sign out, the nav's last item:
 * `LogOutIcon`, copied the same way from the same commit and under the same
 * licence, its three paths pinned below as Lucide draws them.
 *
 * FRONTEND-058 deletes lucide `user` (`UserIcon`), which nothing rendered:
 * twelve of the thirteen of `components-shared.md` §3 remain, nineteen Lucide
 * icons in all, plus the two pressed variants.
 *
 * FRONTEND-065 adds lucide `trophy` for the Rankings nav item (ADR 0040 item
 * 15): `TrophyIcon`, copied from the same commit under the same licence, its
 * six paths pinned below as Lucide draws them: twenty Lucide icons in all.
 *
 * ADR 0059 adds lucide `info` for the Fanwire Rating's "i".
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { render } from "@testing-library/react";
import type { ComponentType } from "react";
import { describe, expect, it } from "vitest";

import {
  BellIcon,
  CalendarIcon,
  ChartColumnIcon,
  ChevronDownIcon,
  CircleAlertIcon,
  CircleCheckIcon,
  CirclePlusIcon,
  CircleXIcon,
  HeartFilledIcon,
  HeartIcon,
  HouseIcon,
  ImageIcon,
  InfoIcon,
  LogOutIcon,
  MessageCircleIcon,
  PaperclipIcon,
  Repeat2FilledIcon,
  Repeat2Icon,
  SearchIcon,
  SquarePenIcon,
  TrophyIcon,
  XIcon,
} from "./index";
import type { IconProps } from "./index";

/** Lucide name → component: twelve of components-shared.md §3 (user deleted, FRONTEND-058), plus chart-column (FRONTEND-009) and the later additions. */
const ICONS: [string, ComponentType][] = [
  ["house", HouseIcon],
  ["search", SearchIcon],
  ["square-pen", SquarePenIcon],
  ["bell", BellIcon],
  ["heart", HeartIcon],
  ["message-circle", MessageCircleIcon],
  ["repeat-2", Repeat2Icon],
  ["chevron-down", ChevronDownIcon],
  ["x", XIcon],
  ["image", ImageIcon],
  ["circle-alert", CircleAlertIcon],
  ["circle-check", CircleCheckIcon],
  ["chart-column", ChartColumnIcon],
  ["heart (filled, UI-009)", HeartFilledIcon],
  ["repeat-2 (heavier, UI-009)", Repeat2FilledIcon],
  ["circle-plus (UI-010)", CirclePlusIcon],
  ["paperclip (UI-010)", PaperclipIcon],
  ["circle-x (UI-010)", CircleXIcon],
  ["log-out (FRONTEND-035)", LogOutIcon],
  ["calendar (FRONTEND-044)", CalendarIcon],
  ["trophy (FRONTEND-065)", TrophyIcon],
  ["info (ADR 0059)", InfoIcon],
];

const SHAPES = "path, circle, line, rect, polyline, polygon, ellipse";

describe.each(ICONS)("icon %s", (_name, Icon) => {
  it('renders one <svg aria-hidden="true">', () => {
    const { container } = render(<Icon />);

    const svgs = container.querySelectorAll("svg");
    expect(svgs).toHaveLength(1);
    expect(container.firstElementChild).toBe(svgs[0]);
    expect(svgs[0]).toHaveAttribute("aria-hidden", "true");
  });

  it("is drawn with currentColor and no other colour", () => {
    const { container } = render(<Icon />);

    const svg = container.querySelector("svg") as SVGSVGElement;
    expect(svg).toHaveAttribute("stroke", "currentColor");
    expect(svg.querySelectorAll(SHAPES).length).toBeGreaterThan(0);

    for (const element of [svg, ...svg.querySelectorAll("*")]) {
      for (const attribute of ["stroke", "fill", "color"]) {
        const value = element.getAttribute(attribute);
        if (value !== null) {
          expect(
            ["currentColor", "none"],
            `${element.tagName} ${attribute}="${value}"`,
          ).toContain(value);
        }
      }
    }
  });
});

describe("the retired sharing and user icons", () => {
  it("are absent and the icon count in the index header is current", () => {
    const index = readFileSync(join(findSrcDirForIcons(), "index.tsx"), "utf8");
    const removedExport = ["Link", "Icon"].join("");

    expect(index).not.toContain(removedExport);
    // FRONTEND-058 deletes user: nineteen; FRONTEND-065 adds trophy: twenty.
    expect(index).not.toContain(["User", "Icon"].join(""));
    expect(index).not.toContain(["lucide:", "user"].join(" "));
    expect(index).toContain("twenty-one Lucide icons in all");
    expect(index).not.toContain("nineteen Lucide icons in all");
  });
});

describe.each([
  ["circle-plus", CirclePlusIcon],
  ["paperclip", PaperclipIcon],
  ["circle-x", CircleXIcon],
  ["log-out", LogOutIcon],
  ["trophy", TrophyIcon],
] as [string, ComponentType<IconProps>][])(
  "%s (UI-010, FRONTEND-032, FRONTEND-035, FRONTEND-065)",
  (_name, Icon) => {
    it("is 20 px by default, like the others", () => {
      const { container } = render(<Icon />);

      const svg = container.querySelector("svg") as SVGSVGElement;
      expect(svg).toHaveAttribute("width", "20");
      expect(svg).toHaveAttribute("height", "20");
      expect(svg).toHaveAttribute("viewBox", "0 0 24 24");
    });

    it("takes size and className", () => {
      const { container } = render(<Icon size={24} className="lead" />);

      const svg = container.querySelector("svg") as SVGSVGElement;
      expect(svg).toHaveAttribute("width", "24");
      expect(svg).toHaveAttribute("height", "24");
      expect(svg).toHaveClass("lead");
    });
  },
);

describe("chart-column (FRONTEND-009)", () => {
  it("draws Lucide's four paths: the axes, then three bars", () => {
    const { container } = render(<ChartColumnIcon />);

    const paths = [...container.querySelectorAll("svg > *")].map(
      (shape) => `${shape.localName} ${shape.getAttribute("d") ?? ""}`,
    );
    expect(paths).toEqual([
      "path M3 3v16a2 2 0 0 0 2 2h16",
      "path M18 17V9",
      "path M13 17V5",
      "path M8 17v-3",
    ]);
  });
});

describe("log-out (FRONTEND-035)", () => {
  it("draws Lucide's three paths, unchanged", () => {
    const { container } = render(<LogOutIcon />);

    const paths = [...container.querySelectorAll("svg > *")].map(
      (shape) => `${shape.localName} ${shape.getAttribute("d") ?? ""}`,
    );
    // icons/log-out.svg at the commit the index's header names.
    expect(paths).toEqual([
      "path m16 17 5-5-5-5",
      "path M21 12H9",
      "path M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4",
    ]);
  });

  it("is documented in the index's header with the others", () => {
    const index = readFileSync(join(findSrcDirForIcons(), "index.tsx"), "utf8");

    expect(index).toMatch(/lucide: log-out(?![\w-])/);
  });
});

describe("trophy (FRONTEND-065)", () => {
  it("draws Lucide's six paths, unchanged", () => {
    const { container } = render(<TrophyIcon />);

    const paths = [...container.querySelectorAll("svg > *")].map(
      (shape) => `${shape.localName} ${shape.getAttribute("d") ?? ""}`,
    );
    // icons/trophy.svg at the commit the index's header names.
    expect(paths).toEqual([
      "path M10 14.66V17a1 1 0 0 1-1 1 2 2 0 0 0-2 2v2",
      "path M14 14.66V17a1 1 0 0 0 1 1 2 2 0 0 1 2 2v2",
      "path M17.916 10H19.5A2.5 2.5 0 0 0 22 7.5V5a1 1 0 0 0-1-1h-3",
      "path M4 22h16",
      "path M6 9a6 6 0 0 0 12 0V3a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1z",
      "path M6.084 10H4.5A2.5 2.5 0 0 1 2 7.5V5a1 1 0 0 1 1-1h3",
    ]);
  });

  it("is documented in the index's header with the others", () => {
    const index = readFileSync(join(findSrcDirForIcons(), "index.tsx"), "utf8");

    expect(index).toMatch(/lucide: trophy(?![\w-])/);
  });
});

function findSrcDirForIcons(): string {
  for (const candidate of [
    join(process.cwd(), "src", "components", "ui", "icons"),
    join(process.cwd(), "frontend", "src", "components", "ui", "icons"),
  ]) {
    if (existsSync(candidate)) return candidate;
  }
  throw new Error(`cannot locate the icons folder from ${process.cwd()}`);
}

/** Each child shape as `<name> <d>`, the way the chart-column test reads them. */
function shapesOf(Component: ComponentType): string[] {
  const { container } = render(<Component />);
  return [...container.querySelectorAll("svg > *, svg > g > *")]
    .filter((shape) => shape.localName !== "g")
    .map((shape) => `${shape.localName} ${shape.getAttribute("d") ?? ""}`);
}

/** Every stroke-width the icon sets, on the svg and on any shape or group in it. */
function strokeWidthsOf(Component: ComponentType): number[] {
  const { container } = render(<Component />);
  const svg = container.querySelector("svg") as SVGSVGElement;
  return [svg, ...svg.querySelectorAll("*")]
    .map((element) => element.getAttribute("stroke-width"))
    .filter((value): value is string => value !== null)
    .map(Number);
}

describe("heart, filled (UI-009)", () => {
  it("draws Lucide's heart path, unchanged", () => {
    expect(shapesOf(HeartFilledIcon)).toEqual(shapesOf(HeartIcon));
  });

  it("fills the heart with currentColor", () => {
    const { container } = render(<HeartFilledIcon />);

    expect(container.querySelector('[fill="currentColor"]')).not.toBeNull();
  });

  it("is distinguishable from the outline heart, which fills nothing", () => {
    const { container } = render(<HeartIcon />);

    expect(container.querySelector('[fill="currentColor"]')).toBeNull();
  });
});

describe("repeat-2, heavier (UI-009)", () => {
  it("draws Lucide's repeat-2 paths, unchanged", () => {
    expect(shapesOf(Repeat2FilledIcon)).toEqual(shapesOf(Repeat2Icon));
  });

  it("draws with a heavier stroke than the outline's 2", () => {
    expect(Math.max(...strokeWidthsOf(Repeat2Icon))).toBe(2);
    expect(
      Math.max(...strokeWidthsOf(Repeat2FilledIcon)),
    ).toBeGreaterThanOrEqual(3);
  });
});

describe("icons/LICENSE", () => {
  function findSrcDir(): string {
    for (const candidate of [
      join(process.cwd(), "src"),
      join(process.cwd(), "frontend", "src"),
    ]) {
      if (existsSync(candidate)) return candidate;
    }
    throw new Error(`cannot locate frontend/src from ${process.cwd()}`);
  }

  const LICENSE = join(findSrcDir(), "components", "ui", "icons", "LICENSE");

  it("exists beside the copied icons", () => {
    expect(existsSync(LICENSE), `${LICENSE} must carry Lucide's licence`).toBe(
      true,
    );
  });

  it("is Lucide's ISC licence", () => {
    const text = readFileSync(LICENSE, "utf8").replace(/\s+/g, " ");

    expect(text).toContain("ISC License");
    expect(text).toContain("Copyright (c)");
    // "Lucide Contributors" before Lucide's 2026-03-20 licence update, "Lucide Icons and Contributors" since.
    expect(text).toMatch(/Lucide (Icons and )?Contributors/);
    expect(text).toContain(
      "Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all copies.",
    );
    expect(text).toContain('THE SOFTWARE IS PROVIDED "AS IS"');
  });
});
