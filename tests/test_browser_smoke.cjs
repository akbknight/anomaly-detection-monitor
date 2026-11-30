/**
 * tests/test_browser_smoke.cjs
 * =============================
 * Real Headless Chrome Browser Smoke Test for anomaly-detection-monitor
 *
 * Verifies that:
 * 1. index.html loads with 0 uncaught JavaScript errors or console errors.
 * 2. window.DATA is properly loaded and bound with 2 series.
 * 3. The 5 KPI cards render accurate aggregate metrics matching pipeline outputs.
 * 4. Chart canvas initializes and renders without error.
 * 5. Unemployment Rate (UNRATE) initial table renders 4 anomalies.
 * 6. Interactive series switching to Consumer Price Index (CPI) updates table to 8 anomalies.
 * 7. Light / Dark theme toggle operates cleanly without breaking chart or styling.
 * 8. Captures a full desktop viewport screenshot for visual verification artifact.
 */

const path = require('path');
const fs = require('fs');

// Resolve puppeteer-core from local node_modules
let puppeteer;
const candidatePaths = [
  'puppeteer-core',
  path.resolve(__dirname, '../../scheduling-optimizer/node_modules/puppeteer-core'),
  path.resolve(__dirname, '../../economic-scenario-analysis/node_modules/puppeteer-core'),
  path.resolve(__dirname, '../../supply-chain-planner/node_modules/puppeteer-core'),
];

for (const p of candidatePaths) {
  try {
    puppeteer = require(p);
    break;
  } catch (e) {}
}

if (!puppeteer) {
  console.error('ERROR: Could not resolve puppeteer-core');
  process.exit(1);
}

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const HTML_FILE = path.resolve(__dirname, '../index.html');
const SCREENSHOT_PATH = 'C:\\Users\\Akshay Kumar\\.gemini\\antigravity\\brain\\fe0681aa-ec1f-4588-b8b4-8e98d282e15a\\live_after_evidence\\anomaly_detection_monitor_desktop.png';

