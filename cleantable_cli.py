#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
html-table-colspan-csv-markdown (cleantable_cli.py) — v1.0.0
100% Free, Offline, Zero-API-Key, Zero-Dependency, Zero-Telemetry MIT CLI & Library.

Reconstructs exact 2D coordinate matrices from complex HTML <table> (nested rowspan,
colspan, rowspan="0", multi-row <thead>) and ARIA grids (role="table"|"grid"|"treegrid")
and exports clean UTF-8 BOM Excel CSV, TSV, GitHub/Notion GFM Markdown, or JSON.
"""

from __future__ import annotations

import argparse
import csv
from html.parser import HTMLParser
import io
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"
UTF8_BOM = "\ufeff"

CURRENCY_PREFIX_RE = re.compile(
    r"^(?:KRW|USD|EUR|JPY|GBP|CNY|AUD|CAD|CHF|HKD|SGD|₩|\$|€|£|¥|₹)\s*",
    re.IGNORECASE,
)
CURRENCY_SUFFIX_RE = re.compile(
    r"\s*(?:원|엔|円|위안|元|KRW|USD|EUR|JPY|GBP|CNY|AUD|CAD|CHF|HKD|SGD|₩|\$|€|£|¥|₹)$",
    re.IGNORECASE,
)
STRICT_US_NUM_RE = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$")
STRICT_EU_GROUP_RE = re.compile(r"^\d{1,3}(?:\.\d{3})+(?:,\d{1,4})?$")
STRICT_EU_DEC_RE = re.compile(r"^\d+,\d{1,2}$")
DOT_DATE_RE = re.compile(r"^(?:\d{4}\.\d{1,2}\.\d{1,2}|\d{1,2}\.\d{1,2}\.\d{2,4})\.?$")
LEADING_ZERO_CODE_RE = re.compile(r"^0\d+$")
NUMERIC_ALIGN_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?%?$")
FORMULA_DANGER_RE = re.compile(r"^[\s\x00-\x1f]*([=+\-@])")


def normalize_accounting_number(raw: str) -> Optional[str]:
    s = (raw or "").strip()
    if not s or s in ("-", "—", "–"):
        return None
    if DOT_DATE_RE.match(s) or s.endswith("%"):
        return None

    negative = False
    had_currency = False

    # Accounting parentheses e.g. ($45,230.50) or (1.250,50 €)
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()
    elif s.startswith("-"):
        negative = True
        s = s[1:].strip()
    elif s.startswith("+"):
        s = s[1:].strip()

    s2 = CURRENCY_PREFIX_RE.sub("", s)
    if s2 != s:
        had_currency = True
        s = s2.strip()
    s3 = CURRENCY_SUFFIX_RE.sub("", s)
    if s3 != s:
        had_currency = True
        s = s3.strip()

    if not had_currency and LEADING_ZERO_CODE_RE.match(s):
        # Preserve leading-zero SKUs / ZIP codes like 00419
        return None

    normalized: Optional[str] = None
    if STRICT_US_NUM_RE.match(s):
        has_grouping_or_dec = ("," in s) or ("." in s)
        if not had_currency and not negative and not has_grouping_or_dec:
            return s
        normalized = s.replace(",", "")
    elif STRICT_EU_GROUP_RE.match(s):
        normalized = s.replace(".", "").replace(",", ".")
    elif STRICT_EU_DEC_RE.match(s):
        normalized = s.replace(",", ".")

    if normalized is None:
        return None
    if negative and normalized not in ("0", "0.0", "0.00"):
        return f"-{normalized}"
    return normalized


def clean_cell_text(raw: str, clean_numbers: bool = False) -> str:
    if not raw:
        return ""
    txt = re.sub(r"[\u200b-\u200d\ufeff]", "", raw).replace("\u00a0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in txt.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    joined = " ".join(ln for ln in lines if ln)
    if not joined:
        return ""
    if clean_numbers:
        norm = normalize_accounting_number(joined)
        if norm is not None:
            return norm
    return joined


def guard_csv_formula(val: str, enabled: bool = True) -> str:
    if not enabled or not val:
        return val
    m = FORMULA_DANGER_RE.match(val)
    if not m:
        return val
    # Allow clean negative or positive numeric values like -45230.50 or +18.6%
    stripped = val.strip()
    if re.match(r"^[+-]\d+(?:[.,]\d+)?%?$", stripped):
        return val
    return "'" + val


class _CellSpec:
    __slots__ = ("text", "rowspan", "colspan", "is_header")

    def __init__(self, text: str, rowspan: int, colspan: int, is_header: bool) -> None:
        self.text = text
        self.rowspan = max(0, rowspan)
        self.colspan = max(1, colspan)
        self.is_header = is_header


class _HTMLAndARIATableParser(HTMLParser):
    """Zero-dependency HTML <table> and ARIA role=table|grid|treegrid tokenizer."""

    TABLE_ROLES = {"table", "grid", "treegrid"}
    ROW_ROLES = {"row"}
    CELL_ROLES = {"cell", "gridcell", "columnheader", "rowheader"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: List[List[Tuple[str, List[_CellSpec]]]] = []
        self._tag_stack: List[Tuple[str, str]] = []  # (tag, semantic_kind)
        self._table_stack: List[Dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        role = amap.get("role", "").strip().lower()

        if t in ("br", "hr"):
            if self._table_stack and self._table_stack[-1]["cur_cell"] is not None:
                self._table_stack[-1]["cur_cell"]["buf"].append("\n")
            return

        kind = "other"
        if t == "table" or role in self.TABLE_ROLES:
            kind = "table"
            self._table_stack.append(
                {
                    "section": "tbody",
                    "rows": [],
                    "cur_row": None,
                    "cur_cell": None,
                }
            )
        elif self._table_stack:
            top = self._table_stack[-1]
            if t in ("thead", "tbody", "tfoot"):
                kind = "section"
                top["section"] = t
            elif t == "tr" or role in self.ROW_ROLES:
                kind = "row"
                top["cur_row"] = []
            elif (t in ("td", "th") or role in self.CELL_ROLES) and top["cur_row"] is not None:
                kind = "cell"
                raw_rs = amap.get("rowspan") or amap.get("aria-rowspan") or "1"
                raw_cs = amap.get("colspan") or amap.get("aria-colspan") or "1"
                try:
                    rs = int(raw_rs.strip())
                    if rs < 0:
                        rs = 1
                except ValueError:
                    rs = 1
                try:
                    cs = max(1, int(raw_cs.strip()))
                except ValueError:
                    cs = 1
                is_hdr = (t == "th") or (role in ("columnheader", "rowheader")) or (top["section"] == "thead")
                top["cur_cell"] = {"buf": [], "rs": rs, "cs": cs, "hdr": is_hdr}
            elif t in ("script", "style"):
                kind = "ignore"

        self._tag_stack.append((t, kind))

    def handle_data(self, data: str) -> None:
        if not self._table_stack:
            return
        if any(k == "ignore" for _, k in self._tag_stack):
            return
        top = self._table_stack[-1]
        if top["cur_cell"] is not None:
            top["cur_cell"]["buf"].append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if not self._tag_stack:
            return
        # Pop matching tag cleanly even on slightly unclosed HTML
        idx = len(self._tag_stack) - 1
        while idx >= 0 and self._tag_stack[idx][0] != t:
            idx -= 1
        if idx < 0:
            return
        popped = self._tag_stack[idx:]
        del self._tag_stack[idx:]

        for _, kind in reversed(popped):
            if not self._table_stack:
                break
            top = self._table_stack[-1]
            if kind == "cell" and top["cur_cell"] is not None and top["cur_row"] is not None:
                c = top["cur_cell"]
                top["cur_row"].append(_CellSpec("".join(c["buf"]), c["rs"], c["cs"], c["hdr"]))
                top["cur_cell"] = None
            elif kind == "row" and top["cur_row"] is not None:
                if top["cur_row"]:
                    top["rows"].append((top["section"], top["cur_row"]))
                top["cur_row"] = None
            elif kind == "section":
                top["section"] = "tbody"
            elif kind == "table":
                finished = self._table_stack.pop()
                if finished["rows"]:
                    self.tables.append(finished["rows"])


def reconstruct_2d_matrix(
    section_rows: List[Tuple[str, List[_CellSpec]]],
    repeat_merged: bool = False,
    clean_numbers: bool = False,
    flatten_headers: bool = False,
) -> List[List[str]]:
    if not section_rows:
        return []

    # Structural clamp for malformed banner colspan="99": discover max natural column count
    natural_widths: List[int] = []
    for _, cells in section_rows:
        if len(cells) > 1:
            natural_widths.append(sum(min(c.colspan, 24) for c in cells))
    max_natural_cols = max(natural_widths) if natural_widths else max(len(cells) for _, cells in section_rows)
    max_natural_cols = max(1, max_natural_cols)

    total_rows = len(section_rows)
    grid: Dict[Tuple[int, int], str] = {}
    occupied: set[Tuple[int, int]] = set()
    row_is_thead: List[bool] = []
    max_col_seen = 0

    # Compute end row index for each contiguous section (needed for HTML5 rowspan="0")
    section_end: List[int] = [total_rows] * total_rows
    i = 0
    while i < total_rows:
        sec_name = section_rows[i][0]
        j = i + 1
        while j < total_rows and section_rows[j][0] == sec_name:
            j += 1
        for k in range(i, j):
            section_end[k] = j
        i = j

    for r_idx, (sec_name, cells) in enumerate(section_rows):
        row_is_thead.append(sec_name == "thead" or all(c.is_header for c in cells))
        c_idx = 0
        for cell in cells:
            while (r_idx, c_idx) in occupied:
                c_idx += 1
            eff_cs = cell.colspan
            if len(cells) == 1 and eff_cs > max_natural_cols:
                eff_cs = max_natural_cols
            eff_rs = (section_end[r_idx] - r_idx) if cell.rowspan == 0 else min(cell.rowspan, total_rows - r_idx)
            eff_rs = max(1, eff_rs)

            val = clean_cell_text(cell.text, clean_numbers=clean_numbers)
            for dr in range(eff_rs):
                for dc in range(eff_cs):
                    rr, cc = r_idx + dr, c_idx + dc
                    occupied.add((rr, cc))
                    if dr == 0 and dc == 0:
                        grid[(rr, cc)] = val
                    else:
                        # In multi-row headers when flatten_headers is enabled, repeating horizontal parent labels
                        # makes parent > child joining crisp (e.g., "Q4 2026 > Revenue", "Q4 2026 > Cost")
                        should_fill = repeat_merged or (flatten_headers and row_is_thead[r_idx] and dr == 0)
                        grid[(rr, cc)] = val if should_fill else ""
                    if cc + 1 > max_col_seen:
                        max_col_seen = cc + 1
            c_idx += eff_cs

    matrix: List[List[str]] = [
        [grid.get((r, c), "") for c in range(max_col_seen)]
        for r in range(total_rows)
    ]

    if flatten_headers and len(matrix) >= 2:
        hdr_count = 0
        while hdr_count < len(matrix) and row_is_thead[hdr_count]:
            hdr_count += 1
        if hdr_count >= 2:
            merged_hdr: List[str] = []
            for c in range(max_col_seen):
                parts: List[str] = []
                for r in range(hdr_count):
                    v = matrix[r][c].strip()
                    if v and (not parts or parts[-1] != v):
                        parts.append(v)
                merged_hdr.append(" > ".join(parts))
            matrix = [merged_hdr] + matrix[hdr_count:]

    return matrix


def parse_html_tables(
    html_text: str,
    repeat_merged: bool = False,
    clean_numbers: bool = False,
    flatten_headers: bool = False,
) -> List[List[List[str]]]:
    parser = _HTMLAndARIATableParser()
    parser.feed(html_text or "")
    parser.close()
    return [
        reconstruct_2d_matrix(
            tbl,
            repeat_merged=repeat_merged,
            clean_numbers=clean_numbers,
            flatten_headers=flatten_headers,
        )
        for tbl in parser.tables
    ]


def export_matrix(
    matrix: List[List[str]],
    fmt: str = "csv",
    utf8_bom: bool = False,
    formula_guard: bool = True,
) -> str:
    if not matrix:
        return ""
    fmt_low = fmt.lower().strip()
    cols = max(len(r) for r in matrix)
    padded = [r + [""] * (cols - len(r)) for r in matrix]

    if fmt_low in ("csv", "tsv"):
        delim = "\t" if fmt_low == "tsv" else ","
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=delim, lineterminator="\n")
        for r in padded:
            writer.writerow([guard_csv_formula(cell, enabled=formula_guard) for cell in r])
        out = buf.getvalue()
        return (UTF8_BOM + out) if (utf8_bom and fmt_low == "csv") else out

    if fmt_low in ("md", "markdown", "gfm"):
        def esc_md(s: str) -> str:
            return s.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")

        header = padded[0]
        body = padded[1:]
        aligns: List[str] = []
        for c in range(cols):
            non_empty = [row[c].strip() for row in body if row[c].strip()]
            is_num_col = bool(non_empty) and all(NUMERIC_ALIGN_RE.match(v.replace(",", "")) for v in non_empty)
            aligns.append("---:" if is_num_col else "---")
        lines = [
            "| " + " | ".join(esc_md(h) for h in header) + " |",
            "| " + " | ".join(aligns) + " |",
        ]
        for r in body:
            lines.append("| " + " | ".join(esc_md(v) for v in r) + " |")
        return "\n".join(lines) + "\n"

    if fmt_low == "json":
        raw_headers = padded[0]
        seen: Dict[str, int] = {}
        headers: List[str] = []
        for idx, h in enumerate(raw_headers):
            base_h = h.strip() or f"col_{idx + 1}"
            cnt = seen.get(base_h, 0) + 1
            seen[base_h] = cnt
            headers.append(base_h if cnt == 1 else f"{base_h}_{cnt}")
        records = [
            {headers[c]: row[c] for c in range(cols)}
            for row in padded[1:]
        ]
        return json.dumps(records, ensure_ascii=False, indent=2) + "\n"

    raise ValueError(f"Unsupported export format: {fmt}")


class CleanTableCLITests(unittest.TestCase):
    SAMPLE_MERGED_HTML = """
    <table>
      <thead>
        <tr>
          <th rowspan="2">Region</th>
          <th colspan="2">Q4 2026 Settlement</th>
          <th rowspan="2">SKU</th>
        </tr>
        <tr>
          <th>Gross</th>
          <th>Adjustment</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td rowspan="2">EU-DE</td>
          <td>1.234,56 €</td>
          <td>($45,230.50)</td>
          <td>00419</td>
        </tr>
        <tr>
          <td>€ 850,00</td>
          <td>=CMD|' /C calc'!A0</td>
          <td>2026.12.11</td>
        </tr>
        <tr>
          <td colspan="99">Footer Summary Banner</td>
        </tr>
      </tbody>
    </table>
    """

    def test_01_merged_2d_matrix_and_repeat_fill(self) -> None:
        tables = parse_html_tables(self.SAMPLE_MERGED_HTML, repeat_merged=True, clean_numbers=True, flatten_headers=True)
        self.assertEqual(len(tables), 1)
        m = tables[0]
        self.assertEqual(m[0], ["Region", "Q4 2026 Settlement > Gross", "Q4 2026 Settlement > Adjustment", "SKU"])
        self.assertEqual(m[1], ["EU-DE", "1234.56", "-45230.50", "00419"])
        self.assertEqual(m[2], ["EU-DE", "850.00", "=CMD|' /C calc'!A0", "2026.12.11"])
        # Banner colspan="99" clamped to 4 natural columns (no 99-column explosion!)
        self.assertEqual(len(m[3]), 4)
        self.assertEqual(m[3][0], "Footer Summary Banner")

    def test_02_utf8_bom_csv_and_formula_guard(self) -> None:
        m = parse_html_tables(self.SAMPLE_MERGED_HTML, repeat_merged=True, clean_numbers=True)[0]
        csv_out = export_matrix(m, fmt="csv", utf8_bom=True, formula_guard=True)
        self.assertTrue(csv_out.startswith(UTF8_BOM))
        # Negative float -45230.50 must NOT be single-quote mangled, whereas =CMD payload MUST be neutralized
        self.assertIn("-45230.50", csv_out)
        self.assertNotIn("'-45230.50", csv_out)
        self.assertIn("'=CMD|", csv_out)

    def test_03_gfm_markdown_and_aria_grid_and_rowspan_zero(self) -> None:
        aria_html = """
        <div role="grid">
          <div role="row"><div role="columnheader">Service</div><div role="columnheader">Net USD</div></div>
          <div role="row"><div role="gridcell" aria-rowspan="0">Core</div><div role="gridcell">$1,250.00</div></div>
          <div role="row"><div role="gridcell">$980.25</div></div>
        </div>
        """
        m = parse_html_tables(aria_html, repeat_merged=True, clean_numbers=True)[0]
        self.assertEqual(m[1], ["Core", "1250.00"])
        self.assertEqual(m[2], ["Core", "980.25"])
        md = export_matrix(m, fmt="markdown")
        self.assertIn("| --- | ---: |", md)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="100% Offline HTML Table (rowspan/colspan) & ARIA Grid -> CSV / TSV / GFM Markdown / JSON Converter"
    )
    ap.add_argument("input", nargs="?", default="-", help="Input HTML file path or '-' for stdin")
    ap.add_argument("-f", "--format", choices=["csv", "tsv", "markdown", "md", "json"], default="csv")
    ap.add_argument("-t", "--table-index", type=int, default=0, help="0-based table index to export (default: 0)")
    ap.add_argument("--repeat-merged", action="store_true", help="Repeat merged rowspan/colspan parent values for SQL/Pivot")
    ap.add_argument("--flatten-headers", action="store_true", help="Join multi-row <thead> headers with ' > '")
    ap.add_argument("--clean-numbers", action="store_true", help="Normalize US/EU/Asian currency & accounting parentheses")
    ap.add_argument("--bom", action="store_true", help="Prepend UTF-8 BOM (0xEF 0xBB 0xBF) for Excel CSV compatibility")
    ap.add_argument("--no-formula-guard", action="store_true", help="Disable CSV/TSV '=CMD' formula injection guard")
    ap.add_argument("-o", "--output", default="", help="Write output to file instead of stdout")
    ap.add_argument("--selftest", action="store_true", help="Run built-in offline unit tests")
    args = ap.parse_args(argv)

    if args.selftest:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(CleanTableCLITests)
        res = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
        if not res.wasSuccessful():
            return 1
        print(f"[SELFTEST PASS] html-table-colspan-csv-markdown v{VERSION} (Python stdlib, 0 API keys, 0 network calls)")
        return 0

    if args.input == "-":
        html_raw = sys.stdin.read()
    else:
        html_raw = Path(args.input).read_text(encoding="utf-8", errors="replace")

    tables = parse_html_tables(
        html_raw,
        repeat_merged=args.repeat_merged,
        clean_numbers=args.clean_numbers,
        flatten_headers=args.flatten_headers,
    )
    if not tables:
        sys.stderr.write("Error: No HTML <table> or ARIA grid found in input.\n")
        return 2
    if args.table_index < 0 or args.table_index >= len(tables):
        sys.stderr.write(f"Error: Table index {args.table_index} out of range (found {len(tables)} tables).\n")
        return 2

    rendered = export_matrix(
        tables[args.table_index],
        fmt=args.format,
        utf8_bom=args.bom,
        formula_guard=not args.no_formula_guard,
    )
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
