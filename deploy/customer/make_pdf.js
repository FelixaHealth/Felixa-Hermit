// Builds Hermit_Customer_Guide.pdf from guide.html (one Letter page). Run: node make_pdf.js (needs Playwright).
const { chromium } = require('playwright'); const path = require('path');
(async () => { const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + path.resolve(__dirname, 'guide.html')); await p.waitForTimeout(400);
  await p.pdf({ path: path.resolve(__dirname, 'Hermit_Customer_Guide.pdf'), format: 'Letter', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  await b.close(); })();