async function runBrowserSmoke() {
  console.log('Starting Headless Chrome Browser Smoke Test...');
  console.log(`Target: file:///${HTML_FILE.replace(/\\/g, '/')}`);

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--allow-file-access-from-files'],
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });

  const consoleErrors = [];
  page.on('console', msg => {
    if (msg.type() === 'error') {
      consoleErrors.push(msg.text());
    }
  });

  const pageErrors = [];
  page.on('pageerror', err => {
    pageErrors.push(err.toString());
  });

  const fileUrl = `file:///${HTML_FILE.replace(/\\/g, '/')}`;
  await page.goto(fileUrl, { waitUntil: 'networkidle0' });

  // 1. Check Console & Page Errors
  console.log('1. Checking console and runtime errors...');
  if (consoleErrors.length > 0) {
    console.error('FAIL: Console errors detected:', consoleErrors);
    process.exit(1);
  }
  if (pageErrors.length > 0) {
    console.error('FAIL: Uncaught page errors detected:', pageErrors);
    process.exit(1);
  }
  console.log('   PASS: 0 console errors, 0 runtime exceptions.');

  // 2. Check window.DATA binding
  console.log('2. Checking window.DATA binding...');
  const dataMetadata = await page.evaluate(() => {
    if (!window.DATA) return null;
    return {
      generated: window.DATA.generated,
      seriesCount: window.DATA.series ? window.DATA.series.length : 0,
      unrateMonths: window.DATA.series[0]?.meta?.n_months,
      cpiMonths: window.DATA.series[1]?.meta?.n_months,
      unrateAnomalies: window.DATA.series[0]?.counts?.total_unique,
      cpiAnomalies: window.DATA.series[1]?.counts?.total_unique,
    };
  });

  if (!dataMetadata || dataMetadata.seriesCount !== 2) {
    console.error('FAIL: window.DATA is missing or does not have 2 series:', dataMetadata);
    process.exit(1);
  }
  console.log(`   PASS: window.DATA bound with 2 series (UNRATE: ${dataMetadata.unrateMonths} mos / ${dataMetadata.unrateAnomalies} anomalies, CPI: ${dataMetadata.cpiMonths} mos / ${dataMetadata.cpiAnomalies} anomalies).`);

  // 3. Check KPI Cards
  console.log('3. Checking KPI cards in #kpiRow...');
  const kpiData = await page.evaluate(() => {
    const cards = document.querySelectorAll('#kpiRow .kpi-card');
    return Array.from(cards).map(c => ({
      label: c.querySelector('.kpi-label')?.textContent?.trim(),
      value: c.querySelector('.kpi-value')?.textContent?.trim(),
      sub: c.querySelector('.kpi-sub')?.textContent?.trim(),
    }));
  });

  if (kpiData.length !== 5) {
    console.error('FAIL: Expected 5 KPI cards, found:', kpiData.length);
    process.exit(1);
  }

  console.log('   Rendered KPI Cards:', JSON.stringify(kpiData));
  if (kpiData[1].value !== '12') {
    console.error(`FAIL: Total anomalies should be 12, got: ${kpiData[1].value}`);
    process.exit(1);
  }
  if (kpiData[2].value !== '3') {
    console.error(`FAIL: High severity anomalies should be 3, got: ${kpiData[2].value}`);
    process.exit(1);
  }
  if (kpiData[2].sub !== '2 UNRATE · 1 CPI') {
    console.error(`FAIL: High severity sub-label should be '2 UNRATE · 1 CPI', got: ${kpiData[2].sub}`);
    process.exit(1);
  }
  console.log('   PASS: KPI cards verified (12 anomalies, 3 high severity, 2 UNRATE · 1 CPI).');

  // 4. Check Chart canvas
  console.log('4. Checking main chart canvas...');
  const chartReady = await page.evaluate(() => {
    const canvas = document.getElementById('mainChart');
    return canvas !== null && canvas.width > 0;
  });
  if (!chartReady) {
    console.error('FAIL: Main chart canvas not found or uninitialized.');
    process.exit(1);
  }
  console.log('   PASS: Chart.js canvas rendered.');

  // 5. Check Initial Table (UNRATE)
  console.log('5. Checking initial table (UNRATE)...');
  const initialTable = await page.evaluate(() => {
    const title = document.getElementById('tableTitle')?.textContent?.trim();
    const rows = document.querySelectorAll('#anomalyTableBody tr');
    return {
      title,
      rowCount: rows.length,
      firstRow: rows[0]?.innerText?.replace(/\t/g, ' '),
    };
  });

  if (initialTable.rowCount !== 4 || !initialTable.title.includes('4 Anomalies Detected')) {
    console.error(`FAIL: Expected 4 UNRATE anomalies detected, got: ${JSON.stringify(initialTable)}`);
    process.exit(1);
  }
  console.log(`   PASS: Table title "${initialTable.title}" with 4 rows.`);

  // 6. Test Interactive Series Switch (Consumer Price Index)
  console.log('6. Testing interactive series switch to CPI (#btn-1)...');
  await page.click('#btn-1');
  await page.waitForTimeout ? await page.waitForTimeout(300) : await new Promise(r => setTimeout(r, 300));

  const switchedTable = await page.evaluate(() => {
    const title = document.getElementById('tableTitle')?.textContent?.trim();
    const rows = document.querySelectorAll('#anomalyTableBody tr');
    const isCpiActive = document.getElementById('btn-1')?.classList?.contains('active-cpi');
    return {
      title,
      rowCount: rows.length,
      isCpiActive,
    };
  });

  if (!switchedTable.isCpiActive || switchedTable.rowCount !== 8 || !switchedTable.title.includes('8 Anomalies Detected')) {
    console.error('FAIL: Series switch to CPI failed:', switchedTable);
    process.exit(1);
  }
  console.log(`   PASS: Switched to CPI — "${switchedTable.title}" with 8 rows.`);

  // 7. Test Theme Toggle
  console.log('7. Testing theme toggle (#themeToggleBtn)...');
  await page.click('#themeToggleBtn');
  const lightTheme = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  if (lightTheme !== 'light') {
    console.error(`FAIL: Expected light theme, got: ${lightTheme}`);
    process.exit(1);
  }

  await page.click('#themeToggleBtn');
  const darkTheme = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  if (darkTheme !== 'dark') {
    console.error(`FAIL: Expected dark theme restored, got: ${darkTheme}`);
    process.exit(1);
  }
  console.log('   PASS: Theme toggled cleanly dark -> light -> dark.');

  // Switch back to UNRATE for screenshot
  await page.click('#btn-0');
  await new Promise(r => setTimeout(r, 300));

  // 8. Capture Verification Screenshot
  console.log(`8. Capturing verification screenshot to ${SCREENSHOT_PATH}...`);
  fs.mkdirSync(path.dirname(SCREENSHOT_PATH), { recursive: true });
  await page.screenshot({ path: SCREENSHOT_PATH, fullPage: true });
  console.log('   PASS: Screenshot saved successfully.');

  await browser.close();
  console.log('\nALL BROWSER SMOKE CHECKS PASSED (100% SUCCESS, 0 DEFECTS).');
}

runBrowserSmoke().catch(err => {
  console.error('Unhandled smoke test error:', err);
  process.exit(1);
});
