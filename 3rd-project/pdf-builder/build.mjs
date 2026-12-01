// Builds the PDF: Markdown -> HTML -> Mermaid rendered in headless Chromium -> PDF.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { marked } from 'marked';
import { chromium } from 'playwright-core';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const source = join(root, 'report', 'solution-architecture.md');
const output = join(root, 'fraud-detection-solution-architecture.pdf');
const require = createRequire(import.meta.url);
const mermaidJs = join(dirname(require.resolve('mermaid/package.json')), 'dist', 'mermaid.min.js');

const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const toc = [];

marked.use({
  renderer: {
    code({ text, lang }) {
      if (lang !== 'mermaid') return `<pre><code>${escapeHtml(text)}</code></pre>\n`;
      const caption = text.match(/^%% caption: (.+)$/m)?.[1] ?? '';
      // Optional "%% height: N" directive caps a diagram's rendered height in CSS pixels.
      const maxHeight = text.match(/^%% height: (\d+)$/m)?.[1] ?? '';
      const wide = /^%% wide$/m.test(text) ? 'true' : '';
      return `<figure data-wide="${wide}" data-height="${maxHeight}"><div class="diagram"><pre class="mermaid">${escapeHtml(text)}</pre></div>` +
        `<figcaption>${escapeHtml(caption)}</figcaption></figure>\n`;
    },
    heading({ tokens, depth, text }) {
      const id = slug(text);
      if (depth === 2) toc.push({ id, text });
      return `<h${depth} id="${id}">${this.parser.parseInline(tokens)}</h${depth}>\n`;
    },
  },
});

const body = marked.parse(readFileSync(source, 'utf8'));

const css = `
  @page { size: A4; margin: 17mm 15mm 18mm 15mm; }
  * { box-sizing: border-box; }
  body { font: 9.6pt/1.45 "Helvetica Neue", Helvetica, Arial, sans-serif; color: #1c2430; margin: 0; }
  h1, h2, h3, h4 { color: #0b2f55; line-height: 1.25; break-after: avoid; }
  h2 { font-size: 16pt; border-bottom: 2px solid #0b2f55; padding-bottom: 4px; margin: 18px 0 10px; }
  h3 { font-size: 11.5pt; margin: 14px 0 6px; }
  h4 { font-size: 10pt; margin: 11px 0 5px; }
  p, ul, ol { margin: 6px 0; }
  li { margin: 2px 0; }
  table { width: 100%; border-collapse: collapse; margin: 8px 0 10px; font-size: 8.4pt; line-height: 1.35; }
  th { background: #0b2f55; color: #fff; text-align: left; }
  th, td { border: 1px solid #c5cfdb; padding: 3.5px 6px; vertical-align: top; }
  tbody tr:nth-child(even) { background: #f3f6fa; }
  tr { break-inside: avoid; }
  thead { display: table-header-group; }
  code { font: 0.9em Menlo, Consolas, monospace; background: #eef1f5; padding: 0 2px; border-radius: 2px; overflow-wrap: anywhere; }
  pre { background: #f5f7fa; border: 1px solid #d5dde7; border-radius: 4px; padding: 8px 10px; font-size: 7.6pt; line-height: 1.35; white-space: pre-wrap; overflow-wrap: anywhere; }
  pre code { background: none; padding: 0; }
  figure { margin: 10px 0 14px; break-inside: avoid; text-align: center; }
  .diagram { border: 1px solid #d5dde7; border-radius: 4px; padding: 8px; }
  .diagram pre { background: none; border: 0; margin: 0; padding: 0; }
  .diagram svg { display: block; margin: 0 auto; }
  figcaption { font-size: 8.4pt; font-style: italic; color: #4a5a70; margin-top: 4px; }
  @page wide { size: A4 landscape; }
  .landscape { page: wide; }
  .pagebreak { break-after: page; }
  .keep { break-inside: avoid; }
  .cover { padding-top: 8mm; }
  .cover h1 { font-size: 26pt; margin: 0 0 12px; }
  .cover .sub { font-size: 14pt; color: #34506f; margin: 0 0 14px; }
  .cover .rule { width: 90px; height: 6px; background: #0b2f55; margin-bottom: 28px; }
  .cover p { font-size: 10.5pt; }
  .toc { break-after: page; }
  .toc ul { list-style: none; padding: 0; }
  .toc li { border-bottom: 1px dotted #b8c4d3; padding: 5px 0; font-size: 10.5pt; }
  .toc a { color: #1c2430; text-decoration: none; }
`;

