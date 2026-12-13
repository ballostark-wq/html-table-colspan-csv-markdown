# html-table-colspan-csv-markdown

**100% Free & Offline Local Open-Source CLI & Library (`MIT` License · No API Key Required · Zero Dependencies · Zero Telemetry)**

Deterministic 2D coordinate matrix parser that converts complex HTML `<table>` markup and ARIA grids (`role="grid"`, `role="treegrid"`)—including nested `rowspan`, `colspan`, `rowspan="0"`, and multi-level `<thead>` headers—into clean **UTF-8 BOM Excel CSV**, **Google Sheets TSV**, **Notion / GitHub GFM Markdown**, or **JSON**.

- **Zero External Dependencies**: Runs out-of-the-box on **Python 3.9+ (`stdlib` only)** or **Node.js 18+ (`stdlib` ESM only)**. No `pip install`, no `npm install`, no `lxml`/`beautifulsoup4`/`cheerio`.
- **Zero Network Calls & Zero API Keys**: 100% local execution for confidential ERP ledgers, tax tables, and banking exports.

---


## Instant Zero-Install Execution (`npx` · `uvx` · `pip` — Zero Dependencies)

Run directly from GitHub without cloning or installing any third-party packages:

```bash
# Node.js 18+ (Zero-install one-liner via npx)
npx --yes github:ballostark-wq/html-table-colspan-csv-markdown --selftest

# Python 3.9+ (Install CLI globally via pipx / uv / pip directly from Git)
pip install git+https://github.com/ballostark-wq/html-table-colspan-csv-markdown.git
html-table-convert --selftest
```

> **Need a Zero-Install Browser GUI, Chrome Extension, or Hosted REST API for Non-CLI Teammates?**
> Companion Pro Edition: **[https://cleantable-pro.pages.dev](https://cleantable-pro.pages.dev)** — *Official MV3 Chrome Extension (1-Click Live Logged-In ERP/Intranet Table Extraction) + Bulk Web Studio ($12 Lifetime)*. (This CLI repository itself remains 100% free, offline, and MIT-licensed forever.)

## 3-Second Quickstart (No Setup, No Key)

```bash
git clone https://github.com/ballostark-wq/html-table-colspan-csv-markdown.git
cd html-table-colspan-csv-markdown

# 1. Run built-in offline unit tests (Python 3 or Node.js)
python3 cleantable_cli.py --selftest
node bin/html-table-convert.mjs --selftest

# 2. Convert a multi-header rowspan/colspan financial HTML table to GFM Markdown
python3 cleantable_cli.py fixtures/merged-financial-ledger.html \
  --repeat-merged --flatten-headers --clean-numbers --format markdown

# 3. Export Excel-safe UTF-8 BOM CSV with SQL/Pivot repeat-fill & formula-injection guard
python3 cleantable_cli.py fixtures/merged-financial-ledger.html \
  --repeat-merged --flatten-headers --clean-numbers --bom --format csv > ledger.csv

# 4. Pipe HTML directly from stdin (Node.js or Python)
cat fixtures/merged-financial-ledger.html | node bin/html-table-convert.mjs --repeat-merged --format json
```

### Example Output (`--repeat-merged --flatten-headers --clean-numbers --format markdown`)

```markdown
| Cost Center | Account SKU | Q4 2026 Ledger > Gross Billed | Q4 2026 Ledger > Credit / Adjustment | Settlement Date |
| --- | ---: | ---: | ---: | --- |
| EMEA-Berlin | 00419 | 12450.80 | -1250.50 | 2026.12.10 |
| EMEA-Berlin | 00892 | 3120.00 | 0.00 | 2026.12.11 |
| US-West | 00901 | 48920.50 | -2410.00 | 2026-12-11 |
```

---

## Core Offline Capabilities

| Capability | Details |
| :--- | :--- |
| **2D Occupancy Matrix (`rowspan` / `colspan`)** | Tracks `(row, col)` occupancy masks across nested merges, HTML5 `rowspan="0"` section spans, and clamps malformed banner `colspan="99"` attributes. |
| **SQL / Pivot Repeat-Fill (`--repeat-merged`)** | Propagates merged parent values across child rows/columns so exported CSVs are immediately ready for `GROUP BY`, `pandas`, or Excel PivotTables. |
| **Multi-Header Flattening (`--flatten-headers`)** | Collapses 2–3 row `<thead>` hierarchies into `Parent > Child` column names for GFM Markdown and JSON object keys. |
| **Global Accounting Number Sanitizer (`--clean-numbers`)** | Converts `12.450,80 €` → `12450.80`, `($2,410.00)` → `-2410.00`, `₩1,250,000` → `1250000` while preserving leading-zero SKUs (`00419`) and dates (`2026.12.10`). |
| **CSV Formula Injection Guard & Excel UTF-8 BOM** | Neutralizes `=CMD`, `+`, `-`, `@` spreadsheet injection payloads without corrupting negative numbers (`-1250.50`), and prepends `\uFEFF` via `--bom`. |

---

## Library Usage (Python & Node.js)

```python
from cleantable_cli import parse_html_tables, export_matrix

tables = parse_html_tables(html_string, repeat_merged=True, clean_numbers=True, flatten_headers=True)
markdown_str = export_matrix(tables[0], fmt="markdown")
excel_csv = export_matrix(tables[0], fmt="csv", utf8_bom=True)
```

```javascript
import { parseHtmlTables, exportMatrix } from "./bin/html-table-convert.mjs";

const [matrix] = parseHtmlTables(htmlString, { repeatMerged: true, cleanNumbers: true, flattenHeaders: true });
const csv = exportMatrix(matrix, { format: "csv", bom: true });
```

---

## Optional Browser Extension & Visual Web Studio (Non-CLI Workflow)

This repository is and will remain **100% free, offline, and MIT-licensed** with zero API keys.
If you need **1-click visual DOM table picking directly inside live authenticated browser tabs** (Chrome, Edge, Brave, Arc) without saving HTML files to disk:

- **Official Chrome Web Store Extension (`MV3 activeTab` only)**: [CleanTable Pro — Table to Excel CSV & Notion Markdown (Merged)](https://chromewebstore.google.com/detail/cleantable-pro-table-to-c/pnlnbomogjpbdnmbejikleglnnciijjo)
- **Zero-Install Browser Playground**: [https://cleantable-pro.pages.dev](https://cleantable-pro.pages.dev) (Free local preview & small-table export; optional $12 one-time Lifetime Pro license for unlimited bulk browser exports).

---

## Remote MCP Server (Streamable HTTP · Claude Code / Cursor / Official MCP Registry)

Registry ID: **`io.github.ballostark-wq/cleantable-colspan-mcp`** (`https://cleantable-pro.pages.dev/mcp`)

Connect any MCP client directly over stateless Streamable HTTP (`zero-bytes-stateless`, free up to 15 reconstructed rows per table with no API key):

```bash
# Claude Code 1-line remote MCP setup
claude mcp add --transport http cleantable-colspan-mcp https://cleantable-pro.pages.dev/mcp
```

## License

MIT © BalloStark Labs
