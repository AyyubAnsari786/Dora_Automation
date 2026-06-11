"""
Dora Automation — Enterprise Login Page
========================================
Professional login screen with session-based authentication,
multi-user structure, password visibility toggle, and brand styling.
"""
from __future__ import annotations
import streamlit as st
from datetime import datetime
import hashlib
import json


# ── User database (hardcoded for now, future: env / DB) ─────────────────────
USERS: dict[str, dict] = {
    "ayyub.ansari@indivillage.com": {
        "password": "Indi123$$",
        "name": "K Ayyub Ansari",
        "role": "Admin",
    },
}


def _verify_login(email: str, password: str) -> dict | None:
    """Return user record if credentials match, else None."""
    user = USERS.get(email.strip().lower())
    if user and user["password"] == password:
        return user
    return None


def _login_css() -> str:
    return """
    <style>
    /* ── Full viewport login background ──────────────────────────────── */
    .stApp { background: linear-gradient(135deg, #020617 0%, #0B1220 40%, #0F172A 100%) !important; }
    [data-testid="stAppViewContainer"] { background: transparent !important; }

    /* ── Kill Streamlit chrome ───────────────────────────────────────── */
    #MainMenu, footer, .stDeployButton, header, [data-testid="stToolbar"],
    [data-testid="stDecoration"], [data-testid="stStatusWidget"],
    [data-testid="stToolbarActions"], .viewerBadge_link__qRIco,
    [data-testid="stSidebar"] { display: none !important; }

    /* ── Center the main block ───────────────────────────────────────── */
    [data-testid="stMainBlockContainer"] {
        max-width: none !important; padding: 0 !important;
        background: transparent !important; min-height: 100vh;
        display: flex !important; align-items: center !important;
        justify-content: center !important;
    }
    .main .block-container {
        max-width: none !important; padding: 0 !important;
        background: transparent !important;
    }

    /* ── Login card via Streamlit column ─────────────────────────────── */
    [data-testid="column"]:has(> .login-card-root) {
        background: #FFFFFF !important;
        border-radius: 20px !important;
        padding: 0 !important;
        box-shadow: 0 2px 4px rgba(0,0,0,.02), 0 8px 24px rgba(0,0,0,.06), 0 32px 64px rgba(0,0,0,.08) !important;
        animation: login-fade-in .35s ease-out;
        overflow: hidden;
    }
    @keyframes login-fade-in {
        from { opacity: 0; transform: translateY(12px); }
        to   { opacity: 1; transform: translateY(0); }
    }
    .login-card-root { padding: 40px 36px 32px; }

    /* ── Brand ───────────────────────────────────────────────────────── */
    .login-brand {
        display: flex; align-items: center; gap: 14px; margin-bottom: 28px;
    }
    .login-brand-icon {
        width: 48px; height: 48px;
        background: linear-gradient(135deg, #0F766E 0%, #14B8A6 100%);
        border-radius: 14px; display: flex; align-items: center;
        justify-content: center; font-size: 24px;
        box-shadow: 0 4px 14px rgba(20,184,166,.35); flex-shrink: 0;
        color: #fff; /* override Streamlit default */
    }
    .login-brand-text h1 {
        font-size: 20px !important; font-weight: 800 !important;
        color: #0F172A !important; margin: 0 !important;
        letter-spacing: -0.02em !important; line-height: 1.2 !important;
    }
    .login-brand-text p {
        font-size: 12px !important; color: #64748B !important;
        margin: 3px 0 0 0 !important; font-weight: 600 !important;
        letter-spacing: .04em !important; text-transform: uppercase !important;
    }

    .login-title {
        font-size: 15px !important; font-weight: 700 !important;
        color: #0F172A !important; margin: 0 0 4px 0 !important;
    }
    .login-subtitle {
        font-size: 13px !important; color: #64748B !important;
        margin: 0 0 22px 0 !important; line-height: 1.5 !important;
    }

    /* ── Form fields ─────────────────────────────────────────────────── */
    .login-card-root [data-testid="stForm"] {
        background: transparent !important; border: none !important;
        padding: 0 !important;
    }
    .login-card-root [data-testid="stTextInput"] label p {
        font-size: 12px !important; font-weight: 700 !important;
        color: #334155 !important;
    }
    .login-card-root [data-testid="stTextInput"] input {
        padding: 11px 14px !important;
        border: 1.5px solid #E2E8F0 !important;
        border-radius: 10px !important;
        font-size: 14px !important; color: #0F172A !important;
        background: #F8FAFC !important;
        transition: border-color .2s ease, box-shadow .2s ease, background .2s ease !important;
    }
    .login-card-root [data-testid="stTextInput"] input:focus {
        border-color: #0F766E !important;
        box-shadow: 0 0 0 3px rgba(15,118,110,.12) !important;
        background: #FFFFFF !important;
    }
    .login-card-root [data-testid="stTextInput"] input::placeholder {
        color: #94A3B8 !important;
    }

    /* ── Checkbox ────────────────────────────────────────────────────── */
    .login-card-root [data-testid="stCheckbox"] label span {
        font-size: 13px !important; color: #475569 !important;
        font-weight: 500 !important;
    }
    .login-card-root [data-testid="stCheckbox"] input {
        accent-color: #0F766E !important;
    }

    /* ── Submit button ───────────────────────────────────────────────── */
    .login-card-root [data-testid="stFormSubmitButton"] button {
        width: 100% !important; padding: 12px 20px !important;
        background: linear-gradient(135deg, #0F766E 0%, #14B8A6 100%) !important;
        color: #FFFFFF !important; border: none !important;
        border-radius: 10px !important;
        font-size: 15px !important; font-weight: 700 !important;
        box-shadow: 0 4px 14px rgba(15,118,110,.3) !important;
        transition: all .2s ease !important;
        line-height: 1.4 !important;
    }
    .login-card-root [data-testid="stFormSubmitButton"] button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 20px rgba(15,118,110,.4) !important;
    }

    /* ── Error ───────────────────────────────────────────────────────── */
    .login-card-root [data-testid="stAlert"] {
        background: #FEF2F2 !important;
        border: 1px solid #FECACA !important;
        border-radius: 10px !important;
        font-size: 13px !important; font-weight: 600 !important;
        color: #991B1B !important;
        padding: 11px 14px !important; margin-bottom: 16px !important;
    }

    /* ── Footer ──────────────────────────────────────────────────────── */
    .login-footer {
        text-align: center; margin-top: 24px; padding-top: 16px;
        border-top: 1px solid #F1F5F9;
        font-size: 11px !important; color: #94A3B8 !important;
        font-weight: 500 !important; letter-spacing: .02em !important;
    }

    @media (max-width: 540px) {
        .login-card-root { padding: 28px 20px 24px; }
    }
    </style>
    """


