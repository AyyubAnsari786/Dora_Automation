# Dora Workflow Automation Dashboard  v3.0

## Quick Start

```bash
# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run
streamlit run app.py
```
Opens at **http://localhost:8501**

---

## Project Structure

```
dora_app/
├── app.py                    ← Entry point
├── requirements.txt
├── README.md
├── core/
│   ├── __init__.py
│   └── engine.py             ← All 8 scripts + helpers
└── views/
    ├── __init__.py
    ├── pipeline.py           ← Main workflow
    ├── json_editor.py        ← VS Code-style editor
    ├── csv_editor.py         ← Excel-style editor
    ├── file_manager.py       ← Browse workspace files
    ├── checklist.py          ← 45-keyword validator
    ├── script_manager.py     ← Run all 8 scripts
    └── logs.py               ← Activity log
```

> **Note:** The folder is named `views/` (not `pages/`) so Streamlit does NOT
> auto-generate its own navigation. All routing is handled by the custom sidebar.

---

## Workflow

```
1. Upload batch JSON
2. Run New Dora Script  → output_json_files/  (one JSON per invoice)
3. Run Spaces Script   → fix string-typed numeric fields
4. Run Validate Dates  → report bad Date formats
5. Run Previous Script → copy PreviousUnpaidBalance files → filtered_jsons/
6. Run LineItem Check  → verify Qty × UnitPrice ≈ Amount (±0.05)
7. (Optional) VendorKey Replace, Files Move, Invoice Link Finding
8. Combine JSON        → combined_output.json
9. Checklist           → validate 45 keywords
10. Download ZIP
```

---

## All 8 Scripts

| # | Script | Function |
|---|--------|----------|
| 1 | New Dora Script | Parse batch JSON → individual files |
| 2 | Spaces Script | Fix string-typed numeric fields |
| 3 | Validate Dates | Check YYYY-MM-DD format |
| 4 | Previous Balance | Flag PreviousUnpaidBalance |
| 5 | Line Item Amount | Qty × UnitPrice = Amount check |
| 6 | VendorKey Replace | Replace VendorKey values |
| 7 | Files Move Script | Move files by prefix |
| 8 | Invoice Link Finding | Find invoice rows in CSV |

---

## Fixes in v3.0

- ✅ `views/` folder prevents Streamlit auto-nav hijack
- ✅ All DataFrame columns cast to `str` → no Arrow/pyarrow errors
- ✅ `use_container_width` deprecation warnings resolved
- ✅ Full CSS visibility — all text dark on light background
- ✅ VendorKey Replace, Files Move, Invoice Link Finding added
- ✅ Checklist expanded to 45 keywords
- ✅ Custom script runner with test mode

## Deploying to Render

This repository is ready to deploy on Render.

1. Connect your GitHub repo to Render.
2. Use the `render.yaml` manifest to create a Python web service.
3. Render will install dependencies from `requirements.txt`.
4. The start command is:

```bash
streamlit run app.py --server.port $PORT --server.enableCORS false --server.headless true
```

Render will launch the Streamlit app on the assigned port.
