import assert from "node:assert/strict";
import test from "node:test";
import { extractPrice } from "../fetcher/sources.js";

function element(text) {
  return {
    getAttribute: () => null,
    innerText: text,
    textContent: text,
  };
}

function meta(value) {
  return {
    getAttribute: (name) => (name === "content" ? value : null),
    innerText: "",
    textContent: "",
  };
}

function makeDocument({ selectors = {}, text = "", jsonLd = [] } = {}) {
  return {
    body: { innerText: text },
    querySelector(selector) {
      return selectors[selector] || null;
    },
    querySelectorAll(selector) {
      if (selector.includes("application/ld+json")) {
        return jsonLd.map((item) => ({ textContent: JSON.stringify(item) }));
      }
      return [];
    },
  };
}

test("ozon visible bank price wins over other selectors", () => {
  globalThis.document = makeDocument({
    text: "Цена\n12 345 ₽ С банками",
    selectors: { '[data-widget="webPrice"]': element("19 999 ₽") },
  });
  const result = extractPrice("ozon");
  assert.equal(result.price, 12345);
  assert.equal(result.via, "ozon-bank-text");
});

test("wildberries selector extracts price", () => {
  globalThis.document = makeDocument({
    selectors: { '[class*="priceBlockPrice"]': element("9 990 ₽") },
  });
  const result = extractPrice("wildberries");
  assert.equal(result.price, 9990);
  assert.equal(result.currency, "RUB");
});

test("meta price is used when visuals are missing", () => {
  globalThis.document = makeDocument({
    selectors: { 'meta[property="product:price:amount"]': meta("14990") },
  });
  const result = extractPrice("dns");
  assert.equal(result.price, 14990);
  assert.equal(result.via, "meta");
});

test("json-ld fallback returns seller", () => {
  globalThis.document = makeDocument({
    jsonLd: [
      {
        "@type": "Product",
        offers: { price: "7490", priceCurrency: "RUB", seller: { name: "Shop" } },
      },
    ],
  });
  const result = extractPrice("citilink");
  assert.equal(result.price, 7490);
  assert.equal(result.seller, "Shop");
  assert.equal(result.via, "jsonld");
});

test("text fallback finds price after the word цена", () => {
  globalThis.document = makeDocument({ text: "Цена: 7 500 ₽" });
  const result = extractPrice("unknown-shop");
  assert.equal(result.price, 7500);
  assert.equal(result.via, "text");
});

test("returns null when there is no price", () => {
  globalThis.document = makeDocument({ text: "Нет в наличии" });
  assert.equal(extractPrice("unknown-shop"), null);
});