def render_login() -> None:
    """Render the enterprise login page."""

    # ── Inject login CSS ────────────────────────────────────────────────
    st.markdown(_login_css(), unsafe_allow_html=True)

    # ── Center the login card using column layout ────────────────────────
    left, card, right = st.columns([1, 420, 1])

    with card:
        # Root wrapper that identifies this column as the login card
        st.markdown('<div class="login-card-root">', unsafe_allow_html=True)

        # Brand header
        st.markdown(
            """
            <div class="login-brand">
                <div class="login-brand-icon">🏗️</div>
                <div class="login-brand-text">
                    <h1>Dora Automation</h1>
                    <p>IndiVillage · Enterprise Platform</p>
                </div>
            </div>
            <div class="login-title">Welcome back</div>
            <div class="login-subtitle">Sign in to access your workspace</div>
            """,
            unsafe_allow_html=True,
        )

        # ── Login form ──────────────────────────────────────────────────
        with st.form(key="login_form", clear_on_submit=False):
            email = st.text_input(
                "Email address",
                placeholder="you@company.com",
                key="login_email",
            )
            password = st.text_input(
                "Password",
                type="password" if not st.session_state.get("show_pw") else "default",
                placeholder="Enter your password",
                key="login_password",
            )

            show_pw = st.checkbox(
                "Show password",
                key="login_show_pw",
            )
            if show_pw:
                st.session_state["show_pw"] = True
            else:
                st.session_state["show_pw"] = False

            remember = st.checkbox(
                "Remember me",
                key="login_remember",
            )

            submitted = st.form_submit_button("Sign in", use_container_width=True)

            if submitted:
                if not email or not password:
                    st.error("Please enter both email and password.", icon="⚠️")
                else:
                    user = _verify_login(email, password)
                    if user:
                        st.session_state["authenticated"] = True
                        st.session_state["user_email"] = email.strip().lower()
                        st.session_state["user_name"] = user["name"]
                        st.session_state["user_role"] = user["role"]
                        st.session_state["login_time"] = datetime.now().strftime(
                            "%Y-%m-%d %H:%M"
                        )
                        if "login_attempts" in st.session_state:
                            del st.session_state["login_attempts"]
                        st.rerun()
                    else:
                        attempts = st.session_state.get("login_attempts", 0) + 1
                        st.session_state["login_attempts"] = attempts
                        remaining = max(0, 5 - attempts)
                        if remaining > 0:
                            st.error(
                                f"Invalid email or password. {remaining} attempt(s) remaining.",
                                icon="🔒",
                            )
                        else:
                            st.error(
                                "Too many failed attempts. Please try again later.",
                                icon="🚫",
                            )

        # ── Footer ──────────────────────────────────────────────────────
        st.markdown(
            '<div class="login-footer">© 2026 Developed by K Ayyub Ansari</div>',
            unsafe_allow_html=True,
        )

        st.markdown("</div>", unsafe_allow_html=True)