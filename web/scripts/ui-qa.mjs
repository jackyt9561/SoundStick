import { chromium } from "playwright-core";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const EDGE =
  process.env.EDGE_PATH || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = process.env.QA_BASE || "http://127.0.0.1:3000";
const OUT = path.resolve(process.env.QA_OUT || "../.qa");

await mkdir(OUT, { recursive: true });

const browser = await chromium.launch({
  executablePath: EDGE,
  headless: true,
});
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
  locale: "zh-TW",
  timezoneId: "Asia/Hong_Kong",
});
const page = await context.newPage();
const issues = [];
page.on("pageerror", (error) => issues.push(`PAGE ERROR: ${error.message}`));
page.on("console", (message) => {
  if (message.type() === "error") issues.push(`CONSOLE: ${message.text()}`);
});

async function shot(name, fullPage = true) {
  await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage });
  console.log(`shot ${name}`);
}

try {
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.waitForTimeout(500);
  await shot("01-home");

  await page.getByRole("button", { name: /微調字幕、聲音與動態/ }).click();
  await page.waitForTimeout(350);
  await shot("01b-home-options");

  await page.getByLabel("輸入一句話").fill("老闆又叫我加班了");
  await page.getByRole("button", { name: /生成我的有聲貼圖/ }).click();
  await page.waitForTimeout(850);
  await shot("02-ai-progress");

  await page.getByRole("heading", { name: "就是這張。" }).waitFor({ timeout: 60_000 });
  await page.waitForTimeout(1500);
  await shot("03-ai-result");

  await page.getByRole("button", { name: "點一下開聲" }).click();
  await page.getByRole("button", { name: "音效 ON" }).waitFor();
  await page.getByRole("button", { name: /2 步放進 WhatsApp/ }).click();
  await page.waitForTimeout(300);
  await shot("03b-ai-result-guide");

  await page.reload({ waitUntil: "networkidle" });
  await page.getByLabel("輸入一句話").fill("老闆又叫我加班了");
  await page.getByRole("tab", { name: /全網搜片挑選/ }).click();
  await page.getByRole("button", { name: /開始全網搜片/ }).click();
  await page.getByTestId("candidate-card").first().waitFor({ timeout: 45_000 });
  await page.waitForTimeout(1800);
  await shot("04-search");

  await page.getByTestId("candidate-card").first().click();
  await page.getByTestId("trim-sheet").waitFor({ timeout: 10_000 });
  await page.waitForTimeout(1800);
  await shot("05-trimmer", false);

  await page.getByRole("button", { name: /製作成有聲貼圖/ }).click();
  await page.getByRole("heading", { name: "就是這張。" }).waitFor({ timeout: 60_000 });
  await page.waitForTimeout(1500);
  await shot("06-clip-result");
} catch (error) {
  issues.push(`TEST ERROR: ${error.stack || error.message}`);
  await shot("99-failure", false);
} finally {
  console.log("ISSUES", JSON.stringify(issues, null, 2));
  await browser.close();
}
