import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { extractPrice } from "./sources.js";

const here = fileURLToPath(new URL(".", import.meta.url));
const configPath = process.env.DEALS_CONFIG || `${here}../config.json`;

const fileConfig = fs.existsSync(configPath)
  ? JSON.parse(fs.readFileSync(configPath, "utf8").replace(/^\uFEFF/, ""))
  : {};

const config = {
  apiUrl: process.env.DEALS_API_URL || fileConfig.apiUrl || "http://192.168.0.52:8096",
  apiKey: process.env.DEALS_API_KEY || fileConfig.apiKey || "",
  cdpUrl: process.env.DEALS_CDP_URL || fileConfig.cdpUrl || "http://127.0.0.1:9222",
  limit: Number(process.env.DEALS_LIMIT || fileConfig.limit || 10),
  delayMinMs: Number(process.env.DEALS_DELAY_MIN_MS || fileConfig.delayMinMs || 3000),
  delayMaxMs: Number(process.env.DEALS_DELAY_MAX_MS || fileConfig.delayMaxMs || 8000),
};

const CHROME_CLOSED =
  "CHROME_CLOSED: браузер Chrome закрыт во время проверки. Прогон прерван, следующие товары не проверены.";
const TAB_CLOSED =
  "TAB_CLOSED: вкладка проверки закрыта. Прогон прерван, следующие товары не проверены.";

class BrowserClosedError extends Error {}
class TabClosedError extends Error {}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function isBrowserClosedError(error) {
  const text = String(error?.message || error || "");
  return /Target page, context or browser has been closed|Target closed|Browser has been closed|browser has disconnected|Protocol error.*closed|Session closed|Connection closed/i.test(
    text,
  );
}

async function api(path, options = {}) {
  const response = await fetch(`${config.apiUrl}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": config.apiKey,
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${response.status} ${text.slice(0, 300)}`);
  }
  return response.json();
}

async function setStatus(
  state,
  currentProduct = null,
  message = null,
  actionUrl = null,
) {
  try {
    await api("/api/agent/status", {
      method: "POST",
      body: JSON.stringify({
        state,
        current_product: currentProduct,
        message,
        action_url: actionUrl,
      }),
    });
  } catch (error) {
    console.error(`status update failed: ${error.message}`);
  }
}

function isBlockedPage(text) {
  return /Подтвердите, что запросы|Вы не робот|Доступ ограничен|Похоже, нет соединения|необычный трафик|включите VPN|access denied|captcha/i.test(
    text,
  );
}

