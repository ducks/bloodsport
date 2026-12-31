const { chromium } = require(
  process.env.PLAYWRIGHT || "../../moist-research/node_modules/playwright",
);
const assert = require("node:assert/strict");
const fs = require("node:fs");
const base = process.env.URL || "http://127.0.0.1:8765";
const rid = process.argv[2];
const run = "/bloodsport/runs/" + rid + "/";
const summary = JSON.parse(
  fs.readFileSync("dist/bloodsport/" + rid + "/summary.json"),
);
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
  });
  try {
    for (const width of [375, 1440]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("response", (r) => {
        if (r.status() >= 400) errors.push(r.url());
      });
      for (const route of [
        "/bloodsport/",
        run,
        ...(rid === "bs01-20261231" ? ["/bloodsport/runs/bs02-20261231/"] : []),
        "/bloodsport/tools/",
        "/bloodsport/methodology/",
        ...Array.from(
          { length: 12 },
          (_, i) => run + "cases/P" + String(i + 1).padStart(2, "0") + "/",
        ),
      ]) {
        const response = await page.goto(base + route);
        assert.equal(response.status(), 200);
        await page.evaluate(() => document.fonts.ready);
        assert.equal(
          await page.locator("html").getAttribute("data-theme"),
          "dark",
        );
        assert.equal(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          true,
          route,
        );
        if (route === "/bloodsport/") {
          for (const n of summary.order)
            assert(
              (await page.innerText("body")).includes(
                summary.A[n].verified + " / 12 passed",
              ),
            );
          const cdp = await page.context().newCDPSession(page);
          await cdp.send("DOM.enable");
          await cdp.send("CSS.enable");
          const { root } = await cdp.send("DOM.getDocument");
          for (const [selector, match] of [
            ["h1", /vault/i],
            ["p", /atkinson/i],
            ["code", /berkeley/i],
          ]) {
            const { nodeId } = await cdp.send("DOM.querySelector", {
              nodeId: root.nodeId,
              selector,
            });
            const { fonts } = await cdp.send("CSS.getPlatformFontsForNode", {
              nodeId,
            });
            assert(
              fonts.some((f) => f.isCustomFont && match.test(f.familyName)),
              JSON.stringify(fonts),
            );
          }
          await page.keyboard.press("Tab");
          assert(
            await page.evaluate(() =>
              document.activeElement.matches("a:focus-visible"),
            ),
          );
          await page.screenshot({ path: ".work/preview-" + width + ".png" });
        }
        await page.click("#theme");
        assert.equal(
          await page.locator("html").getAttribute("data-theme"),
          "light",
        );
        if (route === run) {
          await page.reload();
          assert.equal(
            await page.locator("html").getAttribute("data-theme"),
            "light",
          );
          await page.screenshot({ path: ".work/results-" + width + ".png" });
        }
        await page.click("#theme");
      }
      assert.deepEqual(errors, []);
      await page.close();
    }
    const page = await browser.newPage({ javaScriptEnabled: false });
    const seen = new Set(),
      queue = ["/bloodsport/"];
    while (queue.length) {
      const url = queue.pop();
      if (seen.has(url)) continue;
      seen.add(url);
      if (url.startsWith("/bloodsport/") && url.endsWith("/")) {
        assert.equal((await page.goto(base + url)).status(), 200);
        assert((await page.innerText("main")).length > 100);
        const urls = await page
          .locator("a")
          .evaluateAll((links) => links.map((a) => a.getAttribute("href")));
        queue.push(...urls.filter((u) => u.startsWith("/")));
      } else assert.equal((await page.request.get(base + url)).status(), 200);
    }
    assert(seen.size >= 29);
    console.log(
      "Checked",
      seen.size,
      "internal routes and downloads, both themes, actual fonts, keyboard, no-script and mobile",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
