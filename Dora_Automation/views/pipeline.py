"""views/pipeline.py  v5.0 — modern pipeline workflow

Major UI upgrades vs. v4:
  - Compact validation status cards (no oversized boxes)
  - Modern tabbed step details with red active highlight
  - Duplicate detection as expandable accordions + file grouping
  - Professional file table with all required columns
  - Script names clearly visible in pipeline rows
  - Strong contrast, proper spacing, dark mode ready
"""
import os
import json
import time
import io
import datetime as _dt
import streamlit as st
import pandas as pd

from views.theme import (
    page_header, section_title, kpi_row, kpi, chip, status_dot,
    divider, empty_state, card_open, card_close, card_header, script_card,
)
from core.engine import (
    log, clear_log, get_workspace, wp,
    run_new_gaf_script, run_spaces_script, run_validate_dates,
    run_previous_script, run_lineitem_amount,
    run_vendor_key_replace, run_files_move_script, run_invoice_link_finding,
    combine_json, run_checklist, build_zip, log_run,
    create_snapshot, restore_snapshot, get_snapshots, detect_duplicates,
    generate_batch_report,
)


# ── Script metadata (icon + label + description) ─────────────────────────────
SCRIPTS = {
    "new_gaf":  ("🗂️", "Extract & Split",       "Parse batch JSON and split into per-invoice files"),
    "spaces":   ("🔧", "Type Validation",        "Convert string numerics to int/float"),
    "dates":    ("📅", "Date Validation",        "Validate date formats across all fields"),
    "prev":     ("💰", "Previous Balance Filter", "Flag invoices with outstanding balance"),
    "lineitem": ("🔢", "Line Item Amount",       "Check Qty × UnitPrice = Amount"),
    "vendor":   ("🏷️", "VendorKey Replace",      "Replace specific vendor keys"),
    "combine":  ("📦", "Combine JSON",           "Merge all output files into one"),
}
SCRIPT_TO_FLAG = {
    "new_gaf": "s_gaf", "spaces": "s_spaces", "dates": "s_dates",
    "prev": "s_prev", "lineitem": "s_lineitem", "vendor": "s_vendor", "combine": "s_combine",
}
FLAG_TO_SCRIPT = {v: k for k, v in SCRIPT_TO_FLAG.items()}


def _safe_df(rows):
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{k: str(v) if v is not None else "" for k, v in r.items()} for r in rows])


