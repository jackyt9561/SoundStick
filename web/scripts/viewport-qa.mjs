import { chromium } from "playwright-core";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const EDGE =
  process.env.EDGE_PATH || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = process.env.QA_BASE || "http://127.0.0.1:3000";
const OUT = path.resolve("../.qa");
await mkdir(OUT, { recursive: true });

const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const sizes = [
  { name: "small-360", width: 360, height: 780 },
  { name: "large-430", width: 430, height: 932 },
  { name: "desktop", width: 1280, height: 900 },
];
const failures = [];

for (const size of sizes) {
  const context = await browser.newContext({
    viewport: { width: size.width, height: size.height },
    deviceScaleFactor: 1,
    isMobile: size.name !== "desktop",
    hasTouch: size.name !== "desktop",
    locale: "zh-TW",
  });
  const page = await context.newPage();
  page.on("pageerror", (error) => failures.push(`${size.name}: ${error.message}`));
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.waitForTimeout(400);
  const metrics = await page.evaluate(() => ({
    viewport: window.innerWidth,
    scrollWidth: document.documentElement.scrollWidth,
    shell: document.querySelector(".app-shell")?.getBoundingClientRect().width,
  }));
  if (metrics.scrollWidth > metrics.viewport + 1) {
    failures.push(`${size.name}: horizontal overflow ${metrics.scrollWidth}/${metrics.viewport}`);
  }
  console.log(size.name, metrics);
  await page.screenshot({ path: path.join(OUT, `${size.name}.png`), fullPage: true });
  await context.close();
}

console.log("FAILURES", failures);
await browser.close();
