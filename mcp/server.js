import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);
const here = path.dirname(fileURLToPath(import.meta.url));
const CONFIG_PATH = process.env.DEALS_CONFIG || path.resolve(here, "../config.json");
const cfg = JSON.parse(fs.readFileSync(CONFIG_PATH, "utf8").replace(/^\uFEFF/, ""));
const API = String(cfg.apiUrl || "http://192.168.0.52:8096").replace(/\/$/, "");
const API_KEY = String(cfg.apiKey || "");

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": API_KEY,
      ...(options.headers || {}),
    },
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${res.status} ${text}`);
  return text ? JSON.parse(text) : null;
}

function ok(value) {
  return { content: [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }] };
}

function fail(error) {
  return { content: [{ type: "text", text: `ERROR: ${error.message || error}` }], isError: true };
}

const server = new McpServer({ name: "deals", version: "1.0.0" });

server.registerTool(
  "deals_status",
  {
    title: "Deals tracker status",
    description:
      "Status of the local Deals price tracker: agent state, last run, due products, counts, and any captcha/action URL.",
    inputSchema: {},
  },
  async () => {
    try {
      return ok(await api("/api/status"));
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_list",
  {
    title: "List tracked products",
    description:
      "List every tracked product with its source, target price, last captured price, last capture time, and 90-day minimum. Set include_inactive to also see hidden (deleted) products.",
    inputSchema: {
      include_inactive: z.boolean().optional().describe("Also return hidden products, default false"),
    },
  },
  async ({ include_inactive = false }) => {
    try {
      return ok(await api(`/api/products?include_inactive=${include_inactive ? 1 : 0}`));
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_history",
  {
    title: "Price history for one product",
    description:
      "Return the captured price history for one tracked product. Use the product id from deals_list.",
    inputSchema: {
      product_id: z.number().int().positive().describe("Product id from deals_list"),
      days: z.number().int().min(1).max(365).optional().describe("History window in days, default 90"),
    },
  },
  async ({ product_id, days = 90 }) => {
    try {
      const history = await api(`/api/history/${product_id}?days=${days}`);
      return ok({
        product_id,
        days,
        graph_url: `${API}/product/${product_id}`,
        history,
      });
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_add",
  {
    title: "Add or update a tracked product",
    description:
      "Add a product URL to the tracker, or update its name/target/check interval if the URL already exists. Use for Ozon, Wildberries, Yandex Market, Avito, AliExpress and other stores.",
    inputSchema: {
      url: z.string().url().describe("Direct product URL"),
      name: z.string().min(1).optional().describe("Human-readable product name"),
      target_price: z.number().int().positive().optional().describe("Alert when price is at or below this value, RUB"),
      check_interval_minutes: z.number().int().min(15).max(10080).optional().describe("How often to check, default 240 minutes"),
    },
  },
  async (args) => {
    try {
      return ok(
        await api("/api/products", {
          method: "POST",
          body: JSON.stringify(args),
        }),
      );
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_update",
  {
    title: "Update a tracked product",
    description:
      "Change a tracked product's name, URL, target price, check interval or active flag. Use deals_list first to get the product id. Pass target_price: null to remove the price target.",
    inputSchema: {
      product_id: z.number().int().positive().describe("Product id from deals_list"),
      name: z.string().min(1).max(300).optional().describe("New human-readable name"),
      url: z.string().url().optional().describe("New direct product URL"),
      target_price: z.number().int().min(0).nullable().optional().describe("New target price in RUB, or null to clear it"),
      check_interval_minutes: z.number().int().min(15).max(10080).optional().describe("New check interval in minutes"),
      active: z.boolean().optional().describe("false hides the product from checks, true restores it"),
    },
  },
  async ({ product_id, ...patch }) => {
    try {
      if (!Object.keys(patch).length) throw new Error("nothing to update");
      return ok(
        await api(`/api/products/${product_id}`, {
          method: "PATCH",
          body: JSON.stringify(patch),
        }),
      );
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_delete",
  {
    title: "Delete a tracked product",
    description:
      "Soft-delete a tracked product: it disappears from checks and the dashboard, but its price history is kept and it can be restored with deals_update active:true.",
    inputSchema: {
      product_id: z.number().int().positive().describe("Product id from deals_list"),
    },
  },
  async ({ product_id }) => {
    try {
      return ok(
        await api(`/api/products/${product_id}`, {
          method: "DELETE",
        }),
      );
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_check_now",
  {
    title: "Run a price check now",
    description:
      "Force one product (or all due products) to be checked now by starting the DealsFetcher Windows scheduled task. Chrome is started on demand and closed after a clean run.",
    inputSchema: {
      product_id: z.number().int().positive().optional().describe("Reset this product's next check to now; omit to check all due products"),
    },
  },
  async ({ product_id }) => {
    try {
      if (product_id) {
        await api(`/api/products/${product_id}/check-now`, { method: "POST" });
      }
      try {
        await execFileAsync("C:\\Windows\\System32\\schtasks.exe", ["/run", "/tn", "DealsFetcher"]);
      } catch (error) {
        throw new Error(`schtasks failed: ${error.message}`);
      }
      return ok(
        product_id
          ? `DealsFetcher started for product ${product_id}. Watch /api/status or the status window.`
          : "DealsFetcher started for all due products. Watch /api/status or the status window.",
      );
    } catch (error) {
      return fail(error);
    }
  },
);

server.registerTool(
  "deals_graph",
  {
    title: "Get price graph links",
    description:
      "Return the dashboard URL and, when a product id is given, the direct graph URL for that product.",
    inputSchema: {
      product_id: z.number().int().positive().optional().describe("Optional product id"),
    },
  },
  async ({ product_id }) => {
    return ok({
      dashboard: `${API}/dashboard`,
      product: product_id ? `${API}/product/${product_id}` : null,
      note: "One product URL = one graph. Same model on different stores is a separate line.",
    });
  },
);

await server.connect(new StdioServerTransport());
console.error("deals MCP server connected");
