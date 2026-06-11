"""views/file_manager.py  v5.0 — modern file browser

Major UI upgrades:
  - KPI strip at top
  - Sortable/searchable file table with status badges
  - Per-row Edit / Download actions
  - Bulk select + delete
  - Strong contrast, proper alignment, dark mode ready
"""
import os
import json
import re
import streamlit as st
import pandas as pd

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close,
)
from core.engine import wp, get_workspace, log


def _sz(n):
    if n < 1024:        return f"{n} B"
    if n < 1024 ** 2:   return f"{n/1024:.1f} KB"
    return f"{n/1024**2:.2f} MB"


_DATE_RE = re.compile(
    r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])"
    r"(T(0[0-9]|1[0-9]|2[0-3]):[0-5]\d:[0-5]\d)?$"
)


def _scan_json_errors(path: str) -> str:
    """Return one of: ok | warn | err."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return "err"
    if isinstance(data, list):
        return "err"
    issues = []
    if data.get("Issues"):                issues.append("invoice_issues")
    if not data.get("Id"):                 issues.append("missing_id")
    if not data.get("InvoiceNumber"):      issues.append("missing_inv_num")
    if not data.get("VendorKey"):          issues.append("missing_vendor")
    if not data.get("VendorName"):         issues.append("missing_vendor_name")
    if not data.get("Date"):               issues.append("missing_date")
    if data.get("Date") and isinstance(data["Date"], str) and not _DATE_RE.match(data["Date"]):
        issues.append("bad_date")
    for item in data.get("LineItems", []) or []:
        try:
            qty = float(item.get("Quantity", 0) or 0)
            up  = float(item.get("UnitPrice", 0) or 0)
            amt = float(item.get("Amount", 0) or 0)
            if qty == 0 or up == 0:
                continue
            if abs(qty * up - amt) > 0.05 and abs((amt / up) - qty) > 0.05:
                issues.append("lineitem_amount")
                break
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    if not issues:
        return "ok"
    if len(issues) == 1 and issues[0] == "invoice_issues":
        return "warn"
    return "err"


_STATUS = {
    "ok":   ("✅", "ok",   "#DCFCE7", "#166534"),
    "warn": ("⚠️", "warn", "#FEF3C7", "#92400E"),
    "err":  ("❌", "err",  "#FEE2E2", "#991B1B"),
}


def render():
    page_header("📁", "File Manager",
                "Browse, validate, edit, download and manage workspace files")

    ws = get_workspace()
    if not ws or not os.path.isdir(ws):
        empty_state("📂", "No workspace yet — run the pipeline first to create one.",
                    title="Workspace empty")
        return

    # ── Build master file list ─────────────────────────────────────────────
    all_rows = []
    for dirpath, dirnames, filenames in os.walk(ws):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        rel = os.path.relpath(dirpath, ws)
        rel = "/" if rel == "." else rel
        for fn in sorted(filenames):
            fp = os.path.join(dirpath, fn)
            try:
                sz = os.path.getsize(fp)
            except OSError:
                continue
            inv = vend = date = "—"
            status = "ok"
            if fn.endswith(".json"):
                status = _scan_json_errors(fp)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        obj = json.load(f)
                    if isinstance(obj, dict):
                        inv   = obj.get("InvoiceNumber", "—") or "—"
                        vend  = obj.get("VendorName",   "—") or "—"
                        date  = obj.get("Date",          "—") or "—"
                except Exception:
                    pass
            all_rows.append({
                "folder": rel, "file": fn, "size": sz,
                "invoice": inv, "vendor": vend, "date": date,
                "status": status, "path": fp,
                "ext": os.path.splitext(fn)[1].lower(),
            })

    if not all_rows:
        empty_state("📄", "Workspace is empty.")
        return

    # ── KPI strip ──────────────────────────────────────────────────────────
    kpi_row([
        {"label": "Total Files",   "value": f"{len(all_rows):,}", "icon": "📄"},
        {"label": "JSON Files",    "value": str(sum(1 for r in all_rows if r["ext"] == ".json")),
         "icon": "🗂️"},
        {"label": "Healthy",       "value": str(sum(1 for r in all_rows if r["status"] == "ok")),
         "icon": "✅"},
        {"label": "Need Attention",
         "value": str(sum(1 for r in all_rows if r["status"] in ("warn", "err"))),
         "sub": "warnings + errors", "icon": "⚠️"},
        {"label": "Total Size",    "value": _sz(sum(r["size"] for r in all_rows)),
         "icon": "💾"},
    ])

    # ── Toolbar ────────────────────────────────────────────────────────────
    card_open()
    st.markdown(
        '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">'
        '<div style="font-size:14px;font-weight:800;color:#0F172A;display:flex;align-items:center;gap:8px">'
        '🔎 Filter & Sort</div>'
        f'<div style="font-size:12px;color:#64748B;font-weight:600">{len(all_rows):,} files</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    t1, t2, t3, t4 = st.columns([3, 2, 2, 2], gap="small")
    search  = t1.text_input("🔍 Search",     key="fm_search", placeholder="file / invoice / vendor")
    f_status = t2.selectbox("Status",       ["All", "✅ Healthy", "⚠️ Warning", "❌ Error"],
                             key="fm_status")
    f_ext    = t3.selectbox("Type",         ["All"] + sorted({r["ext"] for r in all_rows}),
                             key="fm_ext")
    sort_by  = t4.selectbox("Sort by",      ["file", "invoice", "vendor", "date", "size", "status"],
                             key="fm_sort")
    card_close()

    # ── Apply filters ──────────────────────────────────────────────────────
    df = pd.DataFrame(all_rows)
    if search:
        s = search.lower()
        df = df[df.apply(
            lambda r: s in str(r["file"]).lower()
            or s in str(r["invoice"]).lower()
            or s in str(r["vendor"]).lower()
            or s in str(r["folder"]).lower(),
            axis=1)]
    if f_status != "All":
        want = {"✅ Healthy": "ok", "⚠️ Warning": "warn", "❌ Error": "err"}[f_status]
        df = df[df["status"] == want]
    if f_ext != "All":
        df = df[df["ext"] == f_ext]

    df = df.sort_values(sort_by, ascending=True).reset_index(drop=True)

    if df.empty:
        empty_state("🔍", "No files match the current filters.")
        return

    st.caption(f"Showing {len(df)} of {len(all_rows)} files")

    # ── Bulk action bar ────────────────────────────────────────────────────
    b1, b2, b3 = st.columns([1, 1, 4], gap="small")
    bulk_select_all = b1.checkbox("Select all visible", key="fm_bulk_all")
    bulk_delete = b2.button("🗑️ Delete selected", type="secondary", disabled=not bulk_select_all)
    if bulk_delete:
        deleted = 0
        for _, r in df.iterrows():
            try:
                os.remove(r["path"])
                deleted += 1
            except OSError:
                pass
        log("warn", f"Bulk-deleted {deleted} files")
        st.success(f"Deleted {deleted} file(s)", icon="✅")
        st.rerun()
    b3.caption(f"⚠️ Bulk delete is permanent — exports are recommended before delete.")

    # ── Custom HTML table ──────────────────────────────────────────────────
    html = ['<table class="gaf-filetbl"><thead><tr>',
            '<th style="width:90px">Status</th>'
            '<th>File</th><th>Folder</th><th>Invoice</th>',
            '<th>Vendor</th><th>Date</th><th style="width:80px">Size</th>',
            '</tr></thead><tbody>']
    _badge = {
        "ok":   '<span class="gaf-chip gaf-chip-ok">✓ OK</span>',
        "warn": '<span class="gaf-chip gaf-chip-warn">⚠ WARN</span>',
        "err":  '<span class="gaf-chip gaf-chip-err">✗ ERR</span>',
    }
    for _, r in df.head(60).iterrows():
        html.append(
            f'<tr>'
            f'<td>{_badge.get(r["status"], _badge["ok"])}</td>'
            f'<td><span class="gaf-fname">{r["file"]}</span></td>'
            f'<td><span class="gaf-folder">{r["folder"]}</span></td>'
            f'<td>{r["invoice"]}</td>'
            f'<td>{r["vendor"]}</td>'
            f'<td>{r["date"]}</td>'
            f'<td><span style="color:#64748B;font-size:12px">{_sz(r["size"])}</span></td>'
            f'</tr>'
        )
    html.append('</tbody></table>')
    st.markdown("\n".join(html), unsafe_allow_html=True)

    # ── Per-row actions for first 12 visible rows ──────────────────────────
    divider()
    section_title("🛠 Quick Actions")
    st.caption("Edit, download or delete individual files. Showing first 12 rows.")
    for _, r in df.head(12).iterrows():
        c1, c2, c3, c4, c5 = st.columns([5, 1, 1, 1, 1], gap="small")
        c1.markdown(
            f'<div style="display:flex;align-items:center;gap:8px;padding:4px 0">'
            f'{_badge.get(r["status"], _badge["ok"])}'
            f'<code style="font-size:12px;color:#0F172A;font-weight:600">{r["file"]}</code>'
            f'<span style="color:#94A3B8;font-size:11px">{r["folder"]}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        if r["ext"] == ".json" and c2.button("✏️", key=f"fm_edit_{r['path']}", help="Edit", type="secondary"):
            st.session_state["edit_target"] = r["path"]
            st.session_state["current_page"] = "json_editor"
            st.rerun()
        try:
            with open(r["path"], "rb") as f:
                data = f.read()
            c3.download_button("⬇", data=data, file_name=r["file"],
                               mime="application/octet-stream", key=f"fm_dl_{r['path']}",
                               help="Download", type="secondary")
        except Exception:
            c3.button("⬇", key=f"fm_dn_{r['path']}", disabled=True)
        if c4.button("👁", key=f"fm_v_{r['path']}", help="Preview", type="secondary"):
            st.session_state["edit_target"] = r["path"]
            st.session_state["current_page"] = "json_editor"
            st.rerun()
        if c5.button("🗑", key=f"fm_rm_{r['path']}", help="Delete", type="secondary"):
            try:
                os.remove(r["path"])
                log("warn", f"Deleted {r['file']}")
                st.success(f"Deleted {r['file']}", icon="✅")
                st.rerun()
            except OSError as e:
                st.error(f"Could not delete: {e}")

    # ── Upload area ────────────────────────────────────────────────────────
    divider()
    card_open()
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">'
        '<span style="font-size:14px">📤</span>'
        '<span style="font-size:14px;font-weight:800;color:#0F172A">Upload additional files to workspace</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    extras = st.file_uploader("extras", type=["json", "csv", "xlsx"],
                              accept_multiple_files=True,
                              label_visibility="collapsed", key="fm_up")
    if extras:
        for f in extras:
            dest = wp(f.name)
            with open(dest, "wb") as out:
                out.write(f.read())
            log("info", f"Uploaded: {f.name}")
        st.success(f"Uploaded {len(extras)} file(s)", icon="✅")
        st.rerun()
    card_close()