async function main() {
  console.log(
    `deals-fetcher start api=${config.apiUrl} cdp=${config.cdpUrl} limit=${config.limit}`,
  );

  const due = await api(`/api/due?limit=${config.limit}`);
  if (!due.length) {
    console.log("nothing due");
    await setStatus("idle", null, "Нет товаров к проверке");
    return;
  }

  let run = null;
  let checked = 0;
  let errors = 0;
  let lastError = null;
  let lastActionUrl = null;
  let currentProduct = null;
  let fatalError = null;
  let browser = null;
  let page = null;
  let browserClosed = false;
  let pageClosed = false;
  let closingPage = false;

  try {
    run = await api("/api/runs/start", { method: "POST", body: "{}" });

    try {
      browser = await chromium.connectOverCDP(config.cdpUrl, { timeout: 15000 });
    } catch (error) {
      if (/ECONNREFUSED|connect|timeout/i.test(String(error.message))) {
        throw new Error(
          `CHROME_CLOSED: не удалось подключиться к Chrome по ${config.cdpUrl}. ` +
            "Запусти scripts\\run-fetcher.ps1 — он поднимет Chrome автоматически.",
        );
      }
      throw error;
    }

    const context = browser.contexts()[0];
    if (!context) {
      throw new Error(
        "CHROME_CLOSED: Chrome подключён, но в нём нет контекста. Закрой лишние окна и повтори проверку.",
      );
    }

    browser.on("disconnected", () => {
      browserClosed = true;
      console.error("Chrome disconnected during run");
    });
    context.on("close", () => {
      browserClosed = true;
      console.error("Chrome context closed during run");
    });

    page = await context.newPage();
    page.on("close", () => {
      if (!closingPage) {
        pageClosed = true;
        console.error("Deals page closed during run");
      }
    });

    const heartbeat = setInterval(() => {
      setStatus("working", currentProduct, null, null).catch(() => {});
    }, 15000);

    try {
      for (const product of due) {
        if (browserClosed) throw new BrowserClosedError(CHROME_CLOSED);
        if (pageClosed) throw new TabClosedError(TAB_CLOSED);

        currentProduct = product.name;
        await setStatus("working", currentProduct, `Проверяю ${product.source}`);
        console.log(`checking ${product.name} (${product.source}) ${product.url}`);

        try {
          await page.goto(product.url, {
            waitUntil: "domcontentloaded",
            timeout: 45000,
          });
          await page.waitForTimeout(6000);

          let result = await page.evaluate(extractPrice, product.source);
          if (!result?.price) {
            await page.evaluate(() => window.scrollTo(0, 600));
            await page.waitForTimeout(1500);
            result = await page.evaluate(extractPrice, product.source);
          }

          const body = await page.evaluate(() =>
            (document.body.innerText || "").slice(0, 5000),
          );

          if (!result?.price) {
            if (isBlockedPage(body)) throw new Error("ANTIBOT: капча или блок");
            console.error(
              `no price; url=${page.url()} title=${await page.title()} body=${body
                .replace(/\s+/g, " ")
                .slice(0, 700)}`,
            );
            throw new Error("PRICE_NOT_FOUND");
          }

          await api("/api/prices", {
            method: "POST",
            body: JSON.stringify({
              product_id: product.id,
              price: result.price,
              currency: result.currency || "RUB",
              seller: result.seller || null,
              url: product.url,
              raw: JSON.stringify(result),
            }),
          });

          checked += 1;
          console.log(
            `OK ${product.name}: ${result.price} RUB via ${result.via || "?"}`,
          );
        } catch (error) {
          errors += 1;
          const tabClosed = pageClosed && !browserClosed;
          const closed =
            !tabClosed && (browserClosed || isBrowserClosedError(error));
          if (closed) {
            lastError = CHROME_CLOSED;
          } else if (tabClosed) {
            lastError = TAB_CLOSED;
          } else {
            lastError = `${product.name}: ${error.message}`;
          }
          if (page && !page.isClosed()) {
            lastActionUrl = page.url();
          }
          console.error(`FAIL ${lastError}`);

          if (closed || tabClosed) {
            await setStatus("error", product.name, lastError, null);
            break;
          }
          if (/ANTIBOT/i.test(error.message)) {
            await setStatus("error", product.name, lastError, lastActionUrl);
            break;
          }
        }

        if (browserClosed || pageClosed) break;

        const delay =
          config.delayMinMs +
          Math.random() * Math.max(0, config.delayMaxMs - config.delayMinMs);
        await sleep(delay);
      }
    } finally {
      clearInterval(heartbeat);
    }
  } catch (error) {
    fatalError = error;
    errors += 1;
    if (error instanceof BrowserClosedError || isBrowserClosedError(error)) {
      lastError = CHROME_CLOSED;
    } else if (error instanceof TabClosedError) {
      lastError = TAB_CLOSED;
    } else {
      lastError = error.message;
    }
    console.error(`FATAL ${lastError}`);
  } finally {
    closingPage = true;
    if (page && !page.isClosed()) {
      await page.close().catch(() => {});
    }
    // The browser belongs to the user: connectOverCDP must never close it.
  }

  if (run) {
    try {
      await api(`/api/runs/${run.run_id}/finish`, {
        method: "POST",
        body: JSON.stringify({
          checked,
          errors,
          status: errors ? "failed" : "finished",
          message: lastError,
        }),
      });
    } catch (error) {
      console.error(`run finish failed: ${error.message}`);
    }
  }

  await setStatus(
    errors ? "error" : "idle",
    null,
    lastError || `Проверено ${checked}, ошибок ${errors}`,
    errors && lastActionUrl ? lastActionUrl : null,
  );
  console.log(`DONE checked=${checked} errors=${errors}`);
  process.exit(fatalError ? 1 : errors ? 2 : 0);
}

main().catch(async (error) => {
  console.error(`FATAL ${error.stack || error.message}`);
  await setStatus("error", null, error.message);
  process.exit(1);
});
