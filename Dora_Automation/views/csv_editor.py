"""views/csv_editor.py  v4.0 — modern CSV/Excel editor

Major UI upgrades:
  - KPI strip (rows/cols/empty/file)
  - Toolbar with search/filter/sort
  - Tabs for Edit / Columns / Find&Replace / Convert / Export
"""
import io, os, json
import streamlit as st
import pandas as pd

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close,
)
from core.engine import wp, log


def _load_df(path_or_buf) -> pd.DataFrame:
    if isinstance(path_or_buf, str):
        if path_or_buf.endswith(".csv"):
            df = pd.read_csv(path_or_buf, dtype=str, keep_default_na=False)
        else:
            df = pd.read_excel(path_or_buf, dtype=str)
    else:
        name = getattr(path_or_buf, "name", "x.csv")
        if name.endswith(".csv"):
            df = pd.read_csv(path_or_buf, dtype=str, keep_default_na=False)
        else:
            df = pd.read_excel(path_or_buf, dtype=str)
    return df.fillna("")


def render():
    page_header("📊", "CSV / Excel Editor",
                "Upload, edit, filter, find & replace, then export")

    src = st.session_state.get("source_csv_path")

    # ── Upload card ────────────────────────────────────────────────────────
    card_open()
    st.markdown("**📤 Upload CSV or Excel file**")
    uf = st.file_uploader("csv_up", type=["csv", "xlsx", "xls"],
                          label_visibility="collapsed", key="csv_up")
    if uf:
        dest = wp(uf.name)
        with open(dest, "wb") as f:
            f.write(uf.read())
        st.session_state["source_csv_path"] = dest
        src = dest
        st.session_state.pop("csv_df", None)
        st.success(f"✅ Loaded {uf.name}", icon="✅")
    card_close()

    if not src:
        empty_state("📂", "Upload a CSV or Excel file above to start editing.")
        return

    if "csv_df" not in st.session_state:
        try:
            st.session_state["csv_df"] = _load_df(src)
            log("info", f"CSV Editor: loaded {os.path.basename(src)}")
        except Exception as e:
            st.error(f"Could not read file: {e}", icon="❌")
            return

    df: pd.DataFrame = st.session_state["csv_df"]

    # ── Stats ──────────────────────────────────────────────────────────────
    kpi_row([
        {"label": "Rows",         "value": f"{len(df):,}"},
        {"label": "Columns",      "value": str(len(df.columns))},
        {"label": "Empty cells",  "value": f"{int((df == '').sum().sum()):,}"},
        {"label": "File",         "value": os.path.basename(src)[:24],
         "sub": f"{os.path.getsize(src)//1024} KB"},
    ])

    divider()

    # ── Filter / sort toolbar ──────────────────────────────────────────────
    card_open()
    st.markdown("**🔎 Filter & Sort**")
    t1, t2, t3, t4 = st.columns([3, 2, 2, 2], gap="small")
    search   = t1.text_input("🔍 Search all columns", key="csv_search")
    fcol     = t2.selectbox("Filter column", ["(all)"] + list(df.columns), key="csv_fc")
    fval     = t3.text_input("Filter value", key="csv_fv")
    scol     = t4.selectbox("Sort by", ["(none)"] + list(df.columns), key="csv_sc")
    sasc     = st.radio("Sort order", ["Asc ↑", "Desc ↓"], horizontal=True, key="csv_so")
    card_close()

    view = df.copy()
    if search:
        mask = view.apply(lambda c: c.str.contains(search, case=False, na=False)).any(axis=1)
        view = view[mask]
    if fcol != "(all)" and fval:
        view = view[view[fcol].str.contains(fval, case=False, na=False)]
    if scol != "(none)":
        view = view.sort_values(scol, ascending=(sasc == "Asc ↑"))

    st.caption(f"Showing {len(view)} of {len(df)} rows")

    # ── Editable grid ──────────────────────────────────────────────────────
    card_open()
    st.markdown("**✏️ Editable Grid** &nbsp; " + chip("ADD / DELETE ROWS", "info"),
                unsafe_allow_html=True)
    edited = st.data_editor(
        view.reset_index(drop=True), width="stretch",
        num_rows="dynamic", height=420, key="csv_grid",
    )
    if not search and fcol == "(all)":
        st.session_state["csv_df"] = edited.astype(str).fillna("")
        df = st.session_state["csv_df"]
    card_close()

    # ── Column operations ──────────────────────────────────────────────────
    card_open()
    st.markdown("**🛠️ Column Operations**")
    op1, op2, op3 = st.columns(3, gap="medium")
    with op1:
        st.markdown("*Add column*")
        nc_name = st.text_input("Name", key="nc_name")
        nc_def  = st.text_input("Default value", key="nc_def")
        if st.button("➕ Add", key="nc_add"):
            if nc_name and nc_name not in df.columns:
                df[nc_name] = nc_def
                st.session_state["csv_df"] = df
                st.rerun()
    with op2:
        st.markdown("*Delete column*")
        dc = st.selectbox("Column", df.columns.tolist(), key="dc_col")
        if st.button("🗑️ Delete", key="dc_del"):
            st.session_state["csv_df"] = df.drop(columns=[dc])
            st.rerun()
    with op3:
        st.markdown("*Rename column*")
        rc_src = st.selectbox("From", df.columns.tolist(), key="rc_src")
        rc_dst = st.text_input("To", key="rc_dst")
        if st.button("✏️ Rename", key="rc_ren") and rc_dst:
            st.session_state["csv_df"] = df.rename(columns={rc_src: rc_dst})
            st.rerun()
    card_close()

    # ── Find & Replace ─────────────────────────────────────────────────────
    card_open()
    st.markdown("**🔄 Find & Replace**")
    fr1, fr2, fr3, fr4 = st.columns([2, 2, 2, 1], gap="small")
    fr_col  = fr1.selectbox("In column", ["All columns"] + list(df.columns), key="fr_col")
    fr_find = fr2.text_input("Find", key="fr_find")
    fr_rep  = fr3.text_input("Replace with", key="fr_rep")
    if fr4.button("Replace", key="fr_do"):
        if fr_find:
            if fr_col == "All columns":
                st.session_state["csv_df"] = df.replace(fr_find, fr_rep, regex=False)
            else:
                df[fr_col] = df[fr_col].str.replace(fr_find, fr_rep, regex=False)
                st.session_state["csv_df"] = df
            st.success("Done.", icon="✅")
            st.rerun()
    card_close()

    # ── Export ─────────────────────────────────────────────────────────────
    card_open()
    st.markdown("**⬇️ Export**")
    ex1, ex2, ex3 = st.columns(3, gap="medium")
    base = os.path.splitext(os.path.basename(src))[0]
    with ex1:
        st.download_button("⬇️ CSV", df.to_csv(index=False).encode(),
                           file_name=f"{base}_edited.csv", mime="text/csv",
                           width="stretch")
    with ex2:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            df.to_excel(w, index=False)
        st.download_button("⬇️ Excel", buf.getvalue(),
                           file_name=f"{base}_edited.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           width="stretch")
    with ex3:
        st.download_button("⬇️ JSON", df.to_json(orient="records", indent=2).encode(),
                           file_name=f"{base}_edited.json", mime="application/json",
                           width="stretch")
    card_close()

    # ── Converter ──────────────────────────────────────────────────────────
    divider()
    card_open()
    st.markdown("**🔄 CSV ↔ JSON Converter**")
    conv_tab1, conv_tab2 = st.tabs(["CSV → batch JSON", "JSON → CSV"])
    with conv_tab1:
        st.caption("Upload a CSV and convert it to the batch JSON format the pipeline expects.")
        conv_csv = st.file_uploader("conv_csv", type=["csv", "xlsx"],
                                    label_visibility="collapsed", key="conv_csv")
        if conv_csv:
            try:
                cdf = _load_df(conv_csv)
                records = cdf.to_dict(orient="records")
                batch = []
                for row in records:
                    batch.append({
                        "L2_U1_Annotations": json.dumps({"Id": {"value": row.get("Id")}}),
                        "pdf": row.get("pdf", ""),
                        "tableData": [],
                    })
                conv_json = json.dumps(batch, indent=2, default=str)
                st.code(conv_json[:2000] + ("…" if len(conv_json) > 2000 else ""),
                        language="json")
                st.download_button("⬇️ Download batch JSON", conv_json.encode(),
                                   file_name=f"{conv_csv.name.rsplit('.',1)[0]}_batch.json",
                                   mime="application/json", width="stretch")
            except Exception as e:
                st.error(f"Conversion failed: {e}")
    with conv_tab2:
        st.caption("Upload an output JSON (or folder of JSONs) and flatten to CSV.")
        conv_json = st.file_uploader("conv_json", type=["json"],
                                    label_visibility="collapsed", key="conv_json")
        conv_multi = st.file_uploader("conv_multi", type=["json"],
                                      accept_multiple_files=True,
                                      label_visibility="collapsed", key="conv_multi")
        if conv_json or conv_multi:
            try:
                flat_rows = []
                files = []
                if conv_json:
                    files.append(conv_json)
                files.extend(conv_multi or [])
                for uf_ in files:
                    data = json.loads(uf_.read().decode("utf-8"))
                    recs = data if isinstance(data, list) else [data]
                    for rec in recs:
                        flat = dict(rec)
                        lis = flat.pop("LineItems", []) or []
                        for i, li in enumerate(lis):
                            row = dict(flat)
                            row["LineItemIndex"] = i
                            row.update({f"li_{k}": li.get(k) for k in li})
                            flat_rows.append(row)
                        if not lis:
                            flat_rows.append(dict(flat))
                out_df = pd.DataFrame(flat_rows).astype(str)
                st.dataframe(out_df.head(200), width="stretch", height=400)
                st.download_button("⬇️ Download flattened CSV",
                                   out_df.to_csv(index=False).encode(),
                                   file_name="flattened.csv", mime="text/csv",
                                   width="stretch")
            except Exception as e:
                st.error(f"Conversion failed: {e}")
    card_close()
