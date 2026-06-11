"""views/logs.py  v4.0 — terminal-style log viewer

Major UI upgrades:
  - KPI strip with level counts
  - Terminal-style log block
  - Filter by level + search
  - Export to CSV
"""
import io
from collections import Counter
from datetime import datetime
import streamlit as st
import pandas as pd

from views.theme import (
    page_header, section_title, kpi_row, chip, divider,
    empty_state, card_open, card_close,
)
from core.engine import clear_log


def render():
    page_header("📋", "Activity Log",
                "Full pipeline and script execution history")

    hist_tab, log_tab = st.tabs(["📊 Run History", "📜 Terminal Log"])

    # ── Run History ────────────────────────────────────────────────────────
    with hist_tab:
        history = st.session_state.get("run_history", [])
        if not history:
            empty_state("📊", "No run history yet. Execute scripts to see timing and stats.")
        else:
            kpi_row([
                {"label": "Total Runs",       "value": str(len(history))},
                {"label": "Avg Duration",     "value": f"{sum(h['duration_sec'] for h in history)/len(history):.1f}s"},
                {"label": "Files Processed",  "value": f"{sum(h['files_processed'] for h in history):,}"},
            ])

            card_open()
            df = pd.DataFrame(history).astype(str)
            st.dataframe(df, width="stretch", height=400, hide_index=True)

            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as w:
                pd.DataFrame(history).to_excel(w, index=False)
            st.download_button("⬇️ Export run history (.xlsx)", buf.getvalue(),
                               file_name="run_history.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               width="stretch")
            card_close()

    # ── Terminal Log ───────────────────────────────────────────────────────
    with log_tab:
        logs = st.session_state.get("pipeline_log", [])

        fc1, fc2, fc3 = st.columns([3, 3, 1], gap="small")
        levels = fc1.multiselect("Filter level",
                                 ["ok", "err", "warn", "info"],
                                 default=["ok", "err", "warn", "info"],
                                 key="log_levels")
        search = fc2.text_input("🔍 Search", placeholder="keyword…", key="log_search")
        if fc3.button("🗑️ Clear", key="log_clear"):
            clear_log()
            st.rerun()

        if not logs:
            empty_state("📋", "No log entries yet. Run the pipeline to generate logs.")
            return

        filtered = [e for e in logs if e["level"] in levels]
        if search:
            filtered = [e for e in filtered if search.lower() in e["msg"].lower()]

        c = Counter(e["level"] for e in logs)
        kpi_row([
            {"label": "Total",    "value": str(len(logs))},
            {"label": "✅ OK",     "value": str(c.get("ok", 0))},
            {"label": "❌ Errors", "value": str(c.get("err", 0))},
            {"label": "⚠️ Warn",   "value": str(c.get("warn", 0))},
            {"label": "ℹ️ Info",   "value": str(c.get("info", 0))},
        ])

        # Terminal-style viewer (latest at top)
        card_open()
        html = ['<div class="gaf-log">']
        for e in reversed(filtered[-200:]):
            cls = f"gaf-log-{e.get('level', 'info')}"
            icon = {"ok": "✅", "err": "❌", "warn": "⚠️", "info": "ℹ️"}.get(e.get("level"), "•")
            html.append(
                f'<div class="gaf-log-line">'
                f'<span class="gaf-log-ts">{e.get("ts", "")}</span>'
                f'<span class="{cls}">{icon} {e.get("msg", "")}</span>'
                f'</div>'
            )
        html.append('</div>')
        st.markdown("\n".join(html), unsafe_allow_html=True)
        card_close()

        if filtered:
            divider()
            df = pd.DataFrame(filtered)[["ts", "level", "msg"]].rename(
                columns={"ts": "Time", "level": "Level", "msg": "Message"})
            st.download_button(
                "⬇️ Export log CSV",
                data=df.to_csv(index=False).encode(),
                file_name=f"gaf_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
            )
