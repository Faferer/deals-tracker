export function detectSource(url) {
  const host = new URL(url).hostname.toLowerCase();
  if (host.includes("ozon.ru")) return "ozon";
  if (host.includes("wildberries.ru")) return "wildberries";
  if (host.includes("market.yandex.ru")) return "yandex";
  if (host.includes("avito.ru")) return "avito";
  if (host.includes("aliexpress.ru")) return "aliexpress";
  if (host.includes("dns-shop.ru")) return "dns";
  if (host.includes("kns.ru")) return "kns";
  if (host.includes("citilink.ru")) return "citilink";
  if (host.includes("compday.ru")) return "compday";
  return host;
}

export function extractPrice(source) {
  const clean = (value) =>
    String(value == null ? "" : value)
      .replace(/\u00a0/g, " ")
      .replace(/\s+/g, " ")
      .trim();

  const toNumber = (value) => {
    if (value == null) return null;
    const text = clean(value);
    const beforeCurrency = text.split(/₽|руб\.?|RUB/i)[0] || text;
    const digits = beforeCurrency.replace(/[^\d.,]/g, "");
    const match = digits.match(/(\d{2,9})(?:[.,](\d{1,2}))?/);
    if (!match) return null;
    const number = Number(match[1] + (match[2] ? "." + match[2] : ""));
    if (!Number.isFinite(number) || number < 100) return null;
    return Math.round(number);
  };

  const sourceSelectors = {
    ozon: [
      '[data-widget="webPrice"]',
      '[data-widget="webSale"]',
      '[data-widget="webPrice"] span',
    ],
    wildberries: [
      '[class*="priceBlockPrice"]',
      '[class*="priceBlock"] ins',
      '[class*="priceBlock"]',
    ],
    yandex: ['[data-auto="price"]', '[data-auto="mainPrice"]', '[data-baobab-name="price"]'],
    avito: ['[data-marker="item-view/item-price"]', '[itemprop="price"]'],
    aliexpress: [
      '[class*="price--current"]',
      '[class*="product-price-current"]',
      '[class*="price-current"]',
    ],
    dns: ['[class*="product-buy__price"]', '[itemprop="price"]'],
    kns: ['[itemprop="price"]', '[class*="price"]'],
    citilink: ['[class*="ProductPrice"]', '[itemprop="price"]'],
    compday: ['[itemprop="price"]', '[class*="price"]'],
  };

  const readElement = (selector) => {
    const element = document.querySelector(selector);
    if (!element) return null;
    const raw =
      element.getAttribute("content") ||
      element.getAttribute("data-price") ||
      element.innerText ||
      element.textContent;
    const price = toNumber(raw);
    return price ? { price, currency: "RUB", seller: null, via: selector } : null;
  };

  // 1. Visible current price on the marketplace page. This is what the buyer
  //    actually pays (including account/card discounts), unlike JSON-LD list price.
  if (source === "ozon") {
    const bodyText = document.body.innerText || "";
    const bankPrice = bodyText.match(/([\d\s]{3,})\s*₽\s*С банками/i);
    if (bankPrice) {
      const price = toNumber(bankPrice[1]);
      if (price) {
        return { price, currency: "RUB", seller: null, via: "ozon-bank-text" };
      }
    }
  }

  for (const selector of sourceSelectors[source] || []) {
    const found = readElement(selector);
    if (found) return found;
  }

  // 2. Meta tags (often the current, not the crossed-out price).
  const meta = (selector) =>
    document.querySelector(selector)?.getAttribute("content") || null;
  const metaPrice =
    toNumber(meta('meta[property="product:price:amount"]')) ||
    toNumber(meta('meta[itemprop="price"]')) ||
    toNumber(meta('meta[property="og:price:amount"]'));
  if (metaPrice) {
    return {
      price: metaPrice,
      currency: meta('meta[property="product:price:currency"]') || "RUB",
      seller: null,
      via: "meta",
    };
  }

  // 3. JSON-LD. Reliable for normal shops, but often contains list price on
  //    marketplaces, so it goes after the visible price.
  const fromObject = (object) => {
    if (!object || typeof object !== "object") return null;
    const offers = Array.isArray(object.offers)
      ? object.offers
      : object.offers
        ? [object.offers]
        : [];
    for (const offer of offers) {
      const price = toNumber(offer.price ?? offer.lowPrice ?? offer.highPrice);
      if (price) {
        return {
          price,
          currency: offer.priceCurrency || "RUB",
          seller: offer.seller?.name || offer.seller || null,
          via: "jsonld",
        };
      }
    }
    return null;
  };

  for (const script of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      const parsed = JSON.parse(script.textContent || "null");
      const items = Array.isArray(parsed) ? parsed : [parsed];
      for (const item of items) {
        const found = fromObject(item);
        if (found) return found;
        if (Array.isArray(item?.["@graph"])) {
          for (const node of item["@graph"]) {
            const nested = fromObject(node);
            if (nested) return nested;
          }
        }
      }
    } catch {
      // ignore broken JSON-LD
    }
  }

  // 4. Generic fallbacks.
  for (const selector of ['[itemprop="price"]', '[class*="price"]']) {
    const found = readElement(selector);
    if (found) return found;
  }

  const body = document.body.innerText || "";
  const match = body.match(/(?:цена|стоимость)[^\d]{0,25}(\d[\d\s]{2,9})\s*₽/i);
  if (match) {
    const price = toNumber(match[1]);
    if (price) return { price, currency: "RUB", seller: null, via: "text" };
  }

  return null;
}
