const { chromium } = require(
  process.env.PLAYWRIGHT || "../../moist-research/node_modules/playwright",
);
const assert = require("node:assert/strict");
const base = process.env.URL || "http://127.0.0.1:8765";
const rid = process.argv[2];
const first = "/runs/" + rid + "/";
const second = "/runs/bs02-20261231/";
const captures = ".work/";
async function fonts(page) {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("DOM.enable");
  await cdp.send("CSS.enable");
  const { root } = await cdp.send("DOM.getDocument");
  for (const [selector, family] of [
    ["h1", /Vault/i],
    ["p", /Atkinson/i],
    ["small", /Berkeley/i],
  ]) {
    const { nodeId } = await cdp.send("DOM.querySelector", {
      nodeId: root.nodeId,
      selector,
    });
    const { fonts } = await cdp.send("CSS.getPlatformFontsForNode", { nodeId });
    assert(
      fonts.some((f) => f.isCustomFont && family.test(f.familyName)),
      JSON.stringify(fonts),
    );
  }
  await cdp.detach();
}
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
  });
  const errors = [];
  try {
    const context = await browser.newContext();
    context.on("page", (p) => {
      p.on("pageerror", (err) => errors.push(err.message));
      p.on("response", (r) => {
        if (r.status() >= 400) errors.push(r.url());
      });
    });
    const page = await context.newPage();
    const visit = async (path) => {
      const r = await page.goto(base + path);
      assert.equal(r.status(), 200, path);
      await page.evaluate(() => document.fonts.ready);
      assert.equal(await page.locator("h1").count(), 1);
      assert.equal(
        await page.locator("link[rel=canonical]").getAttribute("href"),
        "https://bloodsport.getmoist.dev" + path,
      );
    };
    const fits = async (p) =>
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        p.url() + JSON.stringify(p.viewportSize()),
      );
    for (const colorScheme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme });
      for (const width of [
        1440, 320, 390, 768, 1024, 1280, 1536, 1920, 2048, 2560,
      ]) {
        await page.setViewportSize({ width, height: 900 });
        await visit("/");
        assert.equal(
          await page.locator("html").getAttribute("data-theme"),
          colorScheme,
        );
        await fonts(page);
        await fits(page);
        assert.equal(await page.locator(".art img:visible").count(), 1);
        assert.equal(
          await page
            .locator(".art img:visible")
            .evaluate((i) => i.naturalWidth),
          480,
        );
        assert.equal(await page.locator(".bout").count(), 5);
        if ([1440, 390, 320].includes(width))
          await page.screenshot({
            path: captures + colorScheme + "-" + width + ".png",
            fullPage: true,
          });
        for (const path of [
          "/runs/deadline/",
          "/runs/discovery/",
          "/runs/band/",
          "/suite/",
          "/runs/",
          "/tools/",
          "/methodology/",
          first,
          second,
          first + "cases/P01/",
          second + "cases/P04/",
        ]) {
          await visit(path);
          await fits(page);
        }
      }
    }
    await page.setViewportSize({ width: 720, height: 450 });
    await visit("/");
    await page.keyboard.press("Tab");
    assert(
      await page.evaluate(() =>
        document.activeElement.matches("a:focus-visible"),
      ),
    );
    await page.locator("nav a").first().hover();
    assert.equal(
      await page
        .locator("nav a")
        .first()
        .evaluate((a) => getComputedStyle(a).color),
      "rgb(254, 128, 25)",
    );
    await page.click("#theme");
    await page.click('nav a[href="/runs/"]');
    assert.equal(
      await page.locator("html").getAttribute("data-theme"),
      "light",
    );
    assert.equal(await page.locator("nav [aria-current]").innerText(), "Runs");
    await page.goBack();
    await page.reload();
    assert.equal(
      await page.locator("html").getAttribute("data-theme"),
      "light",
    );
    await page.evaluate(
      () => (document.documentElement.style.fontSize = "200%"),
    );
    await fits(page);
    const blocked = await browser.newPage({
      colorScheme: "dark",
      viewport: { width: 320, height: 700 },
    });
    await blocked.addInitScript(() =>
      Object.defineProperty(window, "localStorage", {
        get() {
          throw Error("blocked");
        },
      }),
    );
    await blocked.route("**/*.woff2", (r) => r.abort());
    await blocked.goto(base + "/");
    await blocked.click("#theme");
    assert.equal(
      await blocked.locator("html").getAttribute("data-theme"),
      "light",
    );
    await fits(blocked);
    const seen = new Set(),
      titles = new Set(),
      queue = ["/"];
    const plain = await browser.newPage({
      javaScriptEnabled: false,
      colorScheme: "dark",
      viewport: { width: 320, height: 700 },
    });
    while (queue.length) {
      const path = queue.pop();
      if (seen.has(path)) continue;
      seen.add(path);
      if (!path.endsWith("/")) {
        assert.equal(
          (await plain.request.get(base + path)).status(),
          200,
          path,
        );
        continue;
      }
      assert.equal((await plain.goto(base + path)).status(), 200, path);
      await fits(plain);
      assert(!titles.has(await plain.title()), path);
      titles.add(await plain.title());
      assert(!(await plain.locator("#theme").isVisible()));
      if (path === "/") assert(await plain.locator(".night").isVisible());
      queue.push(
        ...(await plain
          .locator('a[href^="/"]')
          .evaluateAll((as) => as.map((a) => a.getAttribute("href")))),
      );
    }
    assert.equal(titles.size, 26);
    assert.equal(
      (await plain.request.get(base + "/unknown-route/")).status(),
      404,
    );
    assert.deepEqual(errors, []);
    console.log(
      seen.size,
      "routes and downloads,",
      titles.size,
      "documents, both themes, fonts, mobile, keyboard and no-script checks passed",
    );
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
