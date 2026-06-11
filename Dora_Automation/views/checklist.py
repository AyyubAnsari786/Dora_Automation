"""views/checklist.py  v5.0 — modern checklist validation

Major UI upgrades:
  - Clean tabbed layout (Keywords, Import/Export, 42-Point, Run)
  - Accordion-based 42-Point rule list
  - KPI strip + searchable result table
  - Strong contrast, dark mode ready
"""
import io, os, json
import streamlit as st
import pandas as pd

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close,
)
from core.engine import wp, run_checklist, run_42_checklist, CHECKLIST_42


DEFAULT_KEYWORDS = [
    "Id","ReferenceId","InvoiceNumber","VendorKey","VendorName",
    "CustomerName","Date","ServiceStartDate","ServiceEndDate",
    "TotalTax","SubTotal","InvoiceTotal","AmountDue",
    "PreviousUnpaidBalance","SerialNumbers","Issues","LineItems",
    "ExpectedValues","UpdatedBy","ProductKey","Order","Description",
    "Quantity","Unit","UnitPrice","Amount","ProductCode","Tax",
    "NoIssues","tableData","L2_U1_Annotations","pdf","filtered_jsons",
    "output_json_files","combined_output","Simple","TaskId",
    "L1_U1_User","L2_U1_User","L1_U1_Issues","L2_U1_Issues",
    "L1_U1_VendorKey","L2_U1_VendorKey","L1_U1_Date","L2_U1_Date",
]
_seen = set()
DEFAULT_KEYWORDS = [k for k in DEFAULT_KEYWORDS if not (_seen.add(k) or k in _seen - {k})]


def _safe_df(rows):
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{k: str(v) if v is not None else "" for k, v in r.items()} for r in rows])


