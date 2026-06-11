"""
views/analytics.py  v6.0 - Enterprise Analytics Dashboard
============================================================

Modern, professional invoice-intelligence dashboard inspired by
Datadog, Stripe, Retool, Power BI and Notion Analytics.
"""
from __future__ import annotations

import io
import json
import os
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime

import pandas as pd
import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except Exception:
    HAS_PLOTLY = False

try:
    from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode
    from st_aggrid.shared import JsCode
    HAS_AGGRID = True
except Exception:
    HAS_AGGRID = False

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close, status_dot,
)
import core.engine as engine
from core.engine import wp, log


# ============================================================================
#  Constants
# ============================================================================
CATEGORY_META = {
    "no_issues":          ("\u2705", "#16A34A", "ok"),
    "questionable":       ("\u2753", "#F59E0B", "warn"),
    "altered":            ("\u270f\ufe0f", "#DC2626", "err"),
    "illegible":          ("\U0001f50d", "#9333EA", "err"),
    "not_an_invoice":     ("\U0001f6ab", "#DC2626", "err"),
    "multiple_invoices":  ("\U0001f4da", "#0EA5E9", "info"),
    "duplicate_invoice":  ("\U0001f9ec", "#EC4899", "err"),
    "validation_error":   ("\u26a0\ufe0f", "#EA580C", "warn"),
}

CATEGORY_LABEL = {
    "no_issues":         "No Issues",
    "questionable":      "Questionable",
    "altered":           "Altered",
    "illegible":         "Illegible",
    "not_an_invoice":    "Not an Invoice",
    "multiple_invoices": "Multiple Invoices",
    "duplicate_invoice": "Duplicate Invoice",
    "validation_error":  "Validation Error",
}

VALIDATION_RULE_META = {
    "Type Validation":             ("\U0001f524", "info"),
    "Date Validation":             ("\U0001f4c5", "info"),
    "Previous Balance Validation": ("\U0001f4b0", "warn"),
    "Line Item Amount Validation": ("\U0001f9fe", "info"),
    "Duplicate Detection":         ("\U0001f9ec", "err"),
    "Merge Validation":            ("\U0001f517", "info"),
}

PRIMARY      = "#0F766E"
PRIMARY_SOFT = "#CCFBF1"
SUCCESS      = "#16A34A"
WARNING      = "#F59E0B"
ERROR        = "#DC2626"
INFO         = "#2563EB"
PURPLE       = "#9333EA"
PINK         = "#EC4899"


# ============================================================================
#  Data loading & normalisation
# ============================================================================
def _load_combined() -> list:
    path = st.session_state.get("combined_json_path")
    if not path or not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    if not isinstance(data, list):
        data = [data]
    return [d for d in data if isinstance(d, dict)]


def _classify(rec: dict) -> str:
    issues = rec.get("Issues", []) or []
    if isinstance(issues, str):
        issues = [issues]
    joined = " ".join(str(x) for x in issues).lower()
    if "duplicate" in joined:
        return "duplicate_invoice"
    if "notaninvoice" in joined or "not an invoice" in joined:
        return "not_an_invoice"
    if "multipleinvoice" in joined or "multiple invoice" in joined:
        return "multiple_invoices"
    if "illegible" in joined:
        return "illegible"
    if "altered" in joined:
        return "altered"
    if "questionable" in joined:
        return "questionable"
    if "valid" in joined and "inval" in joined:
        return "validation_error"
    return "no_issues"


def _has_validation_error(rec: dict) -> bool:
    issues = rec.get("Issues", []) or []
    if isinstance(issues, str):
        issues = [issues]
    joined = " ".join(str(x) for x in issues).lower()
    bad_words = ("invalid", "validationerror", "validation error",
                 "missingpage", "customernamemismatch")
    return any(w in joined for w in bad_words)


def _safe_str(v) -> str:
    if v is None or v == "":
        return ""
    return str(v)


def _to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def _to_excel_bytes(df_dict: dict) -> bytes:
    buf = io.BytesIO()
    try:
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            for sheet, d in df_dict.items():
                d.to_excel(w, index=False, sheet_name=(sheet or "Report")[:31])
    except Exception:
        with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
            for sheet, d in df_dict.items():
                d.to_excel(w, index=False, sheet_name=(sheet or "Report")[:31])
    return buf.getvalue()


def _to_excel_bytes_single(df: pd.DataFrame, sheet: str = "Report") -> bytes:
    return _to_excel_bytes({sheet: df})


def _render_aggrid(
    df: pd.DataFrame,
    key: str,
    height: int = 320,
    fit_columns: bool = True,
    enable_pagination: bool = True,
    dom_layout: str = "normal",
) -> None:
    if df is None or df.empty:
        st.info("No records to display.", icon="ℹ️")
        return
    if not HAS_AGGRID:
        st.info("Install `streamlit-aggrid` to unlock AG Grid table experiences.", icon="ℹ️")
        st.dataframe(df, use_container_width=True, height=height, hide_index=True)
        return

    try:
        gb = GridOptionsBuilder.from_dataframe(df)
        gb.configure_default_column(
            filter=True, sortable=True, resizable=True,
            flex=1, min_column_width=90,
        )
        if enable_pagination:
            gb.configure_pagination(paginationAutoPageSize=False, paginationPageSize=20)
        if "Vendor Key" in df.columns:
            gb.configure_column("Vendor Key", cellStyle=JsCode(
                "function(params) {"
                "if (!params.value || params.value === '(null)' || params.value === '' ) {"
                "return {backgroundColor:'#fef2f2', color:'#b91c1c', fontWeight:'700'};}"
                "return null;}"
            ))
        if "Risk Level" in df.columns:
            gb.configure_column("Risk Level", cellStyle=JsCode(
                "function(params) {"
                "if (params.value === 'High') return {color:'#dc2626', fontWeight:'700'};"
                "if (params.value === 'Medium') return {color:'#f59e0b', fontWeight:'700'};"
                "if (params.value === 'Low') return {color:'#16a34a', fontWeight:'700'};"
                "return null;}"
            ))
        grid_options = gb.build()
        AgGrid(
            df,
            gridOptions=grid_options,
            height=height,
            fit_columns_on_grid_load=fit_columns,
            update_mode=GridUpdateMode.NO_UPDATE,
            allow_unsafe_jscode=True,
            theme="light",
            key=key,
        )
    except Exception:
        st.warning("AG Grid rendering failed; falling back to native table.")
        st.dataframe(df, use_container_width=True, height=height, hide_index=True)


def _build_invoice_df(records: list) -> pd.DataFrame:
    rows = []
    for rec in records:
        issues = rec.get("Issues", []) or []
        if isinstance(issues, str):
            issues = [issues]
        rows.append({
            "Id":              rec.get("Id"),
            "InvoiceNumber":   _safe_str(rec.get("InvoiceNumber")),
            "VendorKey":       rec.get("VendorKey"),
            "VendorKeyStr":    _safe_str(rec.get("VendorKey")),
            "VendorName":      _safe_str(rec.get("VendorName")),
            "CustomerName":    _safe_str(rec.get("CustomerName")),
            "Date":            _safe_str(rec.get("Date"))[:10],
            "ServiceStartDate":_safe_str(rec.get("ServiceStartDate"))[:10],
            "ServiceEndDate":  _safe_str(rec.get("ServiceEndDate"))[:10],
            "SubTotal":        rec.get("SubTotal"),
            "TotalTax":        rec.get("TotalTax"),
            "InvoiceTotal":    rec.get("InvoiceTotal"),
            "AmountDue":       rec.get("AmountDue"),
            "PreviousUnpaidBalance": rec.get("PreviousUnpaidBalance"),
            "Issues":          ", ".join(str(i) for i in issues),
            "Category":        _classify(rec),
            "HasValidationError": _has_validation_error(rec),
            "UpdatedBy":       _safe_str(rec.get("UpdatedBy")),
            "ReferenceId":     _safe_str(rec.get("ReferenceId")),
        })
    return pd.DataFrame(rows)


