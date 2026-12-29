import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
import { chromium } from "playwright-core";
import { createServer, preview } from "vite";

const server = await preview({
  preview: { host: "127.0.0.1", port: 4173, strictPort: true },
});
let browser, dev;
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
  await click("Live AI");
  await see("Live uploads unavailable");
  console.log(
    "Production demo, export, review, missing values, responsive layout and disabled live mode passed",
  );
  if (process.env.TEST_LOCAL === "1") {
    process.env.VITE_API_URL = "http://127.0.0.1:18713";
    process.env.VITE_HOSTED = "false";
    dev = await createServer({
      server: { host: "127.0.0.1", port: 5173, strictPort: true },
    });
    await dev.listen();
    await page.goto("http://127.0.0.1:5173/");
    await see("RE-2026-042");
    await click("Live AI");
    await page
      .locator("input")
      .setInputFiles({
        name: "invalid.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("x"),
      });
    await see("Choose a PDF file.");
    await page.locator("input").setInputFiles("public/samples/a.pdf");
    await click("Process invoice");
    await page.locator(".animate-spin").first().waitFor();
    await see("RE-2026-042");
    await see("No validation issues detected");
    console.log("Live PDF via FastAPI and local model passed");
    await page.route("**/invoices/process", (route) =>
      route.fulfill({
        status: 429,
        headers: { "access-control-allow-origin": "*" },
        body: "{}",
      }),
    );
    await click(/Missing information/);
    await click("Process invoice");
    await see("Request limit or provider quota reached. Please try later.");
    await click("Explore recorded samples");
    await see("INV-2026-031");
    console.log(
      "Simulated quota failure and explicit return to recorded samples passed",
    );
  }
} finally {
  await browser?.close();
  await dev?.close();
  server.httpServer.close();
}
