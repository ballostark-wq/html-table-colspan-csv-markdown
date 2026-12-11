# 2D Virtual Occupancy Matrix Specification for Merged HTML Tables

## Why Naive `<tr>/<td>` Scrapers Fail on Real ERP & Financial Tables
1. **Column Shift Bug**: When row `r` contains `<td rowspan="2">EMEA-Berlin</td>`, row `r+1` omits that `<td>` in the HTML DOM. Naive row-by-row scrapers shift every column in row `r+1` one position to the left, corrupting financial amounts into date or SKU columns.
2. **GFM Markdown Incompatibility**: GitHub Flavored Markdown (GFM), Notion, and Obsidian tables do not support `rowspan` or `colspan`. Multi-row `<thead>` hierarchies must be projected onto a deterministic 2D grid (and optionally flattened with `Parent > Child` breadcrumbs).
3. **HTML5 `rowspan="0"` & Banner `colspan="99"`**: HTML5 specifies that `rowspan="0"` spans until the end of the current table section (`<thead>`, `<tbody>`, `<tfoot>`), while legacy ERP exports frequently emit `<td colspan="99">` footer banners that explode naive matrix builders into 99 empty columns.
4. **Excel UTF-8 BOM & Formula Injection**: Microsoft Excel on Windows/macOS garbles non-ASCII characters (`€`, `₩`, umlauts, CJK) unless the CSV begins with `0xEF 0xBB 0xBF` (`\uFEFF`), and spreadsheets execute untrusted cell values starting with `=`, `+`, `-`, or `@` unless neutralized (`'=CMD...`) while preserving genuine signed numbers (`-45230.50`).

`cleantable_cli.py` and `bin/html-table-convert.mjs` implement all four safeguards offline using only standard libraries.