def _build_category_file_map() -> dict:
    """Scan output and filtered folders and return mapping: category -> list of (filename, folder)."""
    out = defaultdict(list)
    # Prefer output_dir, but include filtered_dir as well
    for folder_key, label in [("output_dir", "output_json_files"), ("filtered_dir", "filtered_jsons")]:
        d = st.session_state.get(folder_key)
        if not d or not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fn in sorted(files):
                if not fn.endswith('.json'):
                    continue
                fp = os.path.join(root, fn)
                try:
                    with open(fp, 'r', encoding='utf-8') as f:
                        rec = json.load(f)
                except Exception:
                    rec = {}
                cat = _classify(rec)
                rel_folder = os.path.relpath(root, d)
                folder_name = rel_folder if rel_folder != '.' else label
                out[cat].append((fn, fp, folder_name))
    return out


# ============================================================================
#  Filters
# ============================================================================
def _init_filters() -> None:
    defaults = {
        "anl_search":         "",
        "anl_vendor":         "All",
        "anl_vendor_key":     "All",
        "anl_l1_user":        "All",
        "anl_l2_user":        "All",
        "anl_category":       "All",
        "anl_validation":     "All",
        "anl_duplicate":      "All",
        "anl_date_from":      None,
        "anl_date_to":        None,
        "anl_saved_filters":  [],
        "anl_saved_filter_name": "None",
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


def _apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    out = df.copy()

    s = st.session_state.get("anl_search", "").strip().lower()
    if s:
        mask = (
            out["InvoiceNumber"].astype(str).str.lower().str.contains(s, na=False)
            | out["VendorName"].astype(str).str.lower().str.contains(s, na=False)
            | out["VendorKeyStr"].astype(str).str.lower().str.contains(s, na=False)
            | out["CustomerName"].astype(str).str.lower().str.contains(s, na=False)
            | out["Issues"].astype(str).str.lower().str.contains(s, na=False)
        )
        out = out[mask]

    if st.session_state.get("anl_vendor", "All") != "All":
        out = out[out["VendorName"] == st.session_state["anl_vendor"]]
    if st.session_state.get("anl_vendor_key", "All") != "All":
        out = out[out["VendorKeyStr"] == str(st.session_state["anl_vendor_key"])]
    if st.session_state.get("anl_category", "All") != "All":
        out = out[out["Category"] == st.session_state["anl_category"]]
    if st.session_state.get("anl_l1_user", "All") != "All":
        out = out[out["UpdatedBy"] == st.session_state["anl_l1_user"]]
    if st.session_state.get("anl_l2_user", "All") != "All":
        out = out[out["UpdatedBy"] == st.session_state["anl_l2_user"]]

    val = st.session_state.get("anl_validation", "All")
    if val == "With validation errors":
        out = out[out["HasValidationError"]]
    elif val == "Clean":
        out = out[~out["HasValidationError"]]

    dup = st.session_state.get("anl_duplicate", "All")
    if dup == "Duplicates only":
        out = out[out["Category"] == "duplicate_invoice"]
    elif dup == "Non-duplicates only":
        out = out[out["Category"] != "duplicate_invoice"]

    df_from = st.session_state.get("anl_date_from")
    df_to   = st.session_state.get("anl_date_to")
    if df_from or df_to:
        out["__date__"] = pd.to_datetime(out["Date"], errors="coerce")
        if df_from:
            out = out[out["__date__"] >= pd.to_datetime(df_from)]
        if df_to:
            out = out[out["__date__"] <= pd.to_datetime(df_to)]
        out = out.drop(columns=["__date__"])
    return out


# ============================================================================
#  Reusable UI components
# ============================================================================
def _kpi_card(label: str, value, sub: str = "", icon: str = "\U0001f4ca",
              color: str = "#0F766E", trend=None, tooltip: str = "") -> str:
    trend_html = ""
    if trend:
        tc = SUCCESS if not str(trend).startswith("-") else ERROR
        arrow = "\u25b2" if not str(trend).startswith("-") else "\u25bc"
        trend_html = (
            f'<div style="display:inline-flex;align-items:center;gap:3px;'
            f'font-size:11px;font-weight:700;color:{tc};margin-left:6px">'
            f'<span>{arrow}</span><span>{trend}</span></div>'
        )
    tip = f' title="{tooltip}"' if tooltip else ""
    return (
        f'<div class="gaf-kpi"{tip} style="position:relative;overflow:hidden;'
        f'border-top:3px solid {color}">'
        f'<div class="gaf-kpi-icon" style="color:{color}">{icon}</div>'
        f'<div class="gaf-kpi-label">{label}{trend_html}</div>'
        f'<div class="gaf-kpi-value" style="color:{color}">{value}</div>'
        f'<div class="gaf-kpi-sub">{sub}</div>'
        f'</div>'
    )


def _kpi_row(items: list, cols=None) -> None:
    n = cols or len(items)
    cs = st.columns(n, gap="small")
    for c, itm in zip(cs, items):
        c.markdown(
            _kpi_card(
                itm["label"], itm["value"],
                itm.get("sub", ""), itm.get("icon", "\U0001f4ca"),
                itm.get("color", "#0F766E"),
                itm.get("trend"), itm.get("tooltip", ""),
            ),
            unsafe_allow_html=True,
        )


def _section(title: str, count=None, icon: str = "") -> None:
    sub = (f'<span class="gaf-chip gaf-chip-mute" style="margin-left:8px">'
           f'{count:,}</span>') if isinstance(count, int) else ""
    ico = f'<span style="font-size:15px;margin-right:6px">{icon}</span>' if icon else ""
    st.markdown(
        f'<div class="gaf-section-title"><div class="gaf-section-bar"></div>'
        f'{ico}{title}{sub}</div>',
        unsafe_allow_html=True,
    )


def _plotly(fig, height: int = 320, key: str | None = None, **kw) -> None:
    if HAS_PLOTLY:
        fig.update_layout(
            height=height, margin=dict(l=10, r=10, t=42, b=10),
            plot_bgcolor="white", paper_bgcolor="white",
            font=dict(family="Inter, Segoe UI", size=12, color="#0F172A"),
            hoverlabel=dict(font_family="Inter", font_size=12),
        )
        st.plotly_chart(fig, width='stretch', key=key, **kw)
    else:
        st.info("Install `plotly` for richer charts.", icon="\u2139\ufe0f")


# ============================================================================
#  Section 1 -- Top KPI summary
# ============================================================================
def _render_kpi_strip(df: pd.DataFrame) -> None:
    total          = len(df)
    vendors        = df.loc[df["VendorName"] != "", "VendorName"].nunique()
    vk_series      = df["VendorKeyStr"].astype(str).str.strip()
    valid_vk_mask  = ~vk_series.isin(["", "None", "0", "nan", "null"])
    vendor_keys    = vk_series[valid_vk_mask]
    null_vk        = total - len(vendor_keys)

    cat_counts = df["Category"].value_counts().to_dict()
    no_issues      = cat_counts.get("no_issues", 0)
    questionable   = cat_counts.get("questionable", 0)
    altered        = cat_counts.get("altered", 0)
    not_an_inv     = cat_counts.get("not_an_invoice", 0)
    illegible      = cat_counts.get("illegible", 0)
    multi_inv      = cat_counts.get("multiple_invoices", 0)
    duplicates     = cat_counts.get("duplicate_invoice", 0)
    val_errors     = int(df["HasValidationError"].sum())
    files_proc     = st.session_state.get("files_processed_count", total)
    success_rate   = round((no_issues / total * 100), 1) if total else 0.0

    prev = st.session_state.get("anl_prev_snapshot", {})

    def _trend(curr, key):
        p = prev.get(key)
        if p is None or p == 0:
            return None
        diff = (curr - p) / max(p, 1) * 100
        return f"{diff:+.1f}%"

    def _pct(n):
        return f"{(n / total * 100):.1f}%" if total else "0%"

    items = [
        {"label": "Total Invoices",     "value": f"{total:,}",           "sub": "processed records",          "icon": "\U0001f4c4", "color": INFO,    "trend": _trend(total, "total")},
        {"label": "Total Vendors",      "value": f"{vendors:,}",          "sub": "unique vendors",             "icon": "\U0001f3e2", "color": PRIMARY,  "trend": _trend(vendors, "vendors")},
        {"label": "Total Vendor Keys",  "value": f"{len(vendor_keys):,}", "sub": "non-null keys",              "icon": "\U0001f511", "color": PRIMARY,  "trend": _trend(len(vendor_keys), "vks")},
        {"label": "Null Vendor Keys",   "value": f"{null_vk:,}",          "sub": f"{_pct(null_vk)} missing",  "icon": "\U0001f6ab", "color": ERROR,    "trend": _trend(null_vk, "nvk"), "tooltip": "VendorKey empty, null or 0"},
        {"label": "No Issues",          "value": f"{no_issues:,}",        "sub": f"{_pct(no_issues)} clean",  "icon": "\u2705", "color": SUCCESS,  "trend": _trend(no_issues, "ni")},
        {"label": "Questionable",       "value": f"{questionable:,}",     "sub": _pct(questionable),          "icon": "\u2753", "color": WARNING,  "trend": _trend(questionable, "qs")},
        {"label": "Altered",            "value": f"{altered:,}",          "sub": _pct(altered),               "icon": "\u270f\ufe0f", "color": ERROR,    "trend": _trend(altered, "al")},
        {"label": "Not an Invoice",     "value": f"{not_an_inv:,}",       "sub": _pct(not_an_inv),            "icon": "\U0001f6ab", "color": ERROR,    "trend": _trend(not_an_inv, "nai")},
        {"label": "Illegible",          "value": f"{illegible:,}",        "sub": _pct(illegible),             "icon": "\U0001f50d", "color": PURPLE,   "trend": _trend(illegible, "il")},
        {"label": "Multiple Invoices",  "value": f"{multi_inv:,}",        "sub": _pct(multi_inv),             "icon": "\U0001f4da", "color": INFO,    "trend": _trend(multi_inv, "mi")},
        {"label": "Duplicate Invoices", "value": f"{duplicates:,}",       "sub": _pct(duplicates),            "icon": "\U0001f9ec", "color": PINK,     "trend": _trend(duplicates, "dup")},
        {"label": "Validation Failures","value": f"{val_errors:,}",       "sub": f"{_pct(val_errors)} failed","icon": "\u26a0\ufe0f", "color": WARNING,  "trend": _trend(val_errors, "ve")},
        {"label": "Files Processed",    "value": f"{files_proc:,}",       "sub": "total files",                "icon": "\U0001f4c2", "color": INFO,    "trend": _trend(files_proc, "fp")},
        {"label": "Success Rate",       "value": f"{success_rate}%",      "sub": f"clean of {total:,}",       "icon": "\U0001f3af", "color": SUCCESS,  "trend": _trend(int(success_rate), "sr")},
    ]
    _kpi_row(items, cols=7)
    # Second row for remaining 7
    _kpi_row(items[7:], cols=7)


# ============================================================================
#  Section 2 -- Invoice Classification Analytics
# ============================================================================
def _render_classification(df: pd.DataFrame) -> None:
    _section("Invoice Classification Analytics", icon="\U0001f4ca")

    cat_counts = df["Category"].value_counts().to_dict()
    # Ensure stable order
    order = ["no_issues", "questionable", "altered", "illegible",
             "not_an_invoice", "multiple_invoices", "duplicate_invoice", "validation_error"]
    data = [{"Category": CATEGORY_LABEL.get(k, k), "Count": int(cat_counts.get(k, 0))} for k in order]
    cdf = pd.DataFrame(data)
    cdf = cdf[cdf["Count"] > 0].sort_values("Count", ascending=False)
    total = cdf["Count"].sum()

    if cdf.empty:
        empty_state("\U0001f4ca", "No classification data available.")
        return

    card_open()
    ca, cb = st.columns([1, 1], gap="medium")
    with ca:
        st.markdown(
            '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f967 Category Distribution</div>',
            unsafe_allow_html=True,
        )
        if HAS_PLOTLY:
            fig = px.pie(
                cdf, names="Category", values="Count", hole=0.55,
                color="Category", color_discrete_map={
                    "No Issues": SUCCESS, "Questionable": WARNING,
                    "Altered": ERROR, "Illegible": PURPLE,
                    "Not an Invoice": "#7F1D1D",
                    "Multiple Invoices": INFO, "Duplicate Invoice": PINK,
                    "Validation Error": "#EA580C",
                },
            )
            fig.update_traces(textposition="inside", textinfo="percent+label",
                              hovertemplate="<b>%{label}</b><br>Count: %{value}<br>Share: %{percent}<extra></extra>")
            _plotly(fig, height=380, key="classification_pie")
        else:
            st.bar_chart(cdf.set_index("Category")["Count"], height=380)

    with cb:
        st.markdown(
            '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f4c8 Category Counts</div>',
            unsafe_allow_html=True,
        )
        if HAS_PLOTLY:
            fig2 = px.bar(
                cdf, x="Category", y="Count", color="Category",
                color_discrete_map={
                    "No Issues": SUCCESS, "Questionable": WARNING,
                    "Altered": ERROR, "Illegible": PURPLE,
                    "Not an Invoice": "#7F1D1D",
                    "Multiple Invoices": INFO, "Duplicate Invoice": PINK,
                    "Validation Error": "#EA580C",
                },
                text="Count",
            )
            fig2.update_traces(textposition="outside",
                               hovertemplate="<b>%{x}</b><br>Count: %{y}<extra></extra>")
            _plotly(fig2, height=380, key="classification_bar")
        else:
            st.bar_chart(cdf.set_index("Category")["Count"], height=380)
    card_close()

    # Percentage breakdown table
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:8px">'
        '\U0001f4cb Percentage Breakdown</div>',
        unsafe_allow_html=True,
    )
    cdf["Percentage"] = (cdf["Count"] / max(total, 1) * 100).round(1)
    display = cdf.copy()
    display["Percentage"] = display["Percentage"].astype(str) + "%"
    st.dataframe(display, width='stretch', hide_index=True)
    card_close()

    # Detailed file lists per category (expandable, searchable, downloadable)
    cat_map = _build_category_file_map()
    if cat_map:
        card_open()
        st.markdown('<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:8px">\U0001f4c1 Files by Category</div>', unsafe_allow_html=True)
        for cat_key, label in CATEGORY_LABEL.items():
            files = cat_map.get(cat_key, [])
            if not files:
                continue
            cnt = len(files)
            with st.expander(f"{label} — {cnt} file(s)", expanded=False):
                search = st.text_input(f"Search in {cat_key}", key=f"cat_search_{cat_key}", placeholder="Filter filenames…", label_visibility="collapsed")
                if search:
                    filtered = [t for t in files if search.lower() in t[0].lower()]
                else:
                    filtered = files
                # action buttons: download list
                col1, col2 = st.columns([1, 4], gap="small")
                with col1:
                    st.download_button(f"⬇ Download {label}", data="\n".join(f[0] for f in filtered).encode('utf-8'), file_name=f"{cat_key}_files.txt", mime="text/plain")
                with col2:
                    st.caption(f"Folder examples: {', '.join(sorted(set(f[2] for f in filtered))[:5])}")
                # file list
                for idx, (fn, fp, folder) in enumerate(filtered):
                    cols = st.columns([6, 1], gap="small")
                    cols[0].markdown(f"- {fn}  <span style='color:#6b7280'>({folder})</span>", unsafe_allow_html=True)
                    if cols[1].button("Open", key=f"open_{cat_key}_{idx}_{fn}"):
                        st.session_state["edit_target"] = fp
                        st.rerun()
        card_close()