const front = () => `
  <section class="cover">
    <div class="rule"></div>
    <h1>Real-Time Financial<br>Fraud Detection Platform</h1>
    <p class="sub">Solution Architecture Report</p>
    <p>A cloud-native, event-driven design for high-volume, low-latency transaction classification,
    analyst alerting, compliance replay and end-to-end observability.</p>
    <p><strong>Version:</strong> 1.0 &nbsp;|&nbsp; <strong>Date:</strong> 30 November 2026 &nbsp;|&nbsp;
    <strong>Status:</strong> Proposed design for review</p>
  </section>
  <section class="toc">
    <h2>Contents</h2>
    <ul>${toc.map((t) => `<li><a href="#${t.id}">${escapeHtml(t.text)}</a></li>`).join('')}</ul>
  </section>`;

const html = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Real-Time Financial Fraud Detection Platform: Solution Architecture</title>
<style>${css}</style></head><body>${front()}${body}</body></html>`;

// CHROMIUM_PATH lets you point at any installed Chrome or Chromium.
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {},
);
try {
  const page = await browser.newPage();
  await page.setContent(html, { waitUntil: 'load' });
  await page.addScriptTag({ path: mermaidJs });

  const report = await page.evaluate(async () => {
    window.mermaid.initialize({
      startOnLoad: false,
      theme: 'base',
      securityLevel: 'loose',
      themeVariables: {
        fontFamily: 'Helvetica, Arial, sans-serif', fontSize: '14px',
        primaryColor: '#e6eef8', primaryBorderColor: '#2f5f93', primaryTextColor: '#12263f',
        lineColor: '#4a5a70', secondaryColor: '#f3f6fa', tertiaryColor: '#fafbfd',
        clusterBkg: '#fafbfd', clusterBorder: '#9fb0c6',
      },
      flowchart: { useMaxWidth: false, htmlLabels: true, nodeSpacing: 28, rankSpacing: 34 },
      sequence: { useMaxWidth: false, actorMargin: 20, width: 100, height: 44, wrap: false, messageMargin: 28, mirrorActors: false },
      state: { useMaxWidth: false },
    });
    const results = [];
    const blocks = [...document.querySelectorAll('pre.mermaid')];
    for (const [i, el] of blocks.entries()) {
      const figure = el.closest('figure');
      const caption = figure.querySelector('figcaption').textContent;
      const maxHeight = figure.dataset.height;
      try {
        const { svg } = await window.mermaid.render(`diagram-${i}`, el.textContent);
        el.parentElement.innerHTML = svg;
        const node = document.querySelector(`#diagram-${i}`);
        const box = node.viewBox.baseVal;
        // A "%% wide" diagram sits on a landscape page.
        const wide = figure.dataset.wide === 'true';
        // Fit each diagram within the printable area without enlarging it much.
        const scale = Math.min((wide ? 990 : 660) / box.width, (Number(maxHeight) || (wide ? 500 : 640)) / box.height, 1);
        node.removeAttribute('style');
        node.setAttribute('width', box.width * scale);
        node.setAttribute('height', box.height * scale);
        results.push({ caption, scale: +scale.toFixed(2) });
      } catch (e) {
        results.push({ caption, error: String(e.message ?? e) });
      }
    }
    return results;
  });

  for (const r of report) console.log(r.error ? `FAIL ${r.caption}: ${r.error}` : `ok   scale=${r.scale}  ${r.caption}`);
  if (report.some((r) => r.error)) throw new Error('One or more diagrams failed to render');

  await page.pdf({
    path: output,
    preferCSSPageSize: true,
    printBackground: true,
    displayHeaderFooter: true,
    headerTemplate: '<span></span>',
    footerTemplate: `<div style="width:100%;font-size:7pt;color:#6b7a90;padding:0 15mm;display:flex;justify-content:space-between;font-family:Helvetica,Arial,sans-serif">
      <span>Real-Time Fraud Detection Platform: Solution Architecture</span>
      <span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`,
    outline: true,
    tagged: true,
  });
  console.log(`Wrote ${output}`);
} finally {
  await browser.close();
}
