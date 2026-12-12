const { execFileSync } = require("node:child_process");
const { mkdtempSync, rmSync, writeFileSync } = require("node:fs");
const { join } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium, webkit } = require("playwright-core");

async function test() {
  const engine = process.argv[2] ?? "chrome";
  if (!["chrome", "webkit"].includes(engine)) throw new Error("Expected chrome or webkit");
  const dir = mkdtempSync(join(__dirname, "fixture-"));
  try {
    const file = join(dir, "report.html");
    writeFileSync(file, execFileSync("python3", [join(__dirname, "prepare.py")], {
      maxBuffer: 8 * 1024 * 1024,
    }));
    const browser = engine === "webkit"
      ? await webkit.launch({ headless: true })
      : await chromium.launch({
          executablePath: process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
          headless: true,
        });
    try {
      console.log(engine, browser.version());
      const page = await browser.newPage({ offline: true });
      page.on("pageerror", error => console.error(error.message));
      await page.goto(pathToFileURL(file).href);
      await page.waitForFunction(() => /\n(PASS|FAIL)/.test(output.textContent));
      const report = await page.evaluate(() => output.textContent);
      console.log(report);
      if (!report.endsWith("\nPASS")) throw new Error("Parity failed");

      // Corrupt only the in-memory fixture, then prove the check catches it.
      const result = await page.evaluate(async () => {
        const context = await openPage("archives", "native");
        downloads(context, "archives");
        context.one("a[download]").setAttribute("href", "systems/wrong.7z");
        try {
          downloads(context, "archives");
        } catch (error) {
          return error.message;
        }
      });
      if (result !== "download 0") throw new Error("Negative control failed");
      console.log("PASS rejected wrong archive URL");
    } finally {
      await browser.close();
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

test().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