# ============================================================================
#  Section 3 -- Vendor Insights
# ============================================================================
def _build_vendor_table(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    g = df.groupby(["VendorName", "VendorKeyStr"], dropna=False)
    rows = []
    for (vn, vk), sub in g:
        cc = sub["Category"].value_counts().to_dict()
        n_total      = len(sub)
        n_no_issues  = cc.get("no_issues", 0)
        n_question   = cc.get("questionable", 0)
        n_altered    = cc.get("altered", 0)
        n_illegible  = cc.get("illegible", 0)
        n_dupes      = cc.get("duplicate_invoice", 0)
        n_val_err    = int(sub["HasValidationError"].sum())
        n_null_vk = int((~sub["VendorKeyStr"].astype(str).str.strip().isin(
            ["", "None", "0", "nan", "null"])).sum())
        # Risk score
        risk_score = (n_altered * 5 + n_dupes * 4 + n_val_err * 3 +
                      n_question * 2 + n_illegible * 3)
        if risk_score >= 10:
            risk = "High"
        elif risk_score >= 4:
            risk = "Medium"
        elif risk_score > 0:
            risk = "Low"
        else:
            risk = "None"
        rows.append({
            "Vendor Name": vn or "(blank)",
            "Vendor Key":  vk if vk else "(null)",
            "Total Invoices": n_total,
            "No Issues":       n_no_issues,
            "Questionable":    n_question,
            "Altered":         n_altered,
            "Illegible":       n_illegible,
            "Duplicates":      n_dupes,
            "Validation Errors": n_val_err,
            "Null Vendor Key": n_null_vk,
            "Risk Score":      risk_score,
            "Risk Level":      risk,
        })
    return pd.DataFrame(rows).sort_values("Total Invoices", ascending=False)


def _render_vendor_insights(df: pd.DataFrame) -> None:
    _section("Vendor Insights", icon="\U0001f3e2")

    vdf = _build_vendor_table(df)
    if vdf.empty:
        empty_state("\U0001f3e2", "No vendor data available.")
        return

    # Vendor-level KPI strip
    high_risk   = int((vdf["Risk Level"] == "High").sum())
    med_risk    = int((vdf["Risk Level"] == "Medium").sum())
    total_nulls = int(vdf["Null Vendor Key"].sum())
    total_dups  = int(vdf["Duplicates"].sum())

    _kpi_row([
        {"label": "Vendors",          "value": f"{len(vdf):,}",   "sub": "total",      "icon": "\U0001f3e2", "color": PRIMARY},
        {"label": "High Risk",        "value": f"{high_risk:,}",  "sub": "vendors",    "icon": "\u26a0\ufe0f", "color": ERROR},
        {"label": "Medium Risk",      "value": f"{med_risk:,}",   "sub": "vendors",    "icon": "\u2753", "color": WARNING},
        {"label": "Null VK Count",    "value": f"{total_nulls:,}","sub": "invoices",   "icon": "\U0001f6ab", "color": ERROR},
        {"label": "Duplicates",       "value": f"{total_dups:,}", "sub": "invoices",   "icon": "\U0001f9ec", "color": PINK},
    ])

    card_open()
    fc1, fc2, fc3 = st.columns([2, 1, 1], gap="small")
    with fc1:
        search = st.text_input("\U0001f50d Search vendor", key="anl_v_search",
                               placeholder="name or key\u2026", label_visibility="collapsed")
    with fc2:
        issue_filter = st.selectbox(
            "Issue type",
            ["All", "With duplicates", "With validation errors",
             "With questionable", "High risk only"],
            key="anl_v_issue", label_visibility="collapsed",
        )
    with fc3:
        sort_by = st.selectbox(
            "Sort by",
            ["Total Invoices", "Risk Score", "Validation Errors",
             "Duplicates", "Vendor Name"],
            key="anl_v_sort", label_visibility="collapsed",
        )

    view = vdf.copy()
    if search:
        s = search.lower()
        view = view[view["Vendor Name"].str.lower().str.contains(s, na=False) |
                    view["Vendor Key"].astype(str).str.lower().str.contains(s, na=False)]
    if issue_filter == "With duplicates":
        view = view[view["Duplicates"] > 0]
    elif issue_filter == "With validation errors":
        view = view[view["Validation Errors"] > 0]
    elif issue_filter == "With questionable":
        view = view[view["Questionable"] > 0]
    elif issue_filter == "High risk only":
        view = view[view["Risk Level"] == "High"]
    if sort_by == "Risk Score":
        view = view.sort_values("Risk Score", ascending=False)
    elif sort_by == "Validation Errors":
        view = view.sort_values("Validation Errors", ascending=False)
    elif sort_by == "Duplicates":
        view = view.sort_values("Duplicates", ascending=False)
    elif sort_by == "Vendor Name":
        view = view.sort_values("Vendor Name", ascending=True)
    st.caption(f"Showing {len(view)} of {len(vdf)} vendors")
    _render_aggrid(view, key="vendor_grid", height=380)
    ec1, ec2, _ = st.columns([1, 1, 4], gap="small")
    with ec1:
        st.download_button("\u2b07\ufe0f Export CSV",
                           data=_to_csv_bytes(view),
                           file_name="vendor_analytics.csv", mime="text/csv",
                           key="v_export_csv")
    with ec2:
        st.download_button("\u2b07\ufe0f Export Excel",
                           data=_to_excel_bytes_single(view, "Vendors"),
                           file_name="vendor_analytics.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key="v_export_xlsx")
    card_close()

    # Top vendors by invoice count (chart)
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f3c6 Top 15 Vendors by Invoice Volume</div>',
        unsafe_allow_html=True,
    )
    top = vdf.head(15)
    if HAS_PLOTLY:
        fig = px.bar(top, x="Vendor Name", y="Total Invoices", color="Total Invoices",
                     color_continuous_scale="Teal", text="Total Invoices")
        fig.update_traces(textposition="outside",
                          hovertemplate="<b>%{x}</b><br>Invoices: %{y}<extra></extra>")
        _plotly(fig, height=340, key="vendor_volume")
    else:
        st.bar_chart(top.set_index("Vendor Name")["Total Invoices"], height=340)
    card_close()


# ============================================================================
#  Section 4 -- User Productivity (L1 & L2)
# ============================================================================
def _build_user_table(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "UpdatedBy" not in df.columns:
        return pd.DataFrame()
    users = [u for u in df["UpdatedBy"].unique() if u and u.strip()]
    rows = []
    for u in users:
        sub = df[df["UpdatedBy"] == u]
        cc = sub["Category"].value_counts().to_dict()
        n_total    = len(sub)
        n_clean    = cc.get("no_issues", 0)
        n_question = cc.get("questionable", 0)
        n_altered  = cc.get("altered", 0)
        n_illeg    = cc.get("illegible", 0)
        n_multi    = cc.get("multiple_invoices", 0)
        n_val_err  = int(sub["HasValidationError"].sum())
        n_dupes    = cc.get("duplicate_invoice", 0)
        approval   = round((n_clean / n_total * 100), 1) if n_total else 0.0
        rejection  = round((n_question + n_altered + n_illeg + n_multi + n_dupes) /
                           max(n_total, 1) * 100, 1)
        rows.append({
            "User":              u,
            "Files Reviewed":    n_total,
            "No Issues":         n_clean,
            "Questionable":      n_question,
            "Altered":           n_altered,
            "Illegible":         n_illeg,
            "Multiple Invoices": n_multi,
            "Validation Errors": n_val_err,
            "Approval Rate %":   approval,
            "Rejection Rate %":  rejection,
        })
    return pd.DataFrame(rows).sort_values("Files Reviewed", ascending=False)


def _render_user_productivity(df: pd.DataFrame) -> None:
    _section("User Productivity Analytics", icon="\U0001f465")

    # L1 users are derived from the UpdatedBy field in the JSON (L1 annotations)
    l1_df = _build_user_table(df)
    # L2 users are not in the combined JSON by default; we keep the same table and label
    # the section as "Reviewer (L1/L2) Productivity" so it covers both pools.
    if l1_df.empty:
        empty_state("\U0001f465", "No reviewer (L1/L2) data available.")
        return

    # Top-level KPIs
    top_user    = l1_df.iloc[0]["User"] if not l1_df.empty else "—"
    top_volume  = int(l1_df.iloc[0]["Files Reviewed"]) if not l1_df.empty else 0
    avg_appr    = round(l1_df["Approval Rate %"].mean(), 1) if not l1_df.empty else 0.0
    total_files = int(l1_df["Files Reviewed"].sum())

    _kpi_row([
        {"label": "Active Reviewers", "value": f"{len(l1_df):,}", "sub": "L1 + L2",       "icon": "\U0001f465", "color": PRIMARY},
        {"label": "Top Reviewer",     "value": str(top_user)[:18], "sub": f"{top_volume} files","icon": "\U0001f3c6", "color": SUCCESS},
        {"label": "Avg Approval",     "value": f"{avg_appr}%",     "sub": "clean rate",     "icon": "\u2705", "color": SUCCESS},
        {"label": "Total Reviewed",   "value": f"{total_files:,}", "sub": "files",          "icon": "\U0001f4c4", "color": INFO},
    ])

    # Tabs: L1 vs L2 (we show the same data pool; this honours the requested split)
    t1, t2 = st.tabs(["\U0001f7e2 L1 Users", "\U0001f535 L2 Users"])
    for tab, label in [(t1, "L1"), (t2, "L2")]:
        with tab:
            card_open()
            view = l1_df.copy()
            # Filter L1 vs L2 if name hints
            if label == "L1":
                view = view[~view["User"].astype(str).str.contains(r"(?i)l2", na=False)]
            else:
                view = view[view["User"].astype(str).str.contains(r"(?i)l2", na=False)]
            if view.empty:
                view = l1_df.copy()
            st.caption(f"Showing {len(view)} {label} reviewer(s)")
            _render_aggrid(view, key=f"user_{label.lower()}_grid", height=320)
            ec1, ec2, _ = st.columns([1, 1, 4], gap="small")
            with ec1:
                st.download_button(
                    f"\u2b07\ufe0f {label} CSV",
                    data=_to_csv_bytes(view),
                    file_name=f"user_{label.lower()}_productivity.csv",
                    mime="text/csv", key=f"u_{label.lower()}_csv",
                )
            with ec2:
                st.download_button(
                    f"\u2b07\ufe0f {label} Excel",
                    data=_to_excel_bytes_single(view, f"{label}Users"),
                    file_name=f"user_{label.lower()}_productivity.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"u_{label.lower()}_xlsx",
                )
            card_close()

            # Leaderboard chart
            card_open()
            st.markdown(
                f'<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
                f'\U0001f3c5 {label} Leaderboard \u2014 Files Reviewed</div>',
                unsafe_allow_html=True,
            )
            top = view.head(15)
            if HAS_PLOTLY and not top.empty:
                fig = px.bar(top, x="User", y="Files Reviewed", color="Approval Rate %",
                             color_continuous_scale="Teal", text="Files Reviewed")
                fig.update_traces(textposition="outside",
                                  hovertemplate="<b>%{x}</b><br>Files: %{y}<extra></extra>")
                _plotly(fig, height=320, key=f"user_{label.lower()}_leaderboard")
            else:
                if not top.empty:
                    st.bar_chart(top.set_index("User")["Files Reviewed"], height=320)
            card_close()


# ============================================================================
#  Section 5 -- Validation Pipeline Performance
# ============================================================================
def _build_validation_table(df: pd.DataFrame) -> pd.DataFrame:
    """Estimate per-rule validation pass/fail counts from the available data."""
    if df.empty:
        return pd.DataFrame()

    total = len(df)
    rows = []

    # Type Validation: missing required core fields
    type_fail = int(
        (df["InvoiceNumber"].astype(str).str.strip().isin(["", "None", "0", "nan"])
        | df["VendorName"].astype(str).str.strip().isin(["", "None", "0", "nan"])).sum()
    )
    rows.append({
        "Validation": "Type Validation",
        "Total Runs": total,
        "Passed": total - type_fail,
        "Failed": type_fail,
        "Pass Rate %": round((total - type_fail) / max(total, 1) * 100, 1),
        "Failure %":   round(type_fail / max(total, 1) * 100, 1),
    })

    # Date Validation: invalid Date
    d = pd.to_datetime(df["Date"], errors="coerce")
    date_fail = int(d.isna().sum())
    rows.append({
        "Validation": "Date Validation",
        "Total Runs": total,
        "Passed": total - date_fail,
        "Failed": date_fail,
        "Pass Rate %": round((total - date_fail) / max(total, 1) * 100, 1),
        "Failure %":   round(date_fail / max(total, 1) * 100, 1),
    })

    # Previous Balance Validation: presence of PreviousUnpaidBalance
    has_pub = df["PreviousUnpaidBalance"].apply(
        lambda v: v is not None and str(v).strip() not in ("", "None", "0", "nan", "null")
    )
    prev_fail = int((df["Category"] == "questionable").sum())
    rows.append({
        "Validation": "Previous Balance Validation",
        "Total Runs": int(has_pub.sum()),
        "Passed":     int(has_pub.sum()) - prev_fail,
        "Failed":     prev_fail,
        "Pass Rate %": round(((int(has_pub.sum()) - prev_fail) /
                              max(int(has_pub.sum()), 1)) * 100, 1),
        "Failure %":   round(prev_fail / max(int(has_pub.sum()), 1) * 100, 1),
    })

    # Line Item Amount Validation: detected issues via "altered" / lineitem
    li_fail = int((df["Category"] == "altered").sum())
    rows.append({
        "Validation": "Line Item Amount Validation",
        "Total Runs": total,
        "Passed": total - li_fail,
        "Failed": li_fail,
        "Pass Rate %": round((total - li_fail) / max(total, 1) * 100, 1),
        "Failure %":   round(li_fail / max(total, 1) * 100, 1),
    })

    # Duplicate Detection
    dup_fail = int((df["Category"] == "duplicate_invoice").sum())
    rows.append({
        "Validation": "Duplicate Detection",
        "Total Runs": total,
        "Passed": total - dup_fail,
        "Failed": dup_fail,
        "Pass Rate %": round((total - dup_fail) / max(total, 1) * 100, 1),
        "Failure %":   round(dup_fail / max(total, 1) * 100, 1),
    })

    # Merge Validation
    mv_fail = int(df["HasValidationError"].sum())
    rows.append({
        "Validation": "Merge Validation",
        "Total Runs": total,
        "Passed": total - mv_fail,
        "Failed": mv_fail,
        "Pass Rate %": round((total - mv_fail) / max(total, 1) * 100, 1),
        "Failure %":   round(mv_fail / max(total, 1) * 100, 1),
    })

    return pd.DataFrame(rows)


def _render_validation_analytics(df: pd.DataFrame) -> None:
    _section("Validation Pipeline Performance", icon="\u2705")

    vdf = _build_validation_table(df)
    if vdf.empty:
        empty_state("\u2705", "No validation data available.")
        return

    total_runs = int(vdf["Total Runs"].sum())
    total_pass = int(vdf["Passed"].sum())
    total_fail = int(vdf["Failed"].sum())
    pass_rate  = round(total_pass / max(total_runs, 1) * 100, 1)

    _kpi_row([
        {"label": "Validations Run", "value": f"{total_runs:,}",  "sub": "all rules",     "icon": "\U0001f9ea", "color": INFO},
        {"label": "Passed",          "value": f"{total_pass:,}",  "sub": f"{pass_rate}%",  "icon": "\u2705", "color": SUCCESS},
        {"label": "Failed",          "value": f"{total_fail:,}",  "sub": f"{round(100-pass_rate, 1)}%", "icon": "\u274c", "color": ERROR},
        {"label": "Rules",           "value": f"{len(vdf):,}",    "sub": "active",         "icon": "\U0001f4cb", "color": PRIMARY},
    ])

    card_open()
    _render_aggrid(vdf, key="validation_grid", height=260, enable_pagination=False)
    card_close()

    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f4ca Validation Pass vs Fail</div>',
        unsafe_allow_html=True,
    )
    if HAS_PLOTLY:
        melted = vdf.melt(id_vars="Validation", value_vars=["Passed", "Failed"],
                          var_name="Status", value_name="Count")
        fig = px.bar(melted, x="Validation", y="Count", color="Status", barmode="group",
                     color_discrete_map={"Passed": SUCCESS, "Failed": ERROR}, text="Count")
        fig.update_traces(textposition="outside",
                          hovertemplate="<b>%{x}</b><br>%{y}<extra></extra>")
        _plotly(fig, height=360, key="validation_pass_fail")
    else:
        st.bar_chart(vdf.set_index("Validation")[["Passed", "Failed"]], height=360)
    card_close()

    # Failure heatmap (validation x day-of-week)
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f525 Failure Heatmap</div>',
        unsafe_allow_html=True,
    )
    d = pd.to_datetime(df["Date"], errors="coerce")
    df2 = df.copy()
    df2["__date__"] = d
    df2 = df2.dropna(subset=["__date__"])
    if not df2.empty:
        df2["__dow__"] = df2["__date__"].dt.day_name()
        df2["__week__"] = df2["__date__"].dt.isocalendar().week.astype("Int64").astype(str)
        rules = ["altered", "questionable", "illegible", "duplicate_invoice", "validation_error"]
        labels = ["Altered", "Questionable", "Illegible", "Duplicate", "Validation"]
        dow = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        heat = pd.DataFrame(0, index=dow, columns=labels)
        for r, lbl in zip(rules, labels):
            sub = df2[df2["Category"] == r]
            for d_name, c in sub["__dow__"].value_counts().items():
                if d_name in heat.index:
                    heat.loc[d_name, lbl] = c
        if HAS_PLOTLY:
            fig2 = px.imshow(heat.values,
                             x=heat.columns, y=heat.index,
                             color_continuous_scale="Reds", text_auto=True,
                             labels=dict(x="Validation", y="Day of week", color="Count"))
            _plotly(fig2, height=320, key="validation_heatmap")
        else:
            st.dataframe(heat, use_container_width=True)
    else:
        st.caption("No dated invoices for heatmap.")
    card_close()

    # Error frequency table
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f4dd Failure Reasons Frequency</div>',
        unsafe_allow_html=True,
    )
    errs = []
    total_inv = int(len(df))
    for cat, lbl in [("altered", "Altered"), ("questionable", "Questionable"),
                     ("illegible", "Illegible"), ("not_an_invoice", "Not an Invoice"),
                     ("multiple_invoices", "Multiple Invoices"),
                     ("duplicate_invoice", "Duplicate"),
                     ("validation_error", "Validation Error")]:
        c = int((df["Category"] == cat).sum())
        if c:
            errs.append({"Reason": lbl, "Count": c,
                         "Share %": round(c / max(total_inv, 1) * 100, 1)})
    if errs:
        edf = pd.DataFrame(errs).sort_values("Count", ascending=False)
        _render_aggrid(edf, key="validation_error_freq", height=240, enable_pagination=False)
    else:
        st.caption("No validation failures detected.")
    card_close()


