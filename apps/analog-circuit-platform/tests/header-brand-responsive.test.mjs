import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readdirSync, rmSync } from "node:fs";
import { createServer as createNetServer } from "node:net";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { createServer as createViteServer } from "vite";

const playwrightCache = process.env.PLAYWRIGHT_BROWSERS_PATH
  ?? join(homedir(), ".cache", "ms-playwright");
const cachedChromium = existsSync(playwrightCache)
  ? readdirSync(playwrightCache)
      .filter((entry) => entry.startsWith("chromium-") && !entry.startsWith("chromium_headless_shell-"))
      .map((entry) => join(playwrightCache, entry, "chrome-linux", "chrome"))
  : [];

const chromeCandidates = [
  process.env.CHROME_BIN,
  ...cachedChromium,
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
].filter(Boolean);

function reservePort() {
  return new Promise((resolve, reject) => {
    const server = createNetServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

async function waitForJson(url, attempts = 100) {
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      const response = await fetch(url);
      if (response.ok) return response.json();
    } catch {
      // Chrome has not opened the debugging endpoint yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

function connectCdp(webSocketUrl) {
  const socket = new WebSocket(webSocketUrl);
  const pending = new Map();
  let nextId = 1;

  socket.addEventListener("message", ({ data }) => {
    const message = JSON.parse(data);
    if (!message.id || !pending.has(message.id)) return;
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(message.error.message));
    else resolve(message.result);
  });

  return new Promise((resolve, reject) => {
    socket.addEventListener("error", reject, { once: true });
    socket.addEventListener(
      "open",
      () =>
        resolve({
          close: () => socket.close(),
          send(method, params = {}) {
            const id = nextId;
            nextId += 1;
            return new Promise((sendResolve, sendReject) => {
              pending.set(id, { resolve: sendResolve, reject: sendReject });
              socket.send(JSON.stringify({ id, method, params }));
            });
          },
        }),
      { once: true },
    );
  });
}

test("keeps the Chinese header brand inside the fixed header at 320px", async (t) => {
  const chromePath = chromeCandidates.find(existsSync);
  assert.ok(chromePath, "A Chrome-compatible browser is required for the responsive test");

  const vite = await createViteServer({ server: { host: "127.0.0.1", port: 0 } });
  await vite.listen();
  t.after(() => vite.close());

  const debugPort = await reservePort();
  const chromeProfile = mkdtempSync(join(tmpdir(), "rongzhixin-responsive-"));
  const chrome = spawn(chromePath, [
    "--headless=new",
    "--no-sandbox",
    "--disable-background-networking",
    "--disable-dev-shm-usage",
    "--no-zygote",
    "--single-process",
    `--remote-debugging-port=${debugPort}`,
    `--user-data-dir=${chromeProfile}`,
    "about:blank",
  ], { stdio: "ignore" });
  t.after(async () => {
    if (chrome.exitCode === null && chrome.signalCode === null) {
      await new Promise((resolve) => {
        const timeout = setTimeout(resolve, 2000);
        chrome.once("exit", () => {
          clearTimeout(timeout);
          resolve();
        });
        chrome.kill("SIGTERM");
      });
    }
    rmSync(chromeProfile, { force: true, recursive: true });
  });

  await waitForJson(`http://127.0.0.1:${debugPort}/json/version`);
  const targetResponse = await fetch(
    `http://127.0.0.1:${debugPort}/json/new?${encodeURIComponent(vite.resolvedUrls.local[0])}`,
    { method: "PUT" },
  );
  const target = await targetResponse.json();
  const cdp = await connectCdp(target.webSocketDebuggerUrl);
  t.after(() => cdp.close());

  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width: 320,
    height: 800,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await cdp.send("Page.navigate", { url: vite.resolvedUrls.local[0] });
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const ready = await cdp.send("Runtime.evaluate", {
      expression: 'document.querySelector("header") !== null',
      returnByValue: true,
    });
    if (ready.result.value) break;
    if (attempt === 99) throw new Error("Timed out waiting for the application header");
    await new Promise((resolve) => setTimeout(resolve, 50));
  }

  const evaluation = await cdp.send("Runtime.evaluate", {
    expression: `(() => {
      const header = document.querySelector("header").getBoundingClientRect();
      const brand = document.querySelector('a[aria-label="融智芯"]').getBoundingClientRect();
      return {
        header: { top: header.top, bottom: header.bottom },
        brand: { top: brand.top, bottom: brand.bottom },
        bodyOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      };
    })()`,
    returnByValue: true,
  });
  assert.ok(evaluation.result.value, JSON.stringify(evaluation));
  const measurements = evaluation.result.value;

  assert.equal(measurements.bodyOverflow, false, "the header must not cause horizontal page overflow");
  assert.ok(measurements.brand.top >= measurements.header.top, "the brand must not overflow above the header");
  assert.ok(measurements.brand.bottom <= measurements.header.bottom, "the brand must not overflow below the header");
});
