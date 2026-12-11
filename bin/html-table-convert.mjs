#!/usr/bin/env node
/**
 * html-table-colspan-csv-markdown (bin/html-table-convert.mjs) — v1.0.0
 * 100% Offline, Zero-Dependency Node.js ESM CLI & Library (MIT License).
 * Zero API keys, zero npm packages, zero network calls.
 */

import fs from "node:fs";
import assert from "node:assert/strict";

export const VERSION = "1.0.0";
export const UTF8_BOM = "\uFEFF";

const CURRENCY_PREFIX_RE = /^(?:KRW|USD|EUR|JPY|GBP|CNY|AUD|CAD|CHF|HKD|SGD|₩|\$|€|£|¥|₹)\s*/i;
const CURRENCY_SUFFIX_RE = /\s*(?:원|엔|円|위안|元|KRW|USD|EUR|JPY|GBP|CNY|AUD|CAD|CHF|HKD|SGD|₩|\$|€|£|¥|₹)$/i;
const STRICT_US_NUM_RE = /^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$/;
const STRICT_EU_GROUP_RE = /^\d{1,3}(?:\.\d{3})+(?:,\d{1,4})?$/;
const STRICT_EU_DEC_RE = /^\d+,\d{1,2}$/;
const DOT_DATE_RE = /^(?:\d{4}\.\d{1,2}\.\d{1,2}|\d{1,2}\.\d{1,2}\.\d{2,4})\.?$/;

function decodeEntities(str) {
  return String(str || "")
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&euro;/gi, "€")
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)));
}

export function normalizeAccountingNumber(raw) {
  let s = String(raw || "").trim();
  if (!s || s === "-" || s === "—" || s === "–") return null;
  if (DOT_DATE_RE.test(s) || s.endsWith("%")) return null;

  let negative = false;
  let hadCurrency = false;
  if (s.startsWith("(") && s.endsWith(")")) {
    negative = true;
    s = s.slice(1, -1).trim();
  } else if (s.startsWith("-")) {
    negative = true;
    s = s.slice(1).trim();
  } else if (s.startsWith("+")) {
    s = s.slice(1).trim();
  }

  const p2 = s.replace(CURRENCY_PREFIX_RE, "");
  if (p2 !== s) {
    hadCurrency = true;
    s = p2.trim();
  }
  const p3 = s.replace(CURRENCY_SUFFIX_RE, "");
  if (p3 !== s) {
    hadCurrency = true;
    s = p3.trim();
  }
  if (!hadCurrency && /^0\d+$/.test(s)) return null;

  let norm = null;
  if (STRICT_US_NUM_RE.test(s)) {
    if (!hadCurrency && !negative && !s.includes(",") && !s.includes(".")) return s;
    norm = s.replace(/,/g, "");
  } else if (STRICT_EU_GROUP_RE.test(s)) {
    norm = s.replace(/\./g, "").replace(/,/g, ".");
  } else if (STRICT_EU_DEC_RE.test(s)) {
    norm = s.replace(/,/g, ".");
  }
  if (norm === null) return null;
  return negative && !/^0(?:\.0+)?$/.test(norm) ? `-${norm}` : norm;
}

function cleanText(rawHtmlInner, cleanNumbers = false) {
  const plain = decodeEntities(
    String(rawHtmlInner || "")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<script[\s\S]*?<\/script>/gi, "")
      .replace(/<style[\s\S]*?<\/style>/gi, "")
      .replace(/<[^>]+>/g, "")
  );
  const txt = plain
    .replace(/[\u200B-\u200D\uFEFF]/g, "")
    .replace(/\u00A0/g, " ")
    .split(/\r?\n/)
    .map((l) => l.replace(/[ \t]+/g, " ").trim())
    .filter(Boolean)
    .join(" ");
  if (!txt) return "";
  if (cleanNumbers) {
    const n = normalizeAccountingNumber(txt);
    if (n !== null) return n;
  }
  return txt;
}

