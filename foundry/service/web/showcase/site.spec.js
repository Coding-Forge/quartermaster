import { expect, test } from "@playwright/test";

const pages = ["index.html", "architecture.html", "roadmap.html"];

for (const name of pages) {
  test(`${name} works under the project prefix with valid local links and assets`, async ({ page }) => {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const response = await page.goto(name);
    expect(response.status()).toBe(200);
    await expect(page.locator("main h1")).toHaveCount(1);
    await expect(page.locator('nav a[aria-current="page"]')).toHaveAttribute("href", name);
    await expect(page.locator("h1")).toHaveCSS("color", "rgb(238, 244, 243)");
    const links = await page.locator("[href], [src], [poster]").evaluateAll((nodes) =>
      nodes.flatMap((node) => ["href", "src", "poster"]
        .filter((attribute) => node.hasAttribute(attribute))
        .map((attribute) => new URL(node.getAttribute(attribute), document.baseURI).href)));
    for (const href of new Set(links)) {
      const url = new URL(href);
      if (url.origin !== new URL(page.url()).origin) continue;
      expect(url.pathname).toMatch(/^\/quartermaster\//);
      const result = await page.request.get(href);
      expect(result.status(), href).toBe(200);
      if (url.hash) {
        const target = await page.context().newPage();
        await target.goto(href);
        await expect(target.locator(url.hash)).toHaveCount(1);
        await target.close();
      }
    }
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
    expect(errors).toEqual([]);
  });
}

for (const width of [390, 1440]) {
  test(`showcase navigation and layout work at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1000 });
    for (const name of pages) {
      await page.goto(name);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
    }
    await page.getByRole("link", { name: "Overview", exact: true }).click();
    await expect(page).toHaveURL(/\/quartermaster\/index.html$/);
    await page.getByRole("link", { name: "Watch the walkthrough", exact: true }).click();
    await expect(page).toHaveURL(/#walkthrough$/);
    await expect(page.getByRole("heading", { name: "A question. An answer. The evidence." })).toBeInViewport();
    await page.screenshot({ path: testInfo.outputPath(`showcase-${width}.png`), fullPage: true });
  });
}

test("walkthrough plays and distinguishes confirmed deployed sign-in from recording fixtures", async ({ page }) => {
  await page.goto("index.html#walkthrough");
  await expect(page.locator("#walkthrough")).toContainText("simulated sign-in");
  await expect(page.locator("#walkthrough")).toContainText("Microsoft Entra ID Government sign-in has been confirmed in the deployed application.");
  await expect(page.locator("#walkthrough")).toContainText("predates the shared question box and mode selector");
  await expect(page.locator("#video-description")).toContainText("not live delegated Fabric access");
  const video = page.locator("video");
  await expect(video).toHaveAttribute("controls", "");
  const playback = await video.evaluate(async (element) => {
    element.muted = true;
    await element.play();
    await new Promise((resolve) => element.addEventListener("timeupdate", resolve, { once: true }));
    element.pause();
    return { duration: element.duration, time: element.currentTime, width: element.videoWidth };
  });
  expect(playback.duration).toBeGreaterThan(20);
  expect(playback.time).toBeGreaterThan(0);
  expect(playback.width).toBe(1440);
  await page.getByText("Read the walkthrough transcript", { exact: true }).click();
  await expect(page.getByText("Sign in with Microsoft Entra ID.", { exact: true })).toBeVisible();
});
