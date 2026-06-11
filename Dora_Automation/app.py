"""
Dora Workflow Automation Dashboard  v5.0
========================================
Run:  streamlit run app.py

Major v5 UI upgrades:
  - Centralized design system (Inter font, 28/20/14-16 type scale)
  - Modern dark sidebar with active-state glow
  - Responsive max-width 1400px container
  - Soft rounded cards with shadow + hover lift
  - Compact chips/dots, gradient brand buttons
  - Optional dark mode
"""
import os
import json
import streamlit as st

from views.theme import apply_theme, app_footer


st.set_page_config(
    page_title="Dora Automation",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Apply the global design system (CSS + dark-mode override)
apply_theme()


# ── Session-state defaults ────────────────────────────────────────────────────
DEFAULTS = {
    "authenticated":      False,
    "user_email":         None,
    "user_name":          None,
    "user_role":          None,
    "login_time":         None,
    "login_remember":     False,
    "workspace_dir":      None,
    "source_json_path":   None,
    "source_csv_path":    None,
    "output_dir":         None,
    "filtered_dir":       None,
    "combined_json_path": None,
    "pipeline_log":       [],
    "script_results":     {},
    "checklist_results":  None,
    "checklist_42_results": None,
    "checklist_keywords": [],
    "custom_scripts":     {},
    "pipeline_done":      False,
    "current_page":       "pipeline",
    "script_order":       ["new_gaf", "spaces", "dates", "prev", "lineitem", "vendor", "combine"],
    "dark_mode":          False,
    "run_history":        [],
    "snapshots":          [],
    "duplicate_results":  None,
    "report_bytes":       None,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ── Session persistence (lightweight JSON sidecar) ───────────────────────────
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "dora_session.json")


def load_session() -> None:
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k in [
                "workspace_dir", "output_dir", "filtered_dir", "combined_json_path",
                "checklist_keywords", "custom_scripts", "script_order", "dark_mode",
            ]:
                if k in data and data[k] is not None:
                    st.session_state.setdefault(k, data[k])
        except Exception:
            pass


def save_session() -> None:
    try:
        data = {
            k: st.session_state.get(k)
            for k in [
                "workspace_dir", "output_dir", "filtered_dir", "combined_json_path",
                "checklist_keywords", "custom_scripts", "script_order", "dark_mode",
            ]
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, indent=2, default=str, f=f)
    except Exception:
        pass


load_session()


# ── Authentication gate ───────────────────────────────────────────────────────
if not st.session_state.get("authenticated"):
    from views.login import render_login
    render_login()
    st.stop()


# ── Sidebar navigation (only shown when authenticated) ────────────────────────
NAV = [
    ("🚀", "Pipeline",        "pipeline"),
    ("📁", "File Manager",    "files"),
    ("✏️",  "JSON Editor",     "json_editor"),
    ("📊", "CSV Editor",      "csv_editor"),
    ("✅", "Checklist",       "checklist"),
    ("📈", "Analytics",       "analytics"),
    ("⚙️",  "Script Manager",  "scripts"),
    ("📋", "Logs",            "logs"),
]

with st.sidebar:
    # Brand block
    st.markdown(
        """
        <div style="padding:18px 18px 12px;display:flex;align-items:center;gap:12px">
            <div style="width:40px;height:40px;background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%);
                        border-radius:10px;display:flex;align-items:center;justify-content:center;
                        font-size:20px;box-shadow:0 4px 14px rgba(20,184,166,.35);flex-shrink:0">🏗️</div>
            <div style="min-width:0">
                <div style="font-size:15px;font-weight:800;color:#F1F5F9;letter-spacing:-0.01em;line-height:1.2">Dora Automation</div>
                <div style="font-size:10px;color:#64748B;margin-top:3px;letter-spacing:.06em;text-transform:uppercase;font-weight:600">IndiVillage · v5.0</div>
            </div>
        </div>
        <div style="height:1px;background:linear-gradient(90deg,transparent,#1E293B 20%,#1E293B 80%,transparent);margin:6px 18px 12px"></div>
        """,
        unsafe_allow_html=True,
    )

    # ── Logged-in user card ─────────────────────────────────────────────────
    user_role = st.session_state.get("user_role", "User")
    role_badge_color = {
        "Admin": "#0F766E",
        "L1": "#2563EB",
        "L2": "#F59E0B",
    }.get(user_role, "#64748B")
    role_badge_bg = {
        "Admin": "#CCFBF1",
        "L1": "#DBEAFE",
        "L2": "#FEF3C7",
    }.get(user_role, "#F1F5F9")
    st.markdown(
        f"""
        <div style="padding:10px 18px 14px;">
            <div style="display:flex;align-items:center;gap:12px;background:#0F172A;border:1px solid #1E293B;
                        border-radius:10px;padding:12px 14px;">
                <div style="width:36px;height:36px;border-radius:50%;
                            background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%);
                            display:flex;align-items:center;justify-content:center;
                            font-size:16px;font-weight:800;color:#fff;flex-shrink:0;">
                    {st.session_state.get('user_name', 'U')[0].upper()}
                </div>
                <div style="flex:1;min-width:0;">
                    <div style="font-size:13px;font-weight:700;color:#F1F5F9;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                        {st.session_state.get('user_name', 'User')}
                    </div>
                    <div style="font-size:11px;color:#94A3B8;margin-top:2px;">
                        {st.session_state.get('user_email', '')}
                    </div>
                    <div style="margin-top:5px;">
                        <span style="display:inline-block;padding:2px 8px;border-radius:999px;
                                    font-size:10px;font-weight:700;color:{role_badge_color};
                                    background:{role_badge_bg};border:1px solid {role_badge_color}40;">
                            {user_role}
                        </span>
                        <span style="font-size:10px;color:#64748B;margin-left:6px;">
                            {st.session_state.get('login_time', '')}
                        </span>
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Section label
    st.markdown(
        '<div style="padding:6px 18px 4px;font-size:10px;font-weight:700;color:#64748B;'
        'letter-spacing:.08em;text-transform:uppercase">Workspace</div>',
        unsafe_allow_html=True,
    )

    cur = st.session_state.current_page
    for icon, label, key in NAV:
        is_active = cur == key
        if is_active:
            st.markdown(
                f'<div style="background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%);'
                f'border-radius:9px;padding:9px 14px;margin:0 12px 3px;'
                f'font-size:13px;font-weight:700;color:#fff;'
                f'box-shadow:0 0 0 1px rgba(20,184,166,.4),0 4px 14px rgba(15,118,110,.35);'
                f'display:flex;align-items:center;gap:10px;letter-spacing:-0.005em">'
                f'<span style="font-size:15px">{icon}</span><span>{label}</span></div>',
                unsafe_allow_html=True,
            )
        else:
            if st.button(f"{icon}  {label}", key=f"nav_{key}", use_container_width=False):
                st.session_state.current_page = key
                st.rerun()

    # Footer block
    st.markdown(
        '<div style="height:1px;background:linear-gradient(90deg,transparent,#1E293B 20%,#1E293B 80%,transparent);'
        'margin:14px 18px 10px"></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="padding:4px 18px 4px;font-size:10px;font-weight:700;color:#64748B;'
        'letter-spacing:.08em;text-transform:uppercase">Preferences</div>',
        unsafe_allow_html=True,
    )

    dm_label = "☀️  Light Mode" if st.session_state.get("dark_mode") else "🌙  Dark Mode"
    if st.button(dm_label, key="dm_toggle"):
        st.session_state["dark_mode"] = not st.session_state["dark_mode"]
        save_session()
        st.rerun()

    if st.button("🔄  Reload Session", key="reload_session"):
        load_session()
        st.success("Session reloaded!", icon="✅")
        st.rerun()

    # Logout button
    st.markdown(
        '<div style="height:1px;background:linear-gradient(90deg,transparent,#1E293B 20%,#1E293B 80%,transparent);'
        'margin:14px 18px 10px"></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="padding:4px 18px 4px;font-size:10px;font-weight:700;color:#64748B;'
        'letter-spacing:.08em;text-transform:uppercase">Session</div>',
        unsafe_allow_html=True,
    )

    if st.button("🚪  Logout", key="logout_btn"):
        # Clear authentication state
        for k in ["authenticated", "user_email", "user_name", "user_role", "login_time", "login_remember"]:
            if k in st.session_state:
                del st.session_state[k]
        st.rerun()

    # Footer credit
    st.markdown(
        '<div style="position:relative;padding:12px 18px 6px;margin-top:8px;'
        'font-size:10px;color:#475569;line-height:1.55">'
        '<div style="font-weight:700;color:#94A3B8;margin-bottom:2px;letter-spacing:.04em;text-transform:uppercase">Dora v5.0</div>'
        'Modern invoice automation<br>for IndiVillage'
        '<span style="display:block;margin-top:6px;font-size:11px;color:#CBD5E1;letter-spacing:.03em">© 2026 Developed by K Ayyub Ansari</span>'
        '</div>',
        unsafe_allow_html=True,
    )


# ── Router ────────────────────────────────────────────────────────────────────
pg = st.session_state.current_page
if   pg == "pipeline":    from views.pipeline       import render
elif pg == "files":       from views.file_manager   import render
elif pg == "json_editor": from views.json_editor    import render
elif pg == "csv_editor":  from views.csv_editor     import render
elif pg == "checklist":   from views.checklist      import render
elif pg == "analytics":   from views.analytics      import render
elif pg == "scripts":     from views.script_manager import render
elif pg == "logs":        from views.logs           import render
else:                     from views.pipeline       import render

render()
app_footer()