function parseAttr(attrStr, name) {
  const re = new RegExp(`\\b${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, "i");
  const m = attrStr.match(re);
  return m ? (m[1] ?? m[2] ?? m[3] ?? "") : "";
}

export function parseHtmlTables(htmlText, opts = {}) {
  const { repeatMerged = false, cleanNumbers = false, flattenHeaders = false } = opts;
  const tables = [];
  const tableRegex = /<table\b[^>]*>([\s\S]*?)<\/table>/gi;
  let tm;
  while ((tm = tableRegex.exec(htmlText)) !== null) {
    const tableBody = tm[1];
    const sectionRows = [];
    // Detect current section (thead/tbody/tfoot) by tracking tags sequentially
    const tokenRe = /<(\/?)(thead|tbody|tfoot|tr)\b([^>]*)>/gi;
    let curSection = "tbody";
    let rowStart = -1;
    let tok;
    while ((tok = tokenRe.exec(tableBody)) !== null) {
      const isClose = tok[1] === "/";
      const tag = tok[2].toLowerCase();
      if (tag === "thead" || tag === "tbody" || tag === "tfoot") {
        curSection = isClose ? "tbody" : tag;
      } else if (tag === "tr") {
        if (!isClose) {
          rowStart = tokenRe.lastIndex;
        } else if (rowStart >= 0) {
          const rowInner = tableBody.slice(rowStart, tok.index);
          rowStart = -1;
          const cells = [];
          const cellRe = /<(td|th)\b([^>]*)>([\s\S]*?)<\/\1>/gi;
          let cm;
          while ((cm = cellRe.exec(rowInner)) !== null) {
            const cTag = cm[1].toLowerCase();
            const cAttrs = cm[2] || "";
            const rsRaw = parseInt(parseAttr(cAttrs, "rowspan") || "1", 10);
            const csRaw = parseInt(parseAttr(cAttrs, "colspan") || "1", 10);
            cells.push({
              text: cm[3],
              rowspan: Number.isNaN(rsRaw) || rsRaw < 0 ? 1 : rsRaw,
              colspan: Number.isNaN(csRaw) || csRaw < 1 ? 1 : csRaw,
              isHeader: cTag === "th" || curSection === "thead",
            });
          }
          if (cells.length > 0) {
            sectionRows.push({ section: curSection, cells });
          }
        }
      }
    }
    if (sectionRows.length > 0) {
      tables.push(reconstruct2D(sectionRows, { repeatMerged, cleanNumbers, flattenHeaders }));
    }
  }
  return tables;
}

function reconstruct2D(sectionRows, { repeatMerged, cleanNumbers, flattenHeaders }) {
  const naturalWidths = sectionRows
    .filter((r) => r.cells.length > 1)
    .map((r) => r.cells.reduce((acc, c) => acc + Math.min(c.colspan, 24), 0));
  const maxNaturalCols = Math.max(
    1,
    naturalWidths.length ? Math.max(...naturalWidths) : Math.max(...sectionRows.map((r) => r.cells.length))
  );

  const totalRows = sectionRows.length;
  const grid = new Map();
  const occupied = new Set();
  const rowIsThead = [];
  let maxColSeen = 0;

  for (let r = 0; r < totalRows; r++) {
    const { section, cells } = sectionRows[r];
    const isHdrRow = section === "thead" || cells.every((c) => c.isHeader);
    rowIsThead.push(isHdrRow);
    let cIdx = 0;
    for (const cell of cells) {
      while (occupied.has(`${r},${cIdx}`)) cIdx++;
      const effCs = cells.length === 1 && cell.colspan > maxNaturalCols ? maxNaturalCols : cell.colspan;
      const effRs = cell.rowspan === 0 ? totalRows - r : Math.max(1, Math.min(cell.rowspan, totalRows - r));
      const val = cleanText(cell.text, cleanNumbers);
      for (let dr = 0; dr < effRs; dr++) {
        for (let dc = 0; dc < effCs; dc++) {
          const rr = r + dr;
          const cc = cIdx + dc;
          occupied.add(`${rr},${cc}`);
          if (dr === 0 && dc === 0) {
            grid.set(`${rr},${cc}`, val);
          } else {
            const shouldFill = repeatMerged || (flattenHeaders && isHdrRow && dr === 0);
            grid.set(`${rr},${cc}`, shouldFill ? val : "");
          }
          if (cc + 1 > maxColSeen) maxColSeen = cc + 1;
        }
      }
      cIdx += effCs;
    }
  }

  let matrix = Array.from({ length: totalRows }, (_, r) =>
    Array.from({ length: maxColSeen }, (__, c) => grid.get(`${r},${c}`) || "")
  );

  if (flattenHeaders && matrix.length >= 2) {
    let hdrCount = 0;
    while (hdrCount < matrix.length && rowIsThead[hdrCount]) hdrCount++;
    if (hdrCount >= 2) {
      const mergedHdr = Array.from({ length: maxColSeen }, (_, c) => {
        const parts = [];
        for (let r = 0; r < hdrCount; r++) {
          const v = matrix[r][c].trim();
          if (v && parts[parts.length - 1] !== v) parts.push(v);
        }
        return parts.join(" > ");
      });
      matrix = [mergedHdr, ...matrix.slice(hdrCount)];
    }
  }
  return matrix;
}

function guardFormula(val, enabled = true) {
  if (!enabled || !val) return val;
  if (!/^[\s\x00-\x1f]*[=+\-@]/.test(val)) return val;
  if (/^[+-]\d+(?:[.,]\d+)?%?$/.test(val.trim())) return val;
  return "'" + val;
}

export function exportMatrix(matrix, { format = "csv", bom = false, formulaGuard = true } = {}) {
  if (!matrix || !matrix.length) return "";
  const fmt = format.toLowerCase();
  const cols = Math.max(...matrix.map((r) => r.length));
  const padded = matrix.map((r) => [...r, ...Array(cols - r.length).fill("")]);

  if (fmt === "csv" || fmt === "tsv") {
    const delim = fmt === "tsv" ? "\t" : ",";
    const lines = padded.map((r) =>
      r
        .map((cell) => {
          const safe = guardFormula(cell, formulaGuard);
          if (safe.includes('"') || safe.includes("\n") || safe.includes(delim)) {
            return `"${safe.replace(/"/g, '""')}"`;
          }
          return safe;
        })
        .join(delim)
    );
    const body = lines.join("\n") + "\n";
    return bom && fmt === "csv" ? UTF8_BOM + body : body;
  }

  if (fmt === "markdown" || fmt === "md") {
    const esc = (s) => s.replace(/\\/g, "\\\\").replace(/\|/g, "\\|").replace(/\n/g, " ");
    const [hdr, ...rows] = padded;
    const aligns = Array.from({ length: cols }, (_, c) => {
      const vals = rows.map((r) => r[c].trim()).filter(Boolean);
      const allNum = vals.length > 0 && vals.every((v) => /^[+-]?\d+(?:\.\d+)?%?$/.test(v.replace(/,/g, "")));
      return allNum ? "---:" : "---";
    });
    return (
      [
        `| ${hdr.map(esc).join(" | ")} |`,
        `| ${aligns.join(" | ")} |`,
        ...rows.map((r) => `| ${r.map(esc).join(" | ")} |`),
      ].join("\n") + "\n"
    );
  }

  if (fmt === "json") {
    const [rawHdr, ...rows] = padded;
    const seen = new Map();
    const headers = rawHdr.map((h, i) => {
      const base = h.trim() || `col_${i + 1}`;
      const n = (seen.get(base) || 0) + 1;
      seen.set(base, n);
      return n === 1 ? base : `${base}_${n}`;
    });
    const objs = rows.map((r) => Object.fromEntries(headers.map((h, c) => [h, r[c]])));
    return JSON.stringify(objs, null, 2) + "\n";
  }
  throw new Error(`Unsupported format: ${format}`);
}