def _step(n: int, label: str, state: str = "todo") -> None:
    """Step header with state-aware styling. state: todo | run | done."""
    cls = "gaf-step-num"
    if state == "done":
        cls += " done"
    elif state == "run":
        cls += " run"
    st.markdown(
        f'<div class="gaf-step">'
        f'<div class="{cls}">{"✓" if state == "done" else n}</div>'
        f'<div class="gaf-step-label">{label}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ═════════════════════════════════════════════════════════════════════════════
def render():
    page_header(
        "🚀", "Workflow Pipeline",
        "Upload → Configure → Run → Validate → Download",
    )

    # ── STEP 1 — Upload ─────────────────────────────────────────────────────
    card_open()
    _step(1, "Upload Source Files")

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.markdown("**Batch JSON file** &nbsp;<span class='gaf-chip gaf-chip-brand'>REQUIRED</span>",
                    unsafe_allow_html=True)
        uj = st.file_uploader("batch_json", type=["json"],
                              label_visibility="collapsed", key="uj")
        if uj:
            dest = wp(uj.name)
            with open(dest, "wb") as f:
                f.write(uj.read())
            st.session_state["source_json_path"] = dest
            st.success(f"✅ {uj.name} · {uj.size//1024} KB", icon="✅")

    with c2:
        st.markdown("**CSV file** &nbsp;<span class='gaf-chip gaf-chip-mute'>OPTIONAL</span>",
                    unsafe_allow_html=True)
        uc = st.file_uploader("batch_csv", type=["csv"],
                              label_visibility="collapsed", key="uc")
        if uc:
            dest = wp(uc.name)
            with open(dest, "wb") as f:
                f.write(uc.read())
            st.session_state["source_csv_path"] = dest
            st.success(f"✅ {uc.name} · {uc.size//1024} KB", icon="✅")

    card_close()

    # ── STEP 2 — Configure ─────────────────────────────────────────────────
    card_open()
    _step(2, "Configure Pipeline")

    src = st.session_state.get("source_json_path")
    if not src or not os.path.isfile(src):
        empty_state("📤", "Upload a batch JSON in Step 1 to configure the pipeline.")
    else:
        try:
            with open(src, "r", encoding="utf-8") as f:
                preview_data = json.load(f)
            if not isinstance(preview_data, list):
                preview_data = [preview_data]
            total = len(preview_data)

            vendors = set()
            nulls = {"InvoiceNumber": 0, "VendorKey": 0, "VendorName": 0,
                     "CustomerName": 0, "Date": 0, "InvoiceTotal": 0}
            for rec in preview_data:
                if not isinstance(rec, dict):
                    continue
                for k in nulls:
                    v = rec.get(k)
                    if v in (None, "", "null"):
                        nulls[k] += 1
                ann = rec.get("L2_U1_Annotations") or rec.get("L1_U1_Annotations") or "{}"
                try:
                    p = json.loads(ann)
                    vk = p.get("VendorKey", {}).get("value")
                    if vk:
                        vendors.add(vk)
                except Exception:
                    pass
            if not vendors:
                for rec in preview_data:
                    if isinstance(rec, dict) and rec.get("VendorKey"):
                        vendors.add(rec["VendorKey"])

            kpi_row([
                {"label": "Total Records",  "value": f"{total:,}", "icon": "📊"},
                {"label": "Unique Vendors", "value": str(len(vendors)), "icon": "🏢"},
                {"label": "Pipeline Scripts", "value": str(len(SCRIPTS)), "icon": "🧩",
                 "sub": "configurable below"},
                {"label": "VendorKeys",
                 "value": ", ".join(sorted(str(v) for v in list(vendors)[:3]))[:38] or "—",
                 "sub": f"+{max(0,len(vendors)-3)} more" if len(vendors) > 3 else "all shown",
                 "icon": "🔑"},
            ])

            null_rows = [{"Field": k, "Null Count": v,
                          "% Null": f"{v*100//max(total,1)}%"}
                         for k, v in nulls.items() if v > 0]
            if null_rows:
                with st.expander(f"⚠️ Null field summary ({len(null_rows)} fields have nulls)", expanded=False):
                    st.dataframe(pd.DataFrame(null_rows).astype(str),
                                 width="stretch", hide_index=True, height=200)
            else:
                st.markdown(chip("✅ No obvious nulls", "ok"), unsafe_allow_html=True)

        except Exception as e:
            st.warning(f"Could not preview source file: {e}")

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        _render_script_list()
        _render_vendor_subform()

    card_close()

    # ── STEP 3 — Run ───────────────────────────────────────────────────────
    _render_run_step()

    # ── Results, checklist, download (only if pipeline ran) ────────────────
    res = st.session_state.get("script_results", {})
    if res:
        divider()
        _render_results(res)
        _render_duplicates()
        _render_checklist()
        _render_downloads()

    # ── Live log preview at the bottom ─────────────────────────────────────
    _render_log_preview()


# ═════════════════════════════════════════════════════════════════════════════
def _render_script_list():
    """Render the sortable, toggleable list of pipeline scripts."""
    st.markdown(
        '<div style="display:flex;align-items:center;justify-content:space-between;margin:10px 0 8px">'
        '<div style="font-size:14px;font-weight:800;color:#0F172A;display:flex;align-items:center;gap:8px">'
        '🧩 Pipeline Scripts <span class="gaf-chip gaf-chip-info">DRAG OR USE ↑↓</span></div>'
        f'<div style="font-size:12px;color:#64748B;font-weight:600">'
        f'{len(st.session_state.get("script_order", SCRIPTS.keys()))} active scripts</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    script_order = list(st.session_state.get(
        "script_order",
        ["new_gaf", "spaces", "dates", "prev", "lineitem", "vendor", "combine"],
    ))

    for i, key in enumerate(script_order):
        icon, label, desc = SCRIPTS.get(key, ("📄", key, ""))
        flag = SCRIPT_TO_FLAG.get(key, f"s_{key}")
        is_on = st.session_state.get(flag, True)

        # Outer container: HTML card with name visible
        r1, r2, r3, r4, r5 = st.columns([0.25, 0.3, 5, 0.9, 0.55], gap="small", vertical_alignment="center")

        # Row index
        r1.markdown(
            f'<div style="font-size:11px;font-weight:800;color:#94A3B8;text-align:center;'
            f'font-family:\'JetBrains Mono\',monospace">{i+1:02d}</div>',
            unsafe_allow_html=True,
        )
        # Drag handle
        r2.markdown('<div style="color:#94A3B8;font-size:16px;text-align:center;cursor:grab">☰</div>',
                    unsafe_allow_html=True)
        # Name + description + checkbox on its own line
        with r3:
            ck = st.checkbox(
                f"{label}  —  {desc}",
                value=is_on,
                key=f"ck_{key}",
            )
            st.session_state[flag] = ck
            # Display a small row with script name visible
            st.markdown(
                f'<div style="display:inline-flex;align-items:center;gap:6px;'
                f'font-size:11px;color:#64748B;margin-top:-4px;margin-left:22px;font-weight:600">'
                f'<span class="gaf-chip gaf-chip-mute">SCRIPT</span>'
                f'<code style="background:#F1F5F9;padding:1px 6px;border-radius:4px;color:#0F172A">{key}</code>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Move buttons
        with r4:
            bc1, bc2 = st.columns(2, gap="small")
            if bc1.button("↑", key=f"up_{key}", disabled=(i == 0), help="Move up"):
                script_order[i], script_order[i-1] = script_order[i-1], script_order[i]
                st.session_state["script_order"] = script_order
                st.rerun()
            if bc2.button("↓", key=f"dn_{key}", disabled=(i == len(script_order) - 1), help="Move down"):
                script_order[i], script_order[i+1] = script_order[i+1], script_order[i]
                st.session_state["script_order"] = script_order
                st.rerun()

        # Remove button
        with r5:
            if st.button("✕", key=f"del_{key}", help="Remove script", type="secondary"):
                script_order = [k for k in script_order if k != key]
                st.session_state[flag] = False
                st.session_state["script_order"] = script_order
                st.rerun()

        st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)


