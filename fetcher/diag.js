import { chromium } from "playwright-core";

const url = process.argv[2];
if (!url) {
  console.error("usage: node diag.js <url>");
  process.exit(1);
}

const browser = await chromium.connectOverCDP("http://127.0.0.1:9222");
const context = browser.contexts()[0];
const page = await context.newPage();

try {
  await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 });
  await page.waitForTimeout(6000);
  console.log("title:", await page.title());
  console.log("url:", page.url());
  console.log("body:", (await page.evaluate(() => document.body.innerText)).slice(0, 2500));
  console.log(
    "prices:",
    await page.evaluate(() =>
      [...document.querySelectorAll('[class*="priceBlockPrice"], [data-widget="webPrice"], [data-marker="item-view/item-price"]')]
        .slice(0, 8)
        .map((element) => ({
          tag: element.tagName,
          cls: element.className,
          text: (element.innerText || "").slice(0, 160),
        })),
    ),
  );
  await page.screenshot({ path: `diag-${Date.now()}.png` });
} finally {
  await page.close().catch(() => {});
}
process.exit(0);