function runSelfTest() {
  const sample = `
    <table>
      <thead>
        <tr><th rowspan="2">Region</th><th colspan="2">Q4 2026</th></tr>
        <tr><th>Gross</th><th>Delta</th></tr>
      </thead>
      <tbody>
        <tr><td rowspan="2">DE</td><td>1.234,56 €</td><td>($45,230.50)</td></tr>
        <tr><td>€ 850,00</td><td>=CMD|' /C calc'!A0</td></tr>
      </tbody>
    </table>`;
  const [m] = parseHtmlTables(sample, { repeatMerged: true, cleanNumbers: true, flattenHeaders: true });
  assert.deepEqual(m[0], ["Region", "Q4 2026 > Gross", "Q4 2026 > Delta"]);
  assert.deepEqual(m[1], ["DE", "1234.56", "-45230.50"]);
  assert.deepEqual(m[2], ["DE", "850.00", "=CMD|' /C calc'!A0"]);
  const csvOut = exportMatrix(m, { format: "csv", bom: true, formulaGuard: true });
  assert.ok(csvOut.startsWith(UTF8_BOM));
  assert.ok(csvOut.includes("-45230.50") && !csvOut.includes("'-45230.50"));
  assert.ok(csvOut.includes("'=CMD|"));
  const mdOut = exportMatrix(m, { format: "markdown" });
  assert.ok(mdOut.includes("| --- | ---: | --- |"));
  console.log(`[SELFTEST PASS] html-table-colspan-csv-markdown v${VERSION} (Node.js ESM stdlib, 0 deps, 0 API keys)`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  if (args.includes("--selftest")) {
    runSelfTest();
    process.exit(0);
  }
  let format = "csv";
  let repeatMerged = false;
  let cleanNumbers = false;
  let flattenHeaders = false;
  let bom = false;
  let tableIndex = 0;
  let inputPath = "-";

  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if ((a === "-f" || a === "--format") && args[i + 1]) format = args[++i];
    else if (a === "--repeat-merged") repeatMerged = true;
    else if (a === "--clean-numbers") cleanNumbers = true;
    else if (a === "--flatten-headers") flattenHeaders = true;
    else if (a === "--bom") bom = true;
    else if ((a === "-t" || a === "--table-index") && args[i + 1]) tableIndex = parseInt(args[++i], 10);
    else if (!a.startsWith("-")) inputPath = a;
  }

  const html = inputPath === "-" ? fs.readFileSync(0, "utf-8") : fs.readFileSync(inputPath, "utf-8");
  const tables = parseHtmlTables(html, { repeatMerged, cleanNumbers, flattenHeaders });
  if (!tables.length || !tables[tableIndex]) {
    console.error("Error: No matching HTML table found.");
    process.exit(2);
  }
  process.stdout.write(exportMatrix(tables[tableIndex], { format, bom, formulaGuard: true }));
}