def _render_vendor_subform():
    s_vendor = st.session_state.get(SCRIPT_TO_FLAG["vendor"], False)
    if not s_vendor:
        return
    st.markdown(
        '<div class="gaf-card gaf-card-brand" style="padding:14px 18px;margin-top:10px">'
        '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">'
        '<span style="font-size:14px">🏷️</span>'
        '<span style="font-size:13px;font-weight:800;color:#115E59;'
        'text-transform:uppercase;letter-spacing:.04em">VendorKey Replacement Settings</span></div>',
        unsafe_allow_html=True,
    )
    vk1, vk2 = st.columns(2)
    vk1.text_input("Old VendorKey value", value="1106371", key="vk_old")
    vk2.text_input("New VendorKey (blank = null)", value="", key="vk_new")
    st.markdown("</div>", unsafe_allow_html=True)


# ═════════════════════════════════════════════════════════════════════════════
def _render_run_step():
    card_open()
    _step(3, "Run Pipeline")

    src = st.session_state.get("source_json_path")
    if not src:
        empty_state("⏸️", "Upload a batch JSON in Step 1 to enable the pipeline.")
        card_close()
        return

    rc1, rc2 = st.columns([1, 2], gap="medium")
    with rc1:
        run_btn = st.button("▶  Run Pipeline", type="primary", width="stretch")
    with rc2:
        snapshots = get_snapshots()
        if snapshots:
            sc1, sc2 = st.columns([3, 1])
            opts = {s["timestamp"]: s for s in snapshots}
            sel = sc1.selectbox("Restore snapshot", ["-- Select --"] + list(opts.keys()),
                                label_visibility="collapsed")
            if sel != "-- Select --" and sc2.button("↩ Restore", key="restore_btn"):
                if restore_snapshot(opts[sel]["path"]):
                    st.success("Snapshot restored!", icon="✅")
                    st.rerun()
        else:
            st.caption("🕒 No snapshots available — a snapshot is taken automatically before each run.")

    if run_btn:
        _execute_pipeline(src)

    card_close()


