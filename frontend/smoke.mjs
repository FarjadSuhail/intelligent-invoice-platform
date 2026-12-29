import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
import { chromium } from "playwright-core";
import { preview } from "vite";

const server = await preview({
  preview: { host: "127.0.0.1", port: 4173, strictPort: true },
});
let browser;
try {
  browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || "chrome",
    headless: true,
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1010 },
  });
  const click = (name) =>
    page.getByRole("button", { name, exact: typeof name === "string" }).click();
  const see = (text) =>
    page.getByText(text, { exact: true }).first().waitFor({ timeout: 185000 });
  const fits = async () =>
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  await page.goto("http://127.0.0.1:4173/");
  await see("RE-2026-042");
  await fits();
  await mkdir("../docs/screenshots", { recursive: true });
  await page.screenshot({
    path: "../docs/screenshots/workspace.png",
    fullPage: true,
  });
  const download = page.waitForEvent("download");
  await click("Export JSON");
  assert.equal(
    JSON.parse(await readFile(await (await download).path(), "utf8")).result
      .invoice.gross_amount,
    "1190.00",
  );
  await click(/Financial discrepancy/);
  await see("1250.00");
  await see("Human review required");
  assert.match(await page.locator(".issue").innerText(), /60.00/);
  await page.setViewportSize({ width: 390, height: 844 });
  await click(/Missing information/);
  await see("INV-2026-031");
  assert.equal(await page.locator("em").count(), 2);
  await fits();
  await page.screenshot({
    path: "../docs/screenshots/mobile.png",
    fullPage: true,
  });
  assert.equal(await page.locator("input[type=file]").count(), 0);
  assert.equal(await page.getByText(/Live AI|Document input/).count(), 0);
  assert.equal(await page.locator(".sample").count(), 3);
  console.log(
    "Sample selection, export, review, missing fields and both layouts passed",
  );
} finally {
  await browser?.close();

  server.httpServer.close();
}
