"""views/json_editor.py  v4.0 — modern JSON editor

Major UI upgrades:
  - Compact page header
  - Tabs for Edit / Preview / Field Summary / Diff
  - Global search across output + filtered folders
  - Bulk-edit helper
"""
import os, json, hashlib
import streamlit as st
import pandas as pd

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close,
)
from core.engine import wp, get_workspace, log, combine_json


def _session_state_key(prefix: str, path: str) -> str:
    safe = hashlib.md5(os.path.abspath(path).encode("utf-8")).hexdigest()
    return f"{prefix}_{safe}"


def render():
    page_header("✏️", "JSON Editor",
                "Open, edit, validate and save individual JSON files")

    output_dir  = st.session_state.get("output_dir")
    filtered_dir = st.session_state.get("filtered_dir")

    # ── Global search ──────────────────────────────────────────────────────
    with st.expander("🔍 Global Invoice Search", expanded=False):
        search_inv = st.text_input("Search by Invoice Number, Vendor Name, or any field",
                                   placeholder="e.g. 659950 or Vendor ABC",
                                   key="global_search", label_visibility="collapsed")
        if search_inv:
            matches = []
            for d, prefix in [(output_dir, "output/"), (filtered_dir, "filtered/")]:
                if not d or not os.path.isdir(d):
                    continue
                for fn in os.listdir(d):
                    if not fn.endswith(".json"):
                        continue
                    fp = os.path.join(d, fn)
                    try:
                        with open(fp, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        raw = json.dumps(data, default=str)
                        if search_inv.lower() in raw.lower():
                            matches.append((f"{prefix}{fn}", fp, data))
                    except Exception:
                        pass
            if matches:
                st.success(f"Found **{len(matches)}** matching file(s)", icon="✅")
                for lbl, fp, data in matches[:30]:
                    cs1, cs2, cs3 = st.columns([3, 2, 2], gap="small")
                    inv = data.get("InvoiceNumber", "?")
                    vend = data.get("VendorName", "?")
                    cs1.markdown(f'<code style="font-size:12px">{lbl}</code>',
                                 unsafe_allow_html=True)
                    cs2.markdown(chip(f"INV #{inv}", "info") + " " + chip(str(vend)[:24], "mute"),
                                 unsafe_allow_html=True)
                    if cs3.button("Open", key=f"gs_{fp}"):
                        st.session_state["edit_target"] = fp
                        st.rerun()
            else:
                st.warning("No matches found across output and filtered folders.", icon="⚠️")

    # ── Bulk edit ──────────────────────────────────────────────────────────
    with st.expander("🛠️ Bulk Edit (apply to ALL output JSON files)", expanded=False):
        bulk_col, bulk_val = st.columns(2)
        with bulk_col:
            bulk_field = st.text_input("Field name", placeholder="e.g. UpdatedBy", key="bulk_field")
        with bulk_val:
            bulk_value = st.text_input("New value", placeholder="e.g. Reviewed", key="bulk_value")
        if st.button("Apply to ALL files", type="secondary",
                     disabled=not all([bulk_field, output_dir])):
            count = 0
            for d in [output_dir, filtered_dir]:
                if not d or not os.path.isdir(d):
                    continue
                for fn in os.listdir(d):
                    if not fn.endswith(".json"):
                        continue
                    fp = os.path.join(d, fn)
                    try:
                        with open(fp, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        data[bulk_field] = bulk_value
                        with open(fp, "w", encoding="utf-8") as f:
                            json.dump(data, f, indent=4, default=str)
                        count += 1
                    except Exception as e:
                        st.error(f"Failed on {fn}: {e}")
            st.success(f"Updated `{bulk_field}` = `{bulk_value}` in {count} file(s).", icon="✅")
            st.rerun()

    divider()

    # ── File picker ────────────────────────────────────────────────────────
    file_map: dict = {}
    for d, prefix in [(output_dir, "output/"), (filtered_dir, "filtered/")]:
        if d and os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".json"):
                    file_map[f"{prefix}{fn}"] = os.path.join(d, fn)

    col_up, col_sel = st.columns([2, 3], gap="medium")
    with col_up:
        st.markdown("**📤 Upload a JSON file to edit**")
        uf = st.file_uploader("json_upload", type=["json"],
                              label_visibility="collapsed", key="je_up")
        if uf:
            dest = wp(f"edit_{uf.name}")
            with open(dest, "wb") as f:
                f.write(uf.read())
            st.session_state["edit_target"] = dest
            file_map[f"uploaded/{uf.name}"] = dest
            st.success(f"Loaded {uf.name}", icon="✅")

    with col_sel:
        if not file_map:
            empty_state("📂", "Run the pipeline first, or upload a JSON file.")
            return
        labels = list(file_map.keys())
        default_label = labels[0]
        et = st.session_state.get("edit_target", "")
        for lbl, path in file_map.items():
            if path == et:
                default_label = lbl
                break
        chosen_label = st.selectbox("Select file", labels,
                                    index=labels.index(default_label), key="je_sel")
        chosen_path = file_map[chosen_label]
        st.session_state["edit_target"] = chosen_path

    if not chosen_path or not os.path.isfile(chosen_path):
        st.warning("File not found on disk.", icon="⚠️")
        return

    # ── Load file into cache ───────────────────────────────────────────────
    ck = _session_state_key("je_content", chosen_path)
    ta_key = _session_state_key("je_text", chosen_path)
    if ck not in st.session_state:
        try:
            with open(chosen_path, "r", encoding="utf-8") as f:
                raw = f.read()
            try:
                st.session_state[ck] = json.dumps(json.loads(raw), indent=4, default=str)
            except Exception:
                st.session_state[ck] = raw
        except Exception as e:
            st.error(f"Cannot read file: {e}")
            return

    if ta_key not in st.session_state:
        st.session_state[ta_key] = st.session_state[ck]

    st.markdown(
        f'<div style="font-size:13px;color:#64748B;margin:6px 0 10px;display:flex;'
        f'align-items:center;gap:10px">'
        f'<span style="color:#0F172A;font-weight:700">📄 {os.path.basename(chosen_path)}</span>'
        f'<span style="color:#94A3B8">·</span>'
        f'<span>{os.path.getsize(chosen_path)//1024 or "<1"} KB</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    editor_tab, preview_tab, summary_tab, diff_tab = st.tabs(
        ["📝 Editor", "🔍 Preview", "📋 Field Summary", "🔀 Diff"])

    with editor_tab:
        content = st.text_area(
            "json_content",
            height=480, key=ta_key, label_visibility="collapsed",
        )
        st.session_state[ck] = content

        c1, c2, c3, c4 = st.columns([1, 1, 1, 1], gap="small")
        with c1:
            if st.button("🔍 Validate", width="stretch"):
                try:
                    json.loads(content)
                    st.success("Valid JSON ✓", icon="✅")
                except json.JSONDecodeError as e:
                    st.error(f"Invalid: {e}", icon="❌")
        with c2:
            if st.button("✨ Format", width="stretch"):
                try:
                    pretty = json.dumps(json.loads(content), indent=4, default=str)
                    st.session_state[ck] = pretty
                    st.session_state[ta_key] = pretty
                    st.rerun()
                except Exception as e:
                    st.error(f"Cannot format: {e}")
        with c3:
            if st.button("💾 Save", type="primary", width="stretch"):
                try:
                    save_content = content
                    parsed = json.loads(save_content)

                    if os.path.isfile(chosen_path):
                        with open(chosen_path, "r", encoding="utf-8") as f:
                            old_content = f.read()
                    else:
                        old_content = ""

                    # Atomic write: write to tmp file then replace
                    tmp_path = f"{chosen_path}.tmp"
                    try:
                        with open(tmp_path, "w", encoding="utf-8") as f:
                            json.dump(parsed, f, indent=4, default=str)
                            f.flush()
                            os.fsync(f.fileno())
                        os.replace(tmp_path, chosen_path)
                    except Exception as e:
                        # Clean up tmp file if it still exists
                        if os.path.isfile(tmp_path):
                            try:
                                os.remove(tmp_path)
                            except Exception:
                                pass
                        raise RuntimeError(f"File write failed: {e}")

                    # Verify the write by reading back and re-parsing
                    if not os.path.isfile(chosen_path):
                        raise RuntimeError("File does not exist after save attempt")
                    if os.path.getsize(chosen_path) == 0:
                        raise RuntimeError("Saved file is empty")

                    with open(chosen_path, "r", encoding="utf-8") as f:
                        verified = f.read()
                    try:
                        verified_json = json.loads(verified)
                    except Exception as e:
                        raise ValueError(f"Saved file did not round-trip: {e}")

                    new_content = json.dumps(verified_json, indent=4, default=str)
                    st.session_state[f"diff_{chosen_path}"] = (old_content, new_content)
                    log("ok", f"Saved {os.path.basename(chosen_path)}")

                    # Clear cache keys so the file is re-read fresh from disk on next render
                    for key in [ck, ta_key]:
                        if key in st.session_state:
                            del st.session_state[key]

                    # If this file lives in the workspace output folder, refresh the combined JSON
                    try:
                        out_dir = st.session_state.get("output_dir")
                        if out_dir and os.path.abspath(chosen_path).startswith(os.path.abspath(out_dir)):
                            combine_json(out_dir)
                            # clear analytics snapshot so KPI trends recalc
                            if "anl_prev_snapshot" in st.session_state:
                                del st.session_state["anl_prev_snapshot"]
                    except Exception:
                        pass

                    st.success("Saved ✅", icon="✅")
                    st.rerun()
                except json.JSONDecodeError as e:
                    st.error(f"Fix JSON errors before saving: {e}")
                except Exception as e:
                    st.error(f"Unable to save file: {e}")
        with c4:
            st.download_button(
                "⬇️ Download", data=content.encode("utf-8"),
                file_name=os.path.basename(chosen_path),
                mime="application/json", width="stretch",
            )
        if st.button("🔄 Reload from disk"):
            for key in [ck, ta_key]:
                if key in st.session_state:
                    del st.session_state[key]
            st.rerun()

    with preview_tab:
        try:
            st.json(json.loads(content), expanded=2)
        except Exception:
            st.warning("Fix JSON syntax in the Editor tab to see preview.", icon="⚠️")

    with summary_tab:
        try:
            parsed = json.loads(content)
        except Exception:
            st.warning("Fix JSON syntax first.", icon="⚠️")
            return

        HEADER = [
            "Id", "InvoiceNumber", "VendorKey", "VendorName", "CustomerName",
            "Date", "SubTotal", "TotalTax", "InvoiceTotal", "AmountDue",
            "PreviousUnpaidBalance",
        ]
        hrows = [{"Field": k, "Value": str(parsed.get(k, ""))} for k in HEADER]
        st.markdown("**Invoice Header**")
        hdf = pd.DataFrame(hrows).astype(str)
        st.dataframe(hdf, width="stretch", hide_index=True, height=320)

        lis = parsed.get("LineItems", [])
        if lis:
            st.markdown(f"**Line Items — {len(lis)} row(s)**")
            li_rows = []
            for li in lis:
                li_rows.append({
                    "Order":       str(li.get("Order", "")),
                    "Description": str(li.get("Description", ""))[:50],
                    "Qty":         str(li.get("Quantity", "")),
                    "Unit":        str(li.get("Unit", "")),
                    "UnitPrice":   str(li.get("UnitPrice", "")),
                    "Amount":      str(li.get("Amount", "")),
                    "Issues":      ", ".join(li.get("Issues") or []) or "—",
                })
            lidf = pd.DataFrame(li_rows).astype(str)
            st.dataframe(lidf, width="stretch", height=300, hide_index=True)

        if parsed.get("Issues"):
            st.warning(f"Invoice-level issues: {', '.join(str(i) for i in parsed['Issues'])}",
                       icon="⚠️")

    with diff_tab:
        diff_key = f"diff_{chosen_path}"
        if diff_key in st.session_state:
            old_c, new_c = st.session_state[diff_key]
            if old_c == new_c:
                st.info("No changes detected (file on disk matches editor content).")
            else:
                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown("**Before (disk)**")
                    st.code(old_c or "(empty)", language="json")
                with col_b:
                    st.markdown("**After (editor)**")
                    st.code(new_c, language="json")
                if st.button("🔄 Refresh Diff"):
                    st.rerun()
        else:
            st.info("Save the file in the Editor tab to see a before/after diff.")