def _execute_pipeline(src: str):
    clear_log()
    st.session_state["script_results"] = {}
    st.session_state["pipeline_done"] = False
    st.session_state["duplicate_results"] = None

    odir = wp("output_json_files")
    if os.path.isdir(odir):
        create_snapshot(odir)

    script_order = st.session_state.get(
        "script_order",
        ["new_gaf", "spaces", "dates", "prev", "lineitem", "vendor", "combine"],
    )
    steps = [k for k in script_order
             if st.session_state.get(SCRIPT_TO_FLAG.get(k, f"s_{k}"), True)]

    progress = st.progress(0, text="Initialising…")
    status = st.empty()

    res = st.session_state["script_results"]
    t0 = time.time()
    total = max(len(steps), 1)

    for i, step in enumerate(steps):
        pct = int(i / total * 100)
        n_files = len(os.listdir(odir)) if os.path.isdir(odir) else 0
        progress.progress(pct, text=f"Running {SCRIPTS[step][1]}… ({n_files} files)")
        status.info(f"⏳ Running **{SCRIPTS[step][1]}** · {n_files} files processed")

        try:
            if step == "new_gaf":
                r = run_new_gaf_script(src)
                odir = r["output_dir"]
                res["new_gaf"] = {"status": "ok" if not r["errors"] else "warn", "data": r}
            elif step == "spaces":
                r = run_spaces_script(odir)
                res["spaces"] = {"status": "ok" if not r["errors"] else "warn", "data": r}
            elif step == "dates":
                r = run_validate_dates(odir)
                res["dates"] = {"status": "ok" if r["total"] == 0 else "warn", "data": r}
            elif step == "prev":
                r = run_previous_script(odir)
                res["prev"] = {"status": "ok" if not r["flagged"] else "warn", "data": r}
            elif step == "lineitem":
                r = run_lineitem_amount(odir)
                res["lineitem"] = {"status": "ok" if not r["mismatches"] else "warn", "data": r}
            elif step == "vendor":
                nv = st.session_state.get("vk_new", "").strip()
                r = run_vendor_key_replace(odir, st.session_state.get("vk_old", ""),
                                           None if nv == "" else nv)
                res["vendor"] = {"status": "ok" if not r["errors"] else "warn", "data": r}
            elif step == "combine":
                st.session_state["duplicate_results"] = detect_duplicates(odir)
                r = combine_json(odir)
                res["combine"] = {"status": "ok" if not r["errors"] else "warn", "data": r}
        except Exception as e:
            res[step] = {"status": "err", "data": {"errors": [str(e)]}, "error": str(e)}
            log("err", f"Step {step} failed: {e}")

    elapsed = time.time() - t0
    progress.progress(100, text=f"✅ Done in {elapsed:.1f}s")
    status.success(f"✅ All steps finished in {elapsed:.1f}s")

    st.session_state["pipeline_done"] = True
    files_count = len(os.listdir(odir)) if os.path.isdir(odir) else 0
    log_run("pipeline", files_count, files_count, elapsed)
    st.rerun()


# ═════════════════════════════════════════════════════════════════════════════
def _render_results(res: dict):
    section_title("📊 Pipeline Results")

    # Compact status cards in a responsive grid (4 per row on wide screens)
    items = list(res.items())
    per_row = 4
    rows = [items[i:i+per_row] for i in range(0, len(items), per_row)]

    for batch in rows:
        cols = st.columns(len(batch), gap="small")
        for col, (key, r) in zip(cols, batch):
            icon, label, _ = SCRIPTS.get(key, ("📄", key, ""))
            status = r["status"]
            if status == "ok":
                dot, kind, txt = "ok", "ok", "Passed"
            elif status == "warn":
                dot, kind, txt = "warn", "warn", "Warnings"
            else:
                dot, kind, txt = "err", "err", "Failed"
            col.markdown(
                f'<div class="gaf-status-card gaf-status-{kind}">'
                f'<div class="gaf-status-icon">{icon}</div>'
                f'<div style="flex:1;min-width:0">'
                f'<div class="gaf-status-text">{label}</div>'
                f'<div class="gaf-status-sub">'
                f'<span class="gaf-dot gaf-dot-{dot}"></span> {txt}'
                f' · <code style="font-size:10px;background:transparent;padding:0">{key}</code>'
                f'</div></div></div>',
                unsafe_allow_html=True,
            )

    # Validation summary panel
    _render_error_summary(res)

    # Step details with modern tabs
    divider()
    st.markdown(
        '<div class="gaf-section-title"><div class="gaf-section-bar"></div>Step Details</div>',
        unsafe_allow_html=True,
    )
    tab_labels = [f"{SCRIPTS.get(k, ('📄', k))[0]} {SCRIPTS.get(k, ('📄', k))[1]}" for k in res]
    tabs = st.tabs(tab_labels)
    for tab, (key, r) in zip(tabs, res.items()):
        with tab:
            _render_step_detail(key, r)