def render():
    page_header("✅", "Checklist Validation",
                "Manage keywords, run validations, and audit the 42-point rule set")

    if not st.session_state.get("checklist_keywords"):
        st.session_state["checklist_keywords"] = list(DEFAULT_KEYWORDS)

    # ── KPI strip ──────────────────────────────────────────────────────────
    kpi_row([
        {"label": "Keywords",       "value": str(len(st.session_state["checklist_keywords"])),
         "icon": "🔑"},
        {"label": "42-Point Rules", "value": str(len(CHECKLIST_42)), "icon": "📋"},
        {"label": "Last Run",
         "value": "✅ Done" if st.session_state.get("checklist_results") else "—",
         "sub": "validation" if st.session_state.get("checklist_results") else "not yet run",
         "icon": "▶"},
    ])

    # ── Keyword management ─────────────────────────────────────────────────
    card_open()
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">'
        '<span style="font-size:14px">🗝️</span>'
        '<span style="font-size:14px;font-weight:800;color:#0F172A">Keyword List</span>'
        f'&nbsp;<span class="gaf-chip gaf-chip-info">EDITABLE</span>'
        f'&nbsp;<span class="gaf-chip gaf-chip-mute">IMPORT/EXPORT</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    tab_edit, tab_io, tab_42 = st.tabs(["✏️ Edit Keywords", "📥 Import / Export", "📋 42-Point Checklist"])

    with tab_edit:
        kw_text = st.text_area(
            "kw_area",
            value="\n".join(st.session_state["checklist_keywords"]),
            height=280, label_visibility="collapsed", key="kw_ta",
        )
        c1, c2, c3 = st.columns([1, 1, 4], gap="small")
        if c1.button("💾 Save", type="primary", key="kw_save"):
            kws = [k.strip() for k in kw_text.splitlines() if k.strip()]
            st.session_state["checklist_keywords"] = kws
            st.success(f"Saved {len(kws)} keywords", icon="✅")
        if c2.button("🔄 Reset", key="kw_reset"):
            st.session_state["checklist_keywords"] = list(DEFAULT_KEYWORDS)
            st.rerun()
        c3.caption("One keyword per line")

    with tab_io:
        st.markdown(
            '<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:6px">'
            '📤 Import keywords from .txt</div>',
            unsafe_allow_html=True,
        )
        st.caption("One keyword per line")
        kf = st.file_uploader("kw_file", type=["txt"],
                              label_visibility="collapsed", key="kw_up")
        if kf:
            kws = [k.strip() for k in kf.read().decode().splitlines() if k.strip()]
            st.session_state["checklist_keywords"] = kws
            st.success(f"Imported {len(kws)} keywords", icon="✅")
            st.rerun()
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        st.download_button(
            "⬇️ Export keywords.txt",
            data="\n".join(st.session_state["checklist_keywords"]).encode(),
            file_name="checklist_keywords.txt", mime="text/plain",
            width="stretch",
        )

    with tab_42:
        st.markdown(
            '<div style="font-size:14px;font-weight:800;color:#0F172A;margin-bottom:4px">'
            '42-Point Checklist Validation</div>'
            f'<div style="font-size:12px;color:#475569;margin-bottom:12px">'
            f'{len(CHECKLIST_42)} validation rules loaded</div>',
            unsafe_allow_html=True,
        )
        combined = st.session_state.get("combined_json_path")
        if not combined or not os.path.isfile(combined):
            empty_state("🔒",
                        "Combined JSON not found. Run the pipeline with 'Combine JSON' enabled first.",
                        title="42-Point Checklist Locked")
        else:
            if st.button("▶ Run 42-Point Checklist", type="primary", key="run_42"):
                with st.spinner("Running 42-point validation…"):
                    r42 = run_42_checklist(combined)
                    st.session_state["checklist_42_results"] = r42
                st.rerun()

        r42 = st.session_state.get("checklist_42_results")
        if r42:
            issues = sum(1 for v in r42.values() if v["found"])
            passed = len(r42) - issues
            divider()
            kpi_row([
                {"label": "Total Rules",  "value": str(len(r42)), "icon": "📋"},
                {"label": "Passed",        "value": str(passed),  "sub": f"{passed*100//max(len(r42),1)}%",
                 "icon": "✅"},
                {"label": "Issues",        "value": str(issues), "icon": "❌"},
            ])

            tab_all, tab_found = st.tabs(["📋 All Rules", "⚠️ Issues Found"])
            with tab_all:
                search = st.text_input("🔍 Filter rules", key="r42_search",
                                       placeholder="search rule name…", label_visibility="collapsed")
                for i, (name, _, desc) in enumerate(CHECKLIST_42, 1):
                    if search and search.lower() not in name.lower():
                        continue
                    status = "❌" if r42.get(name, {}).get("found") else "✅"
                    sev = "err" if r42.get(name, {}).get("found") else "ok"
                    with st.expander(
                        f'{chip("FAIL", "err") if r42.get(name, {}).get("found") else chip("PASS", "ok")}'
                        f' &nbsp; **{i}. {name}** — {desc}',
                        expanded=False,
                    ):
                        affected = r42.get(name, {}).get("invoices", [])
                        if affected:
                            st.markdown(f"**Affected invoices ({len(affected)}):** "
                                        + ", ".join(str(x) for x in affected[:20])
                                        + ("…" if len(affected) > 20 else ""))
                        else:
                            st.caption("No invoices affected")

            with tab_found:
                only_issues = [(n, v) for n, v in r42.items() if v["found"]]
                if not only_issues:
                    st.success("No issues found! 🎉", icon="✅")
                else:
                    for name, v in only_issues:
                        with st.expander(f"❌ **{name}** &nbsp; "
                                         + chip(f"{len(v['invoices'])} invoices", "err"),
                                         expanded=False):
                            st.markdown(", ".join(str(i) for i in v["invoices"][:50])
                                        + ("…" if len(v["invoices"]) > 50 else ""))

            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as w:
                rows = [{"Rule": n, "Found": v["found"],
                         "Affected Invoices": ", ".join(str(i) for i in v["invoices"][:30])}
                        for n, v in r42.items()]
                pd.DataFrame(rows).to_excel(w, index=False)
            st.download_button("⬇️ Export 42-checklist report (.xlsx)",
                               buf.getvalue(), file_name="checklist_42_report.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               width="stretch")

    st.caption(f"{len(st.session_state['checklist_keywords'])} keywords loaded")
    card_close()

    # ── Run validation against combined JSON ───────────────────────────────
    card_open()
    st.markdown(
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">'
        '<span style="font-size:14px">🔍</span>'
        '<span style="font-size:14px;font-weight:800;color:#0F172A">Validate Against Combined JSON</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    combined = st.session_state.get("combined_json_path")
    if not combined or not os.path.isfile(combined):
        st.markdown(
            '<div style="background:#FFFBEB;border:1px solid #FDE68A;border-radius:10px;'
            'padding:12px 16px;font-size:13px;color:#92400E;font-weight:600;margin-bottom:10px">'
            '⚠️ Combined JSON not found. Run the pipeline with "Combine JSON" enabled, '
            'or upload manually below.</div>',
            unsafe_allow_html=True,
        )
        mf = st.file_uploader("manual_json", type=["json"],
                              label_visibility="collapsed", key="cl_mf")
        if mf:
            dest = wp("combined_manual.json")
            with open(dest, "wb") as f:
                f.write(mf.read())
            st.session_state["combined_json_path"] = dest
            st.success("Loaded.", icon="✅")
            st.rerun()
    else:
        sz = os.path.getsize(combined)
        st.markdown(
            f'<div style="background:#F0FDFA;border:1px solid #99F6E4;border-radius:10px;'
            f'padding:12px 16px;font-size:13px;color:#115E59;font-weight:600;margin-bottom:10px;'
            f'display:flex;align-items:center;gap:8px">'
            f'<span>📄</span>'
            f'<code style="background:#CCFBF1;padding:2px 8px;border-radius:6px">'
            f'{os.path.basename(combined)}</code>'
            f'<span>· {sz//1024} KB ready</span></div>',
            unsafe_allow_html=True,
        )
        if st.button("▶ Run Checklist Validation", type="primary"):
            with st.spinner("Scanning combined JSON…"):
                cr = run_checklist(combined, st.session_state["checklist_keywords"])
                st.session_state["checklist_results"] = cr
            st.rerun()
    card_close()

    # ── Results ────────────────────────────────────────────────────────────
    cr = st.session_state.get("checklist_results")
    if not cr:
        return

    divider()
    section_title("📊 Validation Results")

    found   = sum(1 for v in cr.values() if v["found"])
    missing = len(cr) - found
    total_o = sum(v["occurrences"] for v in cr.values())

    # Compact validation summary
    if missing == 0 and total_o > 0:
        card_open("success")
        st.markdown(
            '<div class="gaf-card-header">'
            '<h3 class="gaf-card-title">✅ Validation Summary — All Keywords Found</h3>'
            '<span class="gaf-chip gaf-chip-ok">PASS</span></div>'
            f'<div style="font-size:13px;color:#166534;font-weight:600;padding:6px 0">'
            f'All {len(cr)} keywords found · {total_o:,} total occurrences</div>',
            unsafe_allow_html=True,
        )
        card_close()
    elif missing > 0:
        card_open("warn")
        st.markdown(
            '<div class="gaf-card-header">'
            '<h3 class="gaf-card-title">⚠️ Validation Summary</h3>'
            f'<span class="gaf-chip gaf-chip-warn">{missing} MISSING</span></div>',
            unsafe_allow_html=True,
        )
        cs = st.columns(3, gap="small")
        cards = [
            ("✅ Found",   str(found),  f"{found*100//max(len(cr),1)}% coverage", "ok"),
            ("❌ Missing", str(missing), "keywords not found", "err"),
            ("🔢 Occurrences", str(total_o), "across all keywords", "info"),
        ]
        for col, (label, value, sub, kind) in zip(cs, cards):
            col.markdown(
                f'<div class="gaf-status-card gaf-status-{kind}">'
                f'<div class="gaf-status-icon">📊</div>'
                f'<div style="flex:1;min-width:0">'
                f'<div class="gaf-status-text">{label}</div>'
                f'<div class="gaf-status-sub">{value} · {sub}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
        card_close()

    kpi_row([
        {"label": "Total Keywords", "value": str(len(cr)), "icon": "🔑"},
        {"label": "✅ Found",       "value": str(found),  "sub": f"{found*100//max(len(cr),1)}%",
         "icon": "✅"},
        {"label": "❌ Missing",     "value": str(missing), "icon": "❌"},
        {"label": "Occurrences",    "value": str(total_o), "icon": "🔢"},
    ])

    tab_all, tab_found, tab_miss, tab_detail = st.tabs(["📋 All", "✅ Found", "❌ Missing", "🔍 Detail"])

    def _make_df(items):
        rows = [{
            "Keyword": kw,
            "Status": "✅ Found" if v["found"] else "❌ Missing",
            "Occurrences": str(v["occurrences"]),
            "In Invoices": str(len(v["invoices"])),
        } for kw, v in items]
        return pd.DataFrame(rows).astype(str)

    with tab_all:
        st.dataframe(_make_df(cr.items()), width="stretch", height=400, hide_index=True)
    with tab_found:
        items = [(k, v) for k, v in cr.items() if v["found"]]
        if items:
            st.dataframe(_make_df(items), width="stretch", height=400, hide_index=True)
        else:
            empty_state("🔍", "No keywords found.")
    with tab_miss:
        items = [(k, v) for k, v in cr.items() if not v["found"]]
        if items:
            st.dataframe(_make_df(items), width="stretch", height=400, hide_index=True)
            st.markdown(
                f'<div style="background:#FEF3C7;border:1px solid #FDE68A;border-radius:10px;'
                f'padding:12px 16px;font-size:13px;color:#92400E;font-weight:600;margin-top:8px;'
                f'display:flex;align-items:center;gap:8px">'
                f'⚠️ {len(items)} keyword(s) not found in the combined JSON.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div style="background:#DCFCE7;border:1px solid #BBF7D0;border-radius:10px;'
                'padding:12px 16px;font-size:13px;color:#166534;font-weight:600;margin-top:8px;'
                'display:flex;align-items:center;gap:8px">'
                '🎉 All keywords found!</div>',
                unsafe_allow_html=True,
            )
    with tab_detail:
        found_kws = [k for k, v in cr.items() if v["found"]]
        if found_kws:
            sel = st.selectbox("Keyword", found_kws, key="cl_detail")
            v = cr[sel]
            st.markdown(
                f'<div style="background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;'
                f'padding:14px 18px;margin:8px 0 12px">'
                f'<div style="font-size:14px;font-weight:700;color:#0F172A">{sel}</div>'
                f'<div style="font-size:12px;color:#475569;margin-top:4px">'
                f'{v["occurrences"]} occurrence(s) in {len(v["invoices"])} invoice(s)</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if v["invoices"]:
                st.dataframe(pd.DataFrame({"Invoice": v["invoices"]}).astype(str),
                             width="stretch", hide_index=True)
        else:
            empty_state("🔍", "No keywords found yet — run validation first.")

    # Export
    divider()
    # --- Files by detected category (Checklist quick view) ---
    out_dir = st.session_state.get("output_dir")
    filt_dir = st.session_state.get("filtered_dir")
    cat_map = {}
    def _classify_issues(rec):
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
        return "no_issues"

    for d in [out_dir, filt_dir]:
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
                cat = _classify_issues(rec)
                cat_map.setdefault(cat, []).append((fn, fp, os.path.relpath(root, d) or d))

    if cat_map:
        card_open()
        st.markdown('<div style="font-size:14px;font-weight:700;color:#0F172A;margin-bottom:8px">\U0001f4c1 Files by Detected Category</div>', unsafe_allow_html=True)
        for cat_key, items in cat_map.items():
            cnt = len(items)
            label = cat_key.replace('_', ' ').title()
            with st.expander(f"{label} — {cnt} file(s)", expanded=False):
                search = st.text_input(f"Search {cat_key}", key=f"cl_search_{cat_key}", placeholder="Filter filenames…", label_visibility="collapsed")
                if search:
                    filtered = [t for t in items if search.lower() in t[0].lower()]
                else:
                    filtered = items
                c1, c2 = st.columns([1, 4], gap="small")
                with c1:
                    st.download_button(f"⬇ Download {label}", data="\n".join(f[0] for f in filtered).encode('utf-8'), file_name=f"{cat_key}_files.txt", mime="text/plain")
                with c2:
                    st.caption(f"Folders: {', '.join(sorted(set(f[2] for f in filtered))[:5])}")
                for fn, fp, folder in filtered:
                    cols = st.columns([6, 1], gap="small")
                    cols[0].markdown(f"- {fn}  <span style='color:#6b7280'>({folder})</span>", unsafe_allow_html=True)
                    if cols[1].button("Open", key=f"cl_open_{cat_key}_{fn}"):
                        st.session_state["edit_target"] = fp
                        st.rerun()
        card_close()
    rows = [{"Keyword": kw, "Found": str(v["found"]),
             "Occurrences": str(v["occurrences"]),
             "In Invoices": ", ".join(str(i) for i in v["invoices"][:30])}
            for kw, v in cr.items()]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(rows).to_excel(w, index=False)
    st.download_button("⬇️ Export checklist report (.xlsx)", buf.getvalue(),
                       file_name="checklist_report.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

