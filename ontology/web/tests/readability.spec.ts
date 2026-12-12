import { expect, test } from "@playwright/test";
import type { Locator } from "@playwright/test";

function luminance(color: string) {
  const [r, g, b] = color.match(/[\d.]+/g)!.slice(0, 3).map(value => {
    const channel = Number(value) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(foreground: string, background: string) {
  const first = luminance(foreground);
  const second = luminance(background);
  return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
}

async function readableGraph(scope: Locator) {
  const labels = scope.locator(".react-flow__edge");
  await expect(labels).toHaveCount(2);
  const colors = await labels.evaluateAll(elements => elements.map(element => {
    const text = getComputedStyle(element.querySelector(".react-flow__edge-text")!);
    const background = getComputedStyle(element.querySelector(".react-flow__edge-textbg")!);
    return { foreground: text.fill, background: background.fill, opacity: background.fillOpacity };
  }));
  for (const label of colors) {
    expect(Number(label.opacity)).toBe(1);
    expect(contrast(label.foreground, label.background)).toBeGreaterThanOrEqual(4.5);
  }
  await expect(scope.locator(".react-flow")).toHaveCSS("color-scheme", "light");
  const controls = await scope.locator(".react-flow__controls button").evaluateAll(elements => elements.map(element => {
    const style = getComputedStyle(element);
    return { foreground: style.color, background: style.backgroundColor };
  }));
  for (const control of controls) {
    expect(contrast(control.foreground, control.background)).toBeGreaterThanOrEqual(3);
  }
}

test("keeps embedded and expanded graph labels readable under dark and light browser preferences", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  const diagram = page.getByRole("region", { name: "Read-only ontology diagram", exact: true });
  for (const colorScheme of ["dark", "light"] as const) {
    await page.emulateMedia({ colorScheme });
    await readableGraph(diagram);
    await page.getByRole("button", { name: "Expand map", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Relationship map", exact: true });
    await expect(dialog).toBeVisible();
    await readableGraph(dialog);
    await page.keyboard.press("Escape");
    await expect(dialog).not.toBeVisible();
  }
});

test("top-aligns mixed catalog fields with consistent control sizes and retains narrow-screen layout", async ({ page }) => {
  await page.setViewportSize({ width: 2000, height: 1100 });
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await page.getByRole("button", { name: "New ontology", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  const metadata = form.getByRole("group", { name: "Catalog metadata", exact: true });
  await expect(form.getByLabel("New ontology ID", { exact: true })).toBeVisible();
  const fields = await metadata.locator("input, select, textarea").evaluateAll(elements => elements.map(element => ({
    top: element.getBoundingClientRect().top,
    height: element.getBoundingClientRect().height,
    multiline: element.tagName === "TEXTAREA",
    fontSize: getComputedStyle(element).fontSize,
    fontWeight: getComputedStyle(element).fontWeight,
  })));
  expect(Math.max(...fields.map(field => field.top)) - Math.min(...fields.map(field => field.top))).toBeLessThan(1);
  const singleLine = fields.filter(field => !field.multiline);
  expect(Math.max(...singleLine.map(field => field.height)) - Math.min(...singleLine.map(field => field.height))).toBeLessThan(1);
  expect(new Set(fields.map(field => field.fontSize)).size).toBe(1);
  expect(new Set(fields.map(field => field.fontWeight)).size).toBe(1);
  await form.getByLabel("New ontology ID", { exact: true }).focus();
  await page.keyboard.press("Tab");
  await expect(form.getByLabel("New catalog version", { exact: true })).toBeFocused();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  const boxes = await metadata.locator("input, select, textarea").evaluateAll(elements =>
    elements.map(element => ({ top: element.getBoundingClientRect().top, bottom: element.getBoundingClientRect().bottom })));
  for (let index = 1; index < boxes.length; index++) {
    expect(boxes[index].top).toBeGreaterThan(boxes[index - 1].bottom);
  }
});