def _render_error_summary(res: dict):
    """Render the validation summary as compact status cards."""
    err_counts = {
        "dates":    ("📅 Date Validation",        len(res.get("dates",    {}).get("data", {}).get("flat", []))),
        "lineitem": ("🔢 Line Item Amount",       len(res.get("lineitem", {}).get("data", {}).get("mismatches", []))),
        "prev":     ("💰 Previous Balance Filter", len(res.get("prev",     {}).get("data", {}).get("flagged", []))),
    }
    total_issues = sum(n for _, n in err_counts.values())
    if not total_issues:
        # All-pass card
        card_open("success")
        st.markdown(
            '<div class="gaf-card-header">'
            '<h3 class="gaf-card-title">✅ Validation Summary — All Checks Passed</h3>'
            '<span class="gaf-chip gaf-chip-ok">CLEAN</span></div>'
            '<div style="font-size:13px;color:#166534;font-weight:600;padding:6px 0">'
            'No date, line-item or balance issues were detected in this run.</div>',
            unsafe_allow_html=True,
        )
        card_close()
        return
    card_open("error")
    st.markdown(
        '<div class="gaf-card-header">'
        '<h3 class="gaf-card-title">⚠️ Validation Summary</h3>'
        f'<span class="gaf-chip gaf-chip-err">{total_issues} ISSUES</span></div>',
        unsafe_allow_html=True,
    )
    # Compact status cards in a row
    cs = st.columns(len(err_counts), gap="small")
    for col, (k, (label, n)) in zip(cs, err_counts.items()):
        if n:
            col.markdown(
                f'<div class="gaf-status-card gaf-status-err">'
                f'<div class="gaf-status-icon">⚠️</div>'
                f'<div style="flex:1;min-width:0">'
                f'<div class="gaf-status-text">{label}</div>'
                f'<div class="gaf-status-sub">{n} issue(s)</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
    card_close()


def _render_step_detail(key: str, r: dict):
    d = r["data"]
    if key == "new_gaf":
        st.success(f"**{d['count']}** files written to `output_json_files/`", icon="✅")
        if d["errors"]:
            with st.expander(f"⚠️ {len(d['errors'])} error(s)"):
                for e in d["errors"]:
                    st.code(e)
        odir = d.get("output_dir", "")
        if os.path.isdir(odir):
            _render_file_table(odir, prefix="newgaf")
    elif key == "spaces":
        if d["fixed"] == 0:
            st.success("No string-typed numeric fields found — data looks clean.", icon="✅")
        else:
            st.warning(f"**{d['fixed']}** files had string-typed fields — fixed in place.", icon="⚠️")
        if d["errors"]:
            with st.expander("Errors"):
                for e in d["errors"]:
                    st.code(e)
    elif key == "dates":
        if d["total"] == 0:
            st.success("All date fields are valid ✓", icon="✅")
        else:
            st.warning(f"**{d['total']}** date format issues in **{len(d['file_errors'])}** files", icon="⚠️")
            st.dataframe(_safe_df(d["flat"]), width="stretch", height=280)
            odir = st.session_state.get("output_dir", "")
            for fn in list(d["file_errors"].keys())[:5]:
                fp = os.path.join(odir, fn)
                if os.path.isfile(fp) and st.button(f"✏️ Edit {fn}", key=f"de_{fn}"):
                    st.session_state["edit_target"] = fp
                    st.session_state["current_page"] = "json_editor"
                    st.rerun()
    elif key == "prev":
        if not d["flagged"]:
            st.success("No invoices with PreviousUnpaidBalance ✓", icon="✅")
        else:
            st.warning(f"**{len(d['flagged'])}** invoices flagged → copied to `filtered_jsons/`", icon="⚠️")
            st.dataframe(_safe_df(d["flagged"]), width="stretch", height=260)
    elif key == "lineitem":
        if not d["mismatches"]:
            st.success("All line item amounts verified ✓", icon="✅")
        else:
            st.warning(f"**{len(d['mismatches'])}** amount mismatch(es)", icon="⚠️")
            st.dataframe(_safe_df(d["mismatches"]), width="stretch", height=300)
            odir = st.session_state.get("output_dir", "")
            seen = set()
            for mm in d["mismatches"][:5]:
                fp = os.path.join(odir, mm["File"])
                if os.path.isfile(fp) and mm["File"] not in seen:
                    seen.add(mm["File"])
                    if st.button(f"✏️ Edit {mm['File']}", key=f"le_{mm['File']}"):
                        st.session_state["edit_target"] = fp
                        st.session_state["current_page"] = "json_editor"
                        st.rerun()
    elif key == "vendor":
        st.success(f"**{d['updated']}** / {d['found']} files updated", icon="✅")
        if d["errors"]:
            with st.expander("Errors"):
                for e in d["errors"]:
                    st.code(e)
    elif key == "combine":
        st.success(f"**{d['count']}** files combined → `combined_output.json`", icon="✅")
        if d["errors"]:
            with st.expander("Errors"):
                for e in d["errors"]:
                    st.code(e)


def _render_file_table(folder: str, prefix: str = "f"):
    """Render a professional, searchable file table for a folder."""
    if not os.path.isdir(folder):
        empty_state("📁", "Folder not found.")
        return
    files = sorted([f for f in os.listdir(folder) if f.endswith(".json")])
    if not files:
        empty_state("📄", "No files in this folder yet.")
        return
    rows = []
    for fn in files:
        fp = os.path.join(folder, fn)
        try:
            sz = os.path.getsize(fp)
            with open(fp, "r", encoding="utf-8") as f:
                obj = json.load(f)
            inv = obj.get("InvoiceNumber", "—") if isinstance(obj, dict) else "—"
            vend = obj.get("VendorName", "—") if isinstance(obj, dict) else "—"
            date = obj.get("Date", "—") if isinstance(obj, dict) else "—"
            # Compute status
            status = "ok"
            if isinstance(obj, dict):
                if obj.get("Issues"):
                    status = "warn"
                if not obj.get("InvoiceNumber") or not obj.get("VendorKey"):
                    status = "err"
        except Exception:
            inv = vend = date = "—"; sz = 0; status = "err"
        rows.append({
            "file": fn, "size": sz, "invoice": inv, "vendor": vend,
            "date": date, "path": fp, "status": status,
        })
    df = pd.DataFrame(rows)
    f1, f2, f3 = st.columns([3, 1.4, 1.4], gap="small")
    search = f1.text_input("🔍 Search", key=f"{prefix}_search",
                            placeholder="file / invoice / vendor", label_visibility="collapsed")
    sort_by = f2.selectbox("Sort by", ["file", "invoice", "vendor", "date", "size"],
                           key=f"{prefix}_sort", label_visibility="collapsed")
    f3.selectbox("Status", ["All", "✅ OK", "⚠️ Warn", "❌ Error"],
                 key=f"{prefix}_status", label_visibility="collapsed")
    if search:
        s = search.lower()
        df = df[df.apply(lambda r: s in str(r["file"]).lower()
                         or s in str(r["invoice"]).lower()
                         or s in str(r["vendor"]).lower(), axis=1)]
    df = df.sort_values(sort_by, ascending=True).reset_index(drop=True)
    st.caption(f"Showing {len(df)} of {len(rows)} files")
    # Build professional table
    html = ['<table class="gaf-filetbl"><thead><tr>',
            '<th>Status</th><th>File</th><th>Invoice</th><th>Vendor</th>',
            '<th>Date</th><th>Size</th><th>Actions</th>',
            '</tr></thead><tbody>']
    _badge = {
        "ok":   ('<span class="gaf-chip gaf-chip-ok">✓ OK</span>'),
        "warn": ('<span class="gaf-chip gaf-chip-warn">⚠ WARN</span>'),
        "err":  ('<span class="gaf-chip gaf-chip-err">✗ ERR</span>'),
    }
    for _, r in df.head(50).iterrows():
        size = r["size"]
        if size < 1024:      sz = f"{size} B"
        elif size < 1024**2: sz = f"{size/1024:.1f} KB"
        else:                sz = f"{size/1024**2:.2f} MB"
        html.append(
            f'<tr>'
            f'<td>{_badge.get(r["status"], _badge["ok"])}</td>'
            f'<td><span class="gaf-fname">{r["file"]}</span></td>'
            f'<td>{r["invoice"]}</td>'
            f'<td>{r["vendor"]}</td>'
            f'<td>{r["date"]}</td>'
            f'<td><span style="color:#64748B;font-size:12px">{sz}</span></td>'
            f'<td>'
            f'<a class="gaf-link" href="#" onclick="return false">Edit</a> · '
            f'<a class="gaf-link" href="#" onclick="return false">Download</a>'
            f'</td>'
            f'</tr>'
        )
    html.append('</tbody></table>')
    st.markdown("\n".join(html), unsafe_allow_html=True)

    # Per-row streamlit buttons for first 8 visible rows
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    section_title("🛠 Quick Actions")
    for _, r in df.head(8).iterrows():
        c1, c2, c3, c4 = st.columns([5, 1, 1, 1], gap="small")
        c1.markdown(
            f'<div style="display:flex;align-items:center;gap:8px;padding:4px 0">'
            f'{_badge.get(r["status"], _badge["ok"])}'
            f'<code style="font-size:12px;color:#0F172A;font-weight:600">{r["file"]}</code>'
            f'</div>', unsafe_allow_html=True)
        if c2.button("✏️", key=f"{prefix}_e_{r['path']}", help="Edit", type="secondary"):
            st.session_state["edit_target"] = r["path"]
            st.session_state["current_page"] = "json_editor"
            st.rerun()
        try:
            with open(r["path"], "rb") as f:
                data = f.read()
            c3.download_button("⬇", data=data, file_name=r["file"],
                               mime="application/json", key=f"{prefix}_d_{r['path']}",
                               help="Download", type="secondary")
        except Exception:
            c3.button("⬇", key=f"{prefix}_dn_{r['path']}", disabled=True)
        c4.button("👁", key=f"{prefix}_v_{r['path']}", help="Preview", type="secondary")


def _render_duplicates():
    """Render the duplicate-detection section as expandable accordions."""
    dup_res = st.session_state.get("duplicate_results")
    if not dup_res:
        return
    divider()
    section_title("⚠️ Duplicates Detected")
    total = sum(len(v) for v in dup_res.values())
    if total == 0:
        card_open("success")
        st.markdown(
            '<div class="gaf-card-header">'
            '<h3 class="gaf-card-title">✅ No Duplicates</h3>'
            '<span class="gaf-chip gaf-chip-ok">UNIQUE</span></div>'
            '<div style="font-size:13px;color:#166534;font-weight:600">'
            'Pipeline data is unique — no duplicate invoices detected.</div>',
            unsafe_allow_html=True,
        )
        card_close()
        return
    card_open("warn")
    st.markdown(
        '<div class="gaf-card-header">'
        '<h3 class="gaf-card-title">⚠️ Duplicates Found</h3>'
        f'<span class="gaf-chip gaf-chip-warn">{total} GROUPS</span></div>',
        unsafe_allow_html=True,
    )
    sev_map = {"same_invoice_number": ("err", "HIGH"),
               "same_pdf":             ("err", "HIGH"),
               "same_vendor_date":     ("warn", "MEDIUM"),
               "same_invoice_vendor":  ("warn", "MEDIUM")}
    label_map = {
        "same_invoice_number": "Same Invoice Number",
        "same_pdf":             "Same PDF Source",
        "same_vendor_date":     "Same Vendor & Date",
        "same_invoice_vendor":  "Same Invoice + Vendor",
    }
    # Summary chips
    sum_cols = st.columns(len(dup_res), gap="small")
    for col, (dtype, items) in zip(sum_cols, dup_res.items()):
        if not items:
            continue
        sev, _ = sev_map.get(dtype, ("warn", "MEDIUM"))
        col.markdown(
            f'<div class="gaf-status-card gaf-status-{sev}">'
            f'<div class="gaf-status-icon">📄</div>'
            f'<div style="flex:1;min-width:0">'
            f'<div class="gaf-status-text">{label_map.get(dtype, dtype)}</div>'
            f'<div class="gaf-status-sub">{len(items)} group(s)</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    # Group-by-type expanders
    for dtype, items in dup_res.items():
        if not items:
            continue
        sev, sev_lbl = sev_map.get(dtype, ("warn", "MEDIUM"))
        with st.expander(
            f'<span class="gaf-chip gaf-chip-{sev}" style="margin-right:6px">{sev_lbl}</span>'
            f'<strong style="color:#0F172A">{label_map.get(dtype, dtype)}</strong>'
            f' &nbsp;·&nbsp; {len(items)} group(s)',
            expanded=False,
        ):
            search = st.text_input("🔍 Filter", key=f"dup_{dtype}_search",
                                   placeholder="invoice / vendor / date", label_visibility="collapsed")
            for idx, it in enumerate(items):
                if "value" in it:
                    title = f"#{it.get('value','?')}"
                else:
                    title = f"VK:{it.get('VendorKey','?')} · {it.get('Date','?')}"
                if search and search.lower() not in title.lower():
                    continue
                files = it.get("files", [])
                st.markdown(
                    f'<div class="gaf-status-card" style="margin-bottom:6px;padding:10px 14px">'
                    f'<div class="gaf-status-icon">📄</div>'
                    f'<div style="flex:1;min-width:0">'
                    f'<div class="gaf-status-text">{title}</div>'
                    f'<div class="gaf-status-sub">'
                    f'{len(files)} file(s): '
                    f'<code style="font-size:10px;color:#0F172A">'
                    f'{", ".join(files[:3])}{"…" if len(files) > 3 else ""}'
                    f'</code></div></div></div>',
                    unsafe_allow_html=True,
                )
    card_close()


def _render_checklist():
    divider()
    section_title("✅ Checklist Keyword Validation")
    card_open()
    combined = st.session_state.get("combined_json_path")
    if not combined or not os.path.isfile(combined):
        empty_state("🔒", "Enable 'Combine JSON' in the pipeline and re-run to unlock checklist validation.",
                    title="Checklist Locked")
    else:
        kw_text = st.text_area(
            "Keywords (one per line or comma-separated)",
            value="\n".join(st.session_state.get("checklist_keywords", [])),
            height=140, key="cl_kw",
        )
        if st.button("✅ Run Checklist", type="primary"):
            kws = [k.strip() for ln in kw_text.splitlines() for k in ln.split(",") if k.strip()]
            st.session_state["checklist_keywords"] = kws
            with st.spinner("Scanning combined JSON…"):
                cr = run_checklist(combined, kws)
                st.session_state["checklist_results"] = cr
            st.rerun()
        cr = st.session_state.get("checklist_results")
        if cr:
            found_n = sum(1 for v in cr.values() if v["found"])
            miss_n = len(cr) - found_n
            kpi_row([
                {"label": "Total Keywords", "value": str(len(cr)), "icon": "🔑"},
                {"label": "Found",          "value": str(found_n), "sub": f"{found_n*100//max(len(cr),1)}%",
                 "icon": "✅"},
                {"label": "Missing",        "value": str(miss_n), "icon": "❌"},
                {"label": "Occurrences",    "value": str(sum(v["occurrences"] for v in cr.values())),
                 "icon": "🔢"},
            ])
            rows = [
                {"Keyword": kw,
                 "Status": "✅ Found" if v["found"] else "❌ Missing",
                 "Occurrences": str(v["occurrences"]),
                 "In Invoices": str(len(v["invoices"]))}
                for kw, v in cr.items()
            ]
            st.dataframe(_safe_df(rows), width="stretch", height=320, hide_index=True)
    card_close()


def _render_downloads():
    divider()
    section_title("⬇️ Download Center")
    card_open()
    dl1, dl2, dl3 = st.columns(3, gap="medium")
    with dl1:
        st.markdown('<div style="font-size:14px;font-weight:800;color:#0F172A;margin-bottom:4px">📦 Full Bundle</div>'
                    '<div style="font-size:12px;color:#475569;margin-bottom:10px">ZIP of all output folders</div>',
                    unsafe_allow_html=True)
        if st.button("Build ZIP", key="dl_zip", width="stretch"):
            with st.spinner("Zipping…"):
                zb = build_zip()
            ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            st.download_button("⬇️ Download output.zip", data=zb,
                               file_name=f"GAF_Output_{ts}.zip", mime="application/zip",
                               width="stretch")
    with dl2:
        st.markdown('<div style="font-size:14px;font-weight:800;color:#0F172A;margin-bottom:4px">🗂️ Combined JSON</div>'
                    '<div style="font-size:12px;color:#475569;margin-bottom:10px">Merged output</div>',
                    unsafe_allow_html=True)
        cp = st.session_state.get("combined_json_path")
        if cp and os.path.isfile(cp):
            with open(cp, "rb") as f:
                st.download_button("⬇️ Download combined.json", data=f.read(),
                                   file_name="combined_output.json", mime="application/json",
                                   width="stretch")
        else:
            st.caption("Not available")
    with dl3:
        st.markdown('<div style="font-size:14px;font-weight:800;color:#0F172A;margin-bottom:4px">📄 Validation Report</div>'
                    '<div style="font-size:12px;color:#475569;margin-bottom:10px">Excel report with all results</div>',
                    unsafe_allow_html=True)
        if st.session_state.get("script_results"):
            if st.button("Generate report", key="dl_report", width="stretch"):
                st.session_state["report_bytes"] = None
                with st.spinner("Generating report…"):
                    report_bytes = generate_batch_report(
                        st.session_state["script_results"],
                        st.session_state.get("checklist_results"),
                        st.session_state.get("checklist_42_results"),
                    )
                st.session_state["report_bytes"] = report_bytes
                st.rerun()
            if st.session_state.get("report_bytes"):
                st.download_button(
                    "⬇️ Download report.xlsx",
                    data=st.session_state["report_bytes"],
                    file_name="batch_validation_report.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                )
    card_close()


def _render_log_preview():
    logs = st.session_state.get("pipeline_log", [])
    if not logs:
        return
    divider()
    section_title("📋 Live Log")
    card_open()
    html = ['<div class="gaf-log">']
    for e in logs[-80:]:
        cls = f"gaf-log-{e.get('level', 'info')}"
        html.append(
            f'<div class="gaf-log-line">'
            f'<span class="gaf-log-ts">{e.get("ts", "")}</span>'
            f'<span class="{cls}">{e.get("msg", "")}</span>'
            f'</div>'
        )
    html.append('</div>')
    st.markdown("\n".join(html), unsafe_allow_html=True)
    card_close()