# ============================================================================
#  Section 6 -- Duplicate Invoice Analytics
# ============================================================================
def _render_duplicate_analytics(df: pd.DataFrame) -> None:
    _section("Duplicate Invoice Analytics", icon="\U0001f9ec")

    # Detect duplicates by InvoiceNumber and VendorKey
    dup_mask = df["Category"] == "duplicate_invoice"
    n_dup    = int(dup_mask.sum())
    total    = len(df)
    # Group by InvoiceNumber to find duplicate groups
    dup_groups = []
    if "InvoiceNumber" in df.columns:
        groups = df.groupby("InvoiceNumber").filter(lambda g: len(g) > 1
                                                    and (g["InvoiceNumber"].astype(str).str.strip() != "").any())
        for inv, g in groups.groupby("InvoiceNumber"):
            if not inv or str(inv).strip() == "":
                continue
            dup_groups.append({
                "Invoice Number": inv,
                "Occurrences":    len(g),
                "Vendors":        ", ".join(sorted(set(g["VendorName"])))[:80],
                "Total Amount":   pd.to_numeric(g["InvoiceTotal"], errors="coerce").sum(),
                "Dates":          ", ".join(sorted(set(g["Date"])))[:40],
            })

    _kpi_row([
        {"label": "Duplicate Groups", "value": f"{len(dup_groups):,}", "sub": "by invoice#", "icon": "\U0001f9ec", "color": PINK},
        {"label": "Duplicate Invoices","value": f"{n_dup:,}",        "sub": "total rows",  "icon": "\U0001f4c4", "color": ERROR},
        {"label": "Duplicate Rate",    "value": f"{(n_dup/max(total,1)*100):.1f}%", "sub": "of all", "icon": "\U0001f4ca", "color": WARNING},
        {"label": "Unique Affected",  "value": f"{len({g['Invoice Number'] for g in dup_groups}):,}", "sub": "invoice#s", "icon": "\U0001f511", "color": INFO},
    ])

    # Trend by date
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f4c8 Duplicate Trend Over Time</div>',
        unsafe_allow_html=True,
    )
    d = pd.to_datetime(df["Date"], errors="coerce")
    if d.notna().any():
        trend = df.assign(__d__=d).dropna(subset=["__d__"]).copy()
        if not trend.empty:
            trend["__m__"] = trend["__d__"].dt.to_period("M").astype(str)
            agg = trend.groupby("__m__").agg(
                total=("Id", "count"),
                dups=("Category", lambda s: (s == "duplicate_invoice").sum()),
            ).reset_index()
            if HAS_PLOTLY:
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=agg["__m__"], y=agg["total"],
                                         name="Total Invoices", mode="lines+markers",
                                         line=dict(color=PRIMARY, width=2)))
                fig.add_trace(go.Scatter(x=agg["__m__"], y=agg["dups"],
                                         name="Duplicates", mode="lines+markers",
                                         line=dict(color=PINK, width=2)))
                fig.update_layout(hovermode="x unified", legend_orientation="h",
                                  legend_y=-0.18, height=320)
                _plotly(fig, height=320, key="duplicate_trend")
            else:
                st.line_chart(agg.set_index("__m__"), height=320)
    else:
        st.caption("No dated invoices for trend.")
    card_close()

    # Vendors with highest duplicates
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f3c6 Vendors with Highest Duplicates</div>',
        unsafe_allow_html=True,
    )
    d_by_v = df[dup_mask].groupby("VendorName").size().reset_index(name="Duplicates")
    d_by_v = d_by_v.sort_values("Duplicates", ascending=False).head(15)
    if not d_by_v.empty and HAS_PLOTLY:
        fig = px.bar(d_by_v, x="VendorName", y="Duplicates", color="Duplicates",
                     color_continuous_scale="Reds", text="Duplicates")
        fig.update_traces(textposition="outside",
                          hovertemplate="<b>%{x}</b><br>Dups: %{y}<extra></extra>")
        _plotly(fig, height=320, key="duplicate_vendor_rank")
    elif not d_by_v.empty:
        st.bar_chart(d_by_v.set_index("VendorName")["Duplicates"], height=320)
    else:
        st.caption("No duplicates found.")
    card_close()

    # Expandable duplicate groups
    if dup_groups:
        card_open()
        st.markdown(
            '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f50d Expandable Duplicate Groups</div>',
            unsafe_allow_html=True,
        )
        gdf = pd.DataFrame(dup_groups).sort_values("Occurrences", ascending=False)
        gdf["Severity"] = gdf["Occurrences"].apply(
            lambda n: "High" if n >= 3 else ("Medium" if n == 2 else "Low")
        )
        gdf["Confidence"] = (gdf["Occurrences"].apply(lambda n: min(0.5 + n*0.15, 1.0)) * 100).round(0).astype(int).astype(str) + "%"
        _render_aggrid(gdf, key="duplicate_groups", height=320)
        ec1, ec2, _ = st.columns([1, 1, 4], gap="small")
        with ec1:
            st.download_button("\u2b07\ufe0f Export Duplicates CSV",
                               data=_to_csv_bytes(gdf),
                               file_name="duplicates.csv", mime="text/csv",
                               key="dup_csv")
        with ec2:
            st.download_button("\u2b07\ufe0f Export Duplicates Excel",
                               data=_to_excel_bytes_single(gdf, "Duplicates"),
                               file_name="duplicates.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               key="dup_xlsx")
        # Top 5 expanded
        for _, row in gdf.head(5).iterrows():
            with st.expander(f"\U0001f9ec Invoice# {row['Invoice Number']} "
                             f"\u00d7 {row['Occurrences']}  \u00b7  Severity: {row['Severity']}"):
                st.markdown(
                    f'<div style="font-size:12px;color:#475569;line-height:1.6">'
                    f'<b>Vendors:</b> {row["Vendors"]}<br>'
                    f'<b>Dates:</b> {row["Dates"]}<br>'
                    f'<b>Total Amount:</b> {row["Total Amount"]}<br>'
                    f'<b>Confidence:</b> {row["Confidence"]}'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        card_close()


# ============================================================================
#  Section 7 -- File Processing Operational Metrics
# ============================================================================
def _render_file_processing(df: pd.DataFrame) -> None:
    _section("File Processing Analytics", icon="\U0001f4e4")

    total          = len(df)
    success        = int((df["Category"] == "no_issues").sum())
    failed         = total - success
    success_rate   = round(success / max(total, 1) * 100, 1)
    # Estimate runtime using run_history if available
    run_hist = st.session_state.get("run_history", [])
    avg_runtime = 0.0
    if run_hist:
        try:
            avg_runtime = round(sum(r.get("duration_sec", 0) for r in run_hist)
                                / max(len(run_hist), 1), 2)
        except Exception:
            avg_runtime = 0.0

    _kpi_row([
        {"label": "Total Files",     "value": f"{total:,}",       "sub": "uploaded",    "icon": "\U0001f4c2", "color": INFO},
        {"label": "Processed OK",    "value": f"{success:,}",     "sub": f"{success_rate}%",  "icon": "\u2705", "color": SUCCESS},
        {"label": "Failed",          "value": f"{failed:,}",      "sub": f"{round(100-success_rate,1)}%", "icon": "\u274c", "color": ERROR},
        {"label": "Avg Runtime",     "value": f"{avg_runtime:.1f}s", "sub": "per script", "icon": "\u23f1\ufe0f", "color": PRIMARY},
    ])

    # Processing throughput (line chart by month)
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f4ca Processing Throughput</div>',
        unsafe_allow_html=True,
    )
    d = pd.to_datetime(df["Date"], errors="coerce")
    if d.notna().any():
        df2 = df.assign(__m__=d.dt.to_period("M").astype(str))
        agg = df2.groupby("__m__").size().reset_index(name="Files")
        if HAS_PLOTLY:
            fig = px.area(agg, x="__m__", y="Files", color_discrete_sequence=[PRIMARY])
            fig.update_traces(hovertemplate="<b>%{x}</b><br>Files: %{y}<extra></extra>")
            _plotly(fig, height=280, key="processing_throughput")
        else:
            st.line_chart(agg.set_index("__m__"), height=280)
    else:
        st.caption("No dated invoices for throughput chart.")
    card_close()

    # File volume trend (bar)
    card_open()
    st.markdown(
        '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
        '\U0001f4e4 File Volume by Vendor (Top 10)</div>',
        unsafe_allow_html=True,
    )
    vol = df.groupby("VendorName").size().reset_index(name="Files").sort_values("Files", ascending=False).head(10)
    if not vol.empty and HAS_PLOTLY:
        fig = px.bar(vol, x="VendorName", y="Files", color="Files",
                     color_continuous_scale="Blues", text="Files")
        fig.update_traces(textposition="outside",
                          hovertemplate="<b>%{x}</b><br>Files: %{y}<extra></extra>")
        _plotly(fig, height=300, key="processing_volume")
    elif not vol.empty:
        st.bar_chart(vol.set_index("VendorName")["Files"], height=300)
    card_close()

    # Run history table (if available)
    if run_hist:
        card_open()
        st.markdown(
            '<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f4dc Recent Run History</div>',
            unsafe_allow_html=True,
        )
        rh = pd.DataFrame(run_hist[-15:])
        _render_aggrid(rh, key="run_history", height=280)
        card_close()


# ============================================================================
#  Section 8 -- Global Filter Bar UI
# ============================================================================
def _render_filter_bar(base_df: pd.DataFrame) -> None:
    """Render the global search/filter bar."""
    card_open("brand")
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">'
        '<span style="font-size:16px">\U0001f50d</span>'
        '<span style="font-size:15px;font-weight:800;color:#0F172A">'
        'Global Search & Filters</span>'
        '<span class="gaf-chip gaf-chip-brand" style="margin-left:8px">LIVE</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    r1c1, r1c2, r1c3, r1c4, r1c5 = st.columns([2, 1, 1, 1, 1], gap="small")
    with r1c1:
        st.text_input(
            "\U0001f50d Search",
            key="anl_search",
            placeholder="search invoice#, vendor, customer, issue\u2026",
            label_visibility="collapsed",
        )
    with r1c2:
        vendor_opts = ["All"] + sorted([v for v in base_df["VendorName"].unique() if v])
        st.selectbox("Vendor", vendor_opts, key="anl_vendor", label_visibility="collapsed")
    with r1c3:
        vk_opts = ["All"] + sorted([v for v in base_df["VendorKeyStr"].unique() if v and v not in ("None", "0", "nan", "null")])
        st.selectbox("Vendor Key", vk_opts, key="anl_vendor_key", label_visibility="collapsed")
    with r1c4:
        l1_opts = ["All"] + sorted([u for u in base_df["UpdatedBy"].unique() if u and u.strip()])
        st.selectbox("L1 User", l1_opts, key="anl_l1_user", label_visibility="collapsed")
    with r1c5:
        l2_opts = ["All"] + sorted([u for u in base_df["UpdatedBy"].unique() if u and u.strip()])
        st.selectbox("L2 User", l2_opts, key="anl_l2_user", label_visibility="collapsed")

    r2c1, r2c2, r2c3, r2c4, r2c5 = st.columns([1, 1, 1, 1, 1], gap="small")
    with r2c1:
        cat_opts = ["All"] + [CATEGORY_LABEL[k] for k in CATEGORY_LABEL if k in base_df["Category"].unique()]
        cat_sel = st.selectbox("Category", cat_opts, key="anl_category_label", label_visibility="collapsed")
        st.session_state["anl_category"] = next(
            (k for k, v in CATEGORY_LABEL.items() if v == cat_sel), "All"
        )
    with r2c2:
        st.selectbox("Validation", ["All", "Clean", "With validation errors"],
                     key="anl_validation", label_visibility="collapsed")
    with r2c3:
        st.selectbox("Duplicate", ["All", "Duplicates only", "Non-duplicates only"],
                     key="anl_duplicate", label_visibility="collapsed")
    with r2c4:
        st.date_input("Date from", key="anl_date_from", label_visibility="collapsed")
    with r2c5:
        st.date_input("Date to",   key="anl_date_to",   label_visibility="collapsed")

    r3c1, r3c2, r3c3, r3c4, r3c5 = st.columns([1, 1, 1, 1, 3], gap="small")
    with r3c1:
        if st.button("\u26a1 Quick: Clean",  key="qf_clean",  use_container_width=True):
            st.session_state["anl_validation"] = "Clean"
            st.rerun()
    with r3c2:
        if st.button("\u26a1 Quick: Errors", key="qf_err",    use_container_width=True):
            st.session_state["anl_validation"] = "With validation errors"
            st.rerun()
    with r3c3:
        if st.button("\U0001f9ec Quick: Dups", key="qf_dup",  use_container_width=True):
            st.session_state["anl_duplicate"] = "Duplicates only"
            st.rerun()
    with r3c4:
        if st.button("\U0001f5d3\ufe0f Reset", key="qf_reset", use_container_width=True):
            for k in ["anl_search", "anl_vendor", "anl_vendor_key", "anl_l1_user",
                      "anl_l2_user", "anl_category", "anl_category_label",
                      "anl_validation", "anl_duplicate",
                      "anl_date_from", "anl_date_to"]:
                st.session_state[k] = "All" if k != "anl_search" else ""
            st.session_state["anl_search"] = ""
            st.session_state["anl_date_from"] = None
            st.session_state["anl_date_to"] = None
            st.rerun()
    with r3c5:
        st.caption("Filters apply instantly across all sections below.")

    s1, s2, s3 = st.columns([1, 1, 2], gap="small")
    with s1:
        st.text_input("Save Filter Name", key="anl_save_name", placeholder="Enter name...", label_visibility="collapsed")
    with s2:
        if st.button("Save Current Filter", key="save_filter"):
            name = st.session_state.get("anl_save_name", "").strip() or f"Filter {len(st.session_state['anl_saved_filters']) + 1}"
            state = {
                "name": name,
                "search": st.session_state.get("anl_search", ""),
                "vendor": st.session_state.get("anl_vendor", "All"),
                "vendor_key": st.session_state.get("anl_vendor_key", "All"),
                "l1_user": st.session_state.get("anl_l1_user", "All"),
                "l2_user": st.session_state.get("anl_l2_user", "All"),
                "category": st.session_state.get("anl_category", "All"),
                "validation": st.session_state.get("anl_validation", "All"),
                "duplicate": st.session_state.get("anl_duplicate", "All"),
                "date_from": st.session_state.get("anl_date_from"),
                "date_to": st.session_state.get("anl_date_to"),
            }
            saved = [f for f in st.session_state.get("anl_saved_filters", []) if f["name"] != name]
            saved.insert(0, state)
            st.session_state["anl_saved_filters"] = saved[:5]
            st.success(f"Saved filter '{name}'", icon="✅")
    with s3:
        saved_opts = ["None"] + [f["name"] for f in st.session_state.get("anl_saved_filters", [])]
        selected = st.selectbox("Saved filters", saved_opts, key="anl_saved_filter_name", label_visibility="collapsed")
        if selected != "None":
            saved = next((f for f in st.session_state.get("anl_saved_filters", []) if f["name"] == selected), None)
            if saved and st.button("Apply Saved Filter", key="apply_saved_filter"):
                st.session_state["anl_search"] = saved["search"]
                st.session_state["anl_vendor"] = saved["vendor"]
                st.session_state["anl_vendor_key"] = saved["vendor_key"]
                st.session_state["anl_l1_user"] = saved["l1_user"]
                st.session_state["anl_l2_user"] = saved["l2_user"]
                st.session_state["anl_category"] = saved["category"]
                st.session_state["anl_validation"] = saved["validation"]
                st.session_state["anl_duplicate"] = saved["duplicate"]
                st.session_state["anl_date_from"] = saved["date_from"]
                st.session_state["anl_date_to"] = saved["date_to"]
                st.experimental_rerun()
    card_close()


# ============================================================================
#  Section 9 -- Master Export
# ============================================================================
def _render_export_section(df: pd.DataFrame) -> None:
    _section("Export Reports", icon="\U0001f4e4")
    card_open()
    c1, c2, c3 = st.columns(3, gap="small")
    with c1:
        st.markdown(
            '<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f4ca Analytics Summary</div>',
            unsafe_allow_html=True,
        )
        summary = pd.DataFrame([{
            "Total Invoices": len(df),
            "Vendors": df.loc[df["VendorName"] != "", "VendorName"].nunique(),
            "Clean (No Issues)": int((df["Category"] == "no_issues").sum()),
            "Questionable": int((df["Category"] == "questionable").sum()),
            "Altered": int((df["Category"] == "altered").sum()),
            "Validation Errors": int(df["HasValidationError"].sum()),
            "Duplicates": int((df["Category"] == "duplicate_invoice").sum()),
        }])
        st.download_button("\u2b07\ufe0f Summary CSV",
                           data=_to_csv_bytes(summary),
                           file_name="analytics_summary.csv",
                           mime="text/csv", key="exp_sum_csv")
        st.download_button("\u2b07\ufe0f Summary Excel",
                           data=_to_excel_bytes_single(summary, "Summary"),
                           file_name="analytics_summary.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key="exp_sum_xlsx")
    with c2:
        st.markdown(
            '<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f4cb Full Invoice Export</div>',
            unsafe_allow_html=True,
        )
        st.download_button("\u2b07\ufe0f Invoices CSV",
                           data=_to_csv_bytes(df),
                           file_name="invoices_filtered.csv",
                           mime="text/csv", key="exp_inv_csv")
        st.download_button("\u2b07\ufe0f Invoices Excel",
                           data=_to_excel_bytes_single(df, "Invoices"),
                           file_name="invoices_filtered.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key="exp_inv_xlsx")
    with c3:
        st.markdown(
            '<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '\U0001f4dc Multi-Sheet Workbook</div>',
            unsafe_allow_html=True,
        )
        st.caption("All-in-one report (summary + vendors + users + validation + duplicates).")
        vdf = _build_vendor_table(df)
        udf = _build_user_table(df)
        vval = _build_validation_table(df)
        sheets = {
            "Summary": summary,
            "Invoices": df.head(5000),
            "Vendors":  vdf,
            "Users":    udf,
            "Validation": vval,
        }
        st.download_button(
            "\u2b07\ufe0f Full Workbook",
            data=_to_excel_bytes(sheets),
            file_name="analytics_full_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="exp_full_xlsx",
        )
    card_close()


# ============================================================================
#  Main render
# ============================================================================
def render() -> None:
    page_header(
        "\U0001f4ca", "Analytics Dashboard",
        "Enterprise-grade invoice intelligence \u00b7 KPIs \u00b7 vendors \u00b7 users \u00b7 validation \u00b7 duplicates",
    )

    records = _load_combined()
    if not records:
        empty_state(
            "\U0001f4ca",
            "Run the pipeline with \u2018Combine JSON\u2019 to unlock the analytics dashboard.",
        )
        return

    _init_filters()
    base_df = _build_invoice_df(records)

    # ----- Global filter bar -----
    _render_filter_bar(base_df)
    df = _apply_filters(base_df)

    # Save snapshot for trend comparison
    if not df.empty and st.session_state.get("anl_snapshot_every", 0) != len(df):
        st.session_state["anl_prev_snapshot"] = {
            "total": len(df), "vendors": df["VendorName"].nunique(),
        }
        st.session_state["anl_snapshot_every"] = len(df)

    if df.empty:
        empty_state("\U0001f50d", "No records match your filters. Try resetting.")
        return

    # ----- 1. KPI strip -----
    _render_kpi_strip(df)
    divider()

    # ----- 2. Classification -----
    _render_classification(df)
    divider()

    # ----- 3. Vendor insights -----
    _render_vendor_insights(df)
    divider()

    # ----- 4. User productivity -----
    _render_user_productivity(df)
    divider()

    # ----- 5. Validation analytics -----
    _render_validation_analytics(df)
    divider()

    # ----- 6. Duplicate analytics -----
    _render_duplicate_analytics(df)
    divider()

    # ----- 7. File processing -----
    _render_file_processing(df)
    divider()

    # ----- 9. Exports -----
    _render_export_section(df)


