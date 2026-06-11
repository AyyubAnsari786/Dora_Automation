"""
Dora Automation - Shared Design System  v5.0
==========================================
Centralized CSS, color tokens, typography, dark mode and reusable
component helpers.  All colors and dimensions are defined here so
that every view shares a single, polished look & feel.

v5 redesign focus:
  * Eliminate faded / low-contrast text
  * Strong, modern enterprise-dashboard aesthetic
  * Proper active-tab highlight, alert cards, tables, inputs
  * Full dark-mode support (cards, tables, alerts, code, tabs)
  * Compact validation workflow
"""
from __future__ import annotations
import streamlit as st


# ─────────────────────────────────────────────────────────────────────────────
# Color tokens  (single source of truth)
# ─────────────────────────────────────────────────────────────────────────────
TOKENS = {
    "bg":            "#F1F5F9",
    "card":          "#FFFFFF",
    "card_alt":      "#F8FAFC",
    "border":        "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text":          "#0F172A",
    "text_body":     "#1E293B",
    "muted":         "#475569",
    "subtle":        "#64748B",
    "faint":         "#94A3B8",
    "brand":         "#0F766E",
    "brand_hover":   "#0D6B64",
    "brand_soft":    "#CCFBF1",
    "brand_text":    "#115E59",
    "accent":        "#DC2626",
    "accent_hover":  "#B91C1C",
    "accent_soft":   "#FEE2E2",
    "info":          "#2563EB",
    "info_soft":     "#DBEAFE",
    "info_text":     "#1E40AF",
    "success":       "#16A34A",
    "success_soft":  "#DCFCE7",
    "success_text":  "#166534",
    "warning":       "#F59E0B",
    "warning_soft":  "#FEF3C7",
    "warning_text":  "#92400E",
    "error":         "#DC2626",
    "error_soft":    "#FEE2E2",
    "error_text":    "#991B1B",
    "sidebar_bg":    "#0B1220",
    "sidebar_fg":    "#E2E8F0",
    "sidebar_mut":   "#94A3B8",
    "sidebar_act":   "#14B8A6",
    "dark_bg":       "#020617",
    "dark_card":     "#0F172A",
    "dark_card_alt": "#111C30",
    "dark_border":   "#1E293B",
    "dark_border_2": "#334155",
    "dark_text":     "#E2E8F0",
    "dark_muted":    "#94A3B8",
    "dark_faint":    "#64748B",
}


# ─────────────────────────────────────────────────────────────────────────────
# Global stylesheet
# ─────────────────────────────────────────────────────────────────────────────
GLOBAL_CSS = r"""
<style>
/* ── Fonts ──────────────────────────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');
*,*::before,*::after{box-sizing:border-box}
html,body,[class*="css"]{
  font-family:'Inter','Segoe UI',-apple-system,BlinkMacSystemFont,sans-serif!important;
  -webkit-font-smoothing:antialiased;
}
code,pre,.stCode{
  font-family:'JetBrains Mono','Fira Code','Courier New',monospace!important;
}

/* ── Hide Streamlit chrome ──────────────────────────────────────────────── */
#MainMenu,footer,.stDeployButton,header [data-testid="stToolbar"]{display:none!important}
[data-testid="stDecoration"],[data-testid="stStatusWidget"]{display:none!important}
[data-testid="stToolbarActions"]{display:none!important}
.viewerBadge_link__qRIco{display:none!important}

/* ── App background ────────────────────────────────────────────────────── */
[data-testid="stAppViewContainer"]{background:#F1F5F9!important}
[data-testid="stMainBlockContainer"],
.main .block-container{
  background:transparent!important;
  max-width:1400px!important;
  padding-top:1.25rem!important;
  padding-bottom:3rem!important;
  padding-left:1.75rem!important;
  padding-right:1.75rem!important;
}

/* ── Typography ─────────────────────────────────────────────────────────── */
.main h1,.main h2,.main h3,.main h4,.main h5,.main h6{
  color:#0F172A!important;font-weight:800!important;letter-spacing:-0.01em;
}
.main h1{font-size:28px!important;line-height:1.2!important;margin:0 0 .35rem 0!important}
.main h2{font-size:22px!important;line-height:1.3!important;margin:0 0 .3rem 0!important}
.main h3{font-size:18px!important;line-height:1.35!important;margin:0 0 .25rem 0!important}
.main h4{font-size:16px!important;line-height:1.4!important;margin:0 0 .2rem 0!important}
.main p,.main span,.main div,.main label,.main li{
  color:#1E293B!important;font-size:14px;line-height:1.5;
}
.main strong,.main b{color:#0F172A!important}
.main small,.main .stCaption,[data-testid="stCaptionContainer"] p{
  color:#475569!important;font-size:12px!important;font-weight:500;
}
.main a{color:#0F766E!important;text-decoration:none;font-weight:600}
.main a:hover{color:#0D6B64!important;text-decoration:underline}

/* ── Sidebar (always dark) ──────────────────────────────────────────────── */
[data-testid="stSidebar"]{
  background:#0B1220!important;width:264px!important;min-width:264px!important;
  border-right:1px solid #1E293B;
}
[data-testid="stSidebar"]>div:first-child{background:#0B1220!important;padding-top:0!important}
[data-testid="stSidebarNav"]{display:none!important}
section[data-testid="stSidebar"] a{display:none!important}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label,[data-testid="stSidebar"] small,
[data-testid="stSidebar"] div{
  color:#CBD5E1!important;font-size:13px!important;font-weight:500;
}
[data-testid="stSidebar"] .stButton>button{
  background:transparent!important;color:#CBD5E1!important;
  border:1px solid transparent!important;border-radius:9px!important;
  font-size:13px!important;font-weight:500!important;
  text-align:left!important;padding:9px 14px!important;
  margin:0 12px 3px!important;width:calc(100% - 24px)!important;
  transition:all .15s ease!important;
}
[data-testid="stSidebar"] .stButton>button:hover{
  background:rgba(20,184,166,.12)!important;color:#F1F5F9!important;
  border-color:rgba(20,184,166,.3)!important;
}
[data-testid="stSidebar"] .stButton>button:focus{
  background:rgba(20,184,166,.12)!important;color:#F1F5F9!important;
  box-shadow:0 0 0 2px rgba(20,184,166,.4)!important;
}

/* ── Page header card ───────────────────────────────────────────────────── */
.gaf-page-header{
  display:flex;align-items:center;justify-content:space-between;
  padding:18px 22px;
  background:linear-gradient(135deg,#FFFFFF 0%,#F8FAFC 100%);
  border:1px solid #E2E8F0;border-radius:14px;margin-bottom:18px;
  box-shadow:0 1px 3px rgba(15,23,42,.04),0 4px 16px rgba(15,23,42,.03);
}
.gaf-page-title{font-size:22px;font-weight:800;color:#0F172A;margin:0;letter-spacing:-0.02em}
.gaf-page-subtitle{font-size:12px;color:#475569;margin-top:3px;font-weight:500}
.gaf-page-icon{
  width:46px;height:46px;
  background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%);
  color:#fff;border-radius:12px;display:inline-flex;align-items:center;
  justify-content:center;font-size:22px;margin-right:14px;
  box-shadow:0 4px 12px rgba(15,118,110,.3);
}

/* ── Card primitives ────────────────────────────────────────────────────── */
.gaf-card{
  background:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;
  padding:20px 22px;margin-bottom:14px;
  box-shadow:0 1px 2px rgba(15,23,42,.03),0 2px 8px rgba(15,23,42,.02);
  transition:box-shadow .15s ease,border-color .15s ease,transform .15s ease;
}
.gaf-card:hover{
  box-shadow:0 2px 4px rgba(15,23,42,.05),0 6px 18px rgba(15,23,42,.04);
  border-color:#CBD5E1;
}
.gaf-card-header{
  display:flex;align-items:center;justify-content:space-between;gap:10px;
  margin:0 0 12px 0;padding-bottom:12px;border-bottom:1px solid #F1F5F9;
}
.gaf-card-title{font-size:15px;font-weight:700;color:#0F172A;margin:0;letter-spacing:-0.01em}
.gaf-card-sub{font-size:12px;color:#475569;font-weight:500}
.gaf-card-success{border-color:#BBF7D0;background:linear-gradient(180deg,#FFFFFF 0%,#F0FDF4 100%)}
.gaf-card-warn{border-color:#FDE68A;background:linear-gradient(180deg,#FFFFFF 0%,#FFFBEB 100%)}
.gaf-card-error{border-color:#FECACA;background:linear-gradient(180deg,#FFFFFF 0%,#FEF2F2 100%)}
.gaf-card-info{border-color:#BFDBFE;background:linear-gradient(180deg,#FFFFFF 0%,#EFF6FF 100%)}
.gaf-card-brand{border-color:#99F6E4;background:linear-gradient(180deg,#FFFFFF 0%,#F0FDFA 100%)}

/* ── Stepper ────────────────────────────────────────────────────────────── */
.gaf-step{display:flex;align-items:center;gap:12px;margin-bottom:14px}
.gaf-step-num{
  width:32px;height:32px;
  background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%);
  color:#fff;border-radius:50%;display:inline-flex;align-items:center;
  justify-content:center;font-size:13px;font-weight:800;flex-shrink:0;
  box-shadow:0 2px 8px rgba(15,118,110,.3);
}
.gaf-step-num.done{
  background:linear-gradient(135deg,#22C55E 0%,#16A34A 100%);
  box-shadow:0 2px 8px rgba(34,197,94,.3);
}
.gaf-step-num.run{
  background:linear-gradient(135deg,#F59E0B 0%,#D97706 100%);
  box-shadow:0 2px 8px rgba(245,158,11,.3);
  animation:gaf-pulse 1.5s ease-in-out infinite;
}
.gaf-step-label{font-size:16px;font-weight:700;color:#0F172A;letter-spacing:-0.01em}
@keyframes gaf-pulse{0%,100%{transform:scale(1)}50%{transform:scale(1.08)}}

/* ── Chips / status pills ───────────────────────────────────────────────── */
.gaf-chip{
  display:inline-flex;align-items:center;gap:6px;
  padding:4px 10px;border-radius:999px;
  font-size:11px;font-weight:700;letter-spacing:.02em;
  white-space:nowrap;line-height:1.4;
}
.gaf-chip-ok{background:#DCFCE7;color:#166534;border:1px solid #BBF7D0}
.gaf-chip-warn{background:#FEF3C7;color:#92400E;border:1px solid #FDE68A}
.gaf-chip-err{background:#FEE2E2;color:#991B1B;border:1px solid #FECACA}
.gaf-chip-info{background:#DBEAFE;color:#1E40AF;border:1px solid #BFDBFE}
.gaf-chip-mute{background:#F1F5F9;color:#475569;border:1px solid #E2E8F0}
.gaf-chip-brand{background:#CCFBF1;color:#115E59;border:1px solid #99F6E4}

/* ── Status dots ────────────────────────────────────────────────────────── */
.gaf-dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex-shrink:0}
.gaf-dot-ok{background:#22C55E;box-shadow:0 0 0 3px rgba(34,197,94,.15)}
.gaf-dot-warn{background:#F59E0B;box-shadow:0 0 0 3px rgba(245,158,11,.15)}
.gaf-dot-err{background:#EF4444;box-shadow:0 0 0 3px rgba(239,68,68,.15)}
.gaf-dot-mute{background:#94A3B8;box-shadow:0 0 0 3px rgba(148,163,184,.15)}

/* ── Compact validation status card ────────────────────────────────────── */
.gaf-status-card{
  display:flex;align-items:center;gap:10px;
  background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;
  padding:10px 12px;min-height:50px;
  transition:all .15s ease;
}
.gaf-status-card:hover{
  border-color:#0F766E;transform:translateY(-1px);
  box-shadow:0 4px 12px rgba(15,23,42,.06);
}
.gaf-status-icon{font-size:16px;flex-shrink:0;width:22px;text-align:center}
.gaf-status-text{font-size:13px;font-weight:700;color:#0F172A;line-height:1.25}
.gaf-status-sub{font-size:11px;color:#475569;font-weight:500;line-height:1.3}
.gaf-status-ok{border-color:#BBF7D0;background:linear-gradient(180deg,#FFFFFF 0%,#F0FDF4 100%)}
.gaf-status-warn{border-color:#FDE68A;background:linear-gradient(180deg,#FFFFFF 0%,#FFFBEB 100%)}
.gaf-status-err{border-color:#FECACA;background:linear-gradient(180deg,#FFFFFF 0%,#FEF2F2 100%)}

/* ── Script row (with script name) ─────────────────────────────────────── */
.gaf-script-row{
  display:flex;align-items:center;gap:10px;
  background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;
  padding:10px 12px;margin-bottom:8px;
  transition:all .15s ease;min-height:58px;
}
.gaf-script-row:hover{
  border-color:#0F766E;box-shadow:0 4px 12px rgba(15,118,110,.08);
}
.gaf-script-row.disabled{background:#F8FAFC;border-color:#E2E8F0}
.gaf-script-handle{color:#94A3B8;font-size:18px;cursor:grab;user-select:none;text-align:center}
.gaf-script-icon{font-size:18px;flex-shrink:0;width:26px;text-align:center}
.gaf-script-name{font-size:14px;font-weight:700;color:#0F172A;line-height:1.2}
.gaf-script-desc{font-size:11px;color:#64748B;line-height:1.3;margin-top:1px}

/* ── File table (data grid) ─────────────────────────────────────────────── */
.gaf-filetbl{
  width:100%;border-collapse:separate;border-spacing:0;
  background:#FFFFFF;border-radius:10px;overflow:hidden;
  border:1px solid #E2E8F0;font-size:13px;
}
.gaf-filetbl thead th{
  background:#F8FAFC;color:#475569;font-weight:700;text-align:left;
  padding:10px 14px;font-size:11px;text-transform:uppercase;
  letter-spacing:.05em;border-bottom:1px solid #E2E8F0;white-space:nowrap;
}
.gaf-filetbl tbody td{
  padding:10px 14px;border-bottom:1px solid #F1F5F9;
  color:#1E293B;vertical-align:middle;font-size:13px;
}
.gaf-filetbl tbody tr:hover td{background:#F8FAFC}
.gaf-filetbl tbody tr:last-child td{border-bottom:none}
.gaf-filetbl .gaf-fname{font-family:'JetBrains Mono',monospace;font-size:12px;color:#0F172A;font-weight:600}
.gaf-filetbl .gaf-folder{color:#64748B;font-size:12px}

/* ── KPI tiles ──────────────────────────────────────────────────────────── */
.gaf-kpi{
  background:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;
  padding:14px 18px;box-shadow:0 1px 2px rgba(15,23,42,.03);
  transition:transform .15s ease,box-shadow .15s ease,border-color .15s ease;
  min-height:84px;
}
.gaf-kpi:hover{
  transform:translateY(-2px);border-color:#CBD5E1;
  box-shadow:0 6px 18px rgba(15,23,42,.06);
}
.gaf-kpi-label{
  font-size:11px;font-weight:700;color:#64748B;
  text-transform:uppercase;letter-spacing:.05em;
}
.gaf-kpi-value{
  font-size:24px;font-weight:800;color:#0F172A;
  line-height:1.2;margin-top:4px;letter-spacing:-0.02em;
}
.gaf-kpi-sub{font-size:11px;color:#64748B;margin-top:3px;font-weight:500}
.gaf-kpi-icon{font-size:18px;float:right;margin-top:-22px}

/* ── Section title with brand bar ────────────────────────────────────────── */
.gaf-section-title{
  display:flex;align-items:center;gap:10px;
  font-size:17px;font-weight:800;color:#0F172A;
  margin:18px 0 10px 0;letter-spacing:-0.01em;
}
.gaf-section-title .gaf-section-bar{
  width:4px;height:20px;
  background:linear-gradient(180deg,#0F766E 0%,#14B8A6 100%);
  border-radius:2px;
}
.gaf-divider{height:1px;background:#E2E8F0;margin:14px 0;border:0}

/* ── Buttons ─────────────────────────────────────────────────────────────── */
.main .stButton>button{
  background:#0F766E!important;color:#FFFFFF!important;
  border:none!important;border-radius:8px!important;
  font-weight:600!important;font-size:13px!important;
  padding:8px 18px!important;line-height:1.4!important;
  transition:all .15s ease!important;
  box-shadow:0 1px 2px rgba(15,118,110,.2);
}
.main .stButton>button:hover{
  background:#0D6B64!important;transform:translateY(-1px);
  box-shadow:0 4px 12px rgba(15,118,110,.3)!important;
}
.main .stButton>button:active{transform:translateY(0)}
.main .stButton>button:disabled,.main .stButton>button[disabled]{
  background:#CBD5E1!important;color:#94A3B8!important;
  cursor:not-allowed!important;transform:none!important;box-shadow:none!important;
}
.main .stButton>button[kind="primary"]{
  background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%)!important;
  box-shadow:0 4px 12px rgba(15,118,110,.3)!important;
}
.main .stButton>button[kind="primary"]:hover{
  box-shadow:0 6px 18px rgba(15,118,110,.4)!important;
}
.main .stButton>button[kind="secondary"]{
  background:#FFFFFF!important;color:#0F766E!important;
  border:1px solid #0F766E!important;box-shadow:none!important;
}
.main .stButton>button[kind="secondary"]:hover{
  background:#F0FDFA!important;color:#0D6B64!important;
}

/* ── Inputs / Selects ────────────────────────────────────────────────────── */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input{
  background:#FFFFFF!important;color:#1E293B!important;
  border:1px solid #CBD5E1!important;border-radius:8px!important;
  font-size:13px!important;padding:8px 12px!important;
  transition:border-color .15s ease,box-shadow .15s ease!important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus,
[data-testid="stNumberInput"] input:focus{
  border-color:#0F766E!important;
  box-shadow:0 0 0 3px rgba(15,118,110,.15)!important;
  outline:none!important;
}
[data-testid="stTextInput"] label,
[data-testid="stTextArea"] label,
[data-testid="stNumberInput"] label,
[data-testid="stSelectbox"] label{
  color:#475569!important;font-weight:600!important;font-size:12px!important;
  margin-bottom:4px!important;
}
[data-testid="stSelectbox"]>div>div,
[data-testid="stMultiSelect"]>div>div{
  background:#FFFFFF!important;color:#1E293B!important;
  border:1px solid #CBD5E1!important;border-radius:8px!important;
  font-size:13px!important;
}
[data-testid="stCheckbox"] span{color:#1E293B!important;font-size:13px!important;font-weight:500}
[data-testid="stRadio"] label{font-size:13px!important;color:#475569!important;font-weight:500}
[data-testid="stSlider"] [data-testid="stThumbValue"]{color:#0F766E!important;font-weight:700}

/* ── Tabs (modern enterprise) ───────────────────────────────────────────── */
.stTabs [data-testid="stMarkdownContainer"] p{font-size:13px!important}
[data-testid="stTabs"]{
  background:transparent;margin-top:6px;
}
[data-testid="stTabs"] [role="tablist"]{
  gap:4px!important;background:transparent!important;
  border-bottom:1px solid #E2E8F0!important;padding:0!important;
}
[data-testid="stTabs"] button[role="tab"]{
  color:#475569!important;font-weight:600!important;
  font-size:13px!important;padding:10px 16px!important;
  background:transparent!important;border:none!important;
  border-radius:8px 8px 0 0!important;
  transition:all .15s ease!important;margin:0!important;
}
[data-testid="stTabs"] button[role="tab"]:hover{
  color:#DC2626!important;background:rgba(220,38,38,.05)!important;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{
  color:#DC2626!important;background:#FEE2E2!important;
  font-weight:700!important;
  border-bottom:3px solid #DC2626!important;
}

/* ── Expanders ──────────────────────────────────────────────────────────── */
[data-testid="stExpander"]{
  background:#FFFFFF!important;border:1px solid #E2E8F0!important;
  border-radius:10px!important;margin-bottom:8px!important;
  box-shadow:0 1px 2px rgba(15,23,42,.03);
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary span,
[data-testid="stExpander"] summary p{
  color:#0F172A!important;font-weight:700!important;font-size:13px!important;
  padding:6px 0!important;
}
[data-testid="stExpander"] summary:hover{color:#0F766E!important}
[data-testid="stExpander"][open]{
  border-color:#CBD5E1!important;box-shadow:0 2px 6px rgba(15,23,42,.05);
}

/* ── File uploader ──────────────────────────────────────────────────────── */
[data-testid="stFileUploader"]{
  background:#FFFFFF!important;border:2px dashed #CBD5E1!important;
  border-radius:10px!important;padding:8px!important;
}
[data-testid="stFileUploader"] p,
[data-testid="stFileUploader"] span,
[data-testid="stFileUploader"] small{
  color:#475569!important;font-size:13px!important;
}
[data-testid="stFileUploader"] button{
  background:#0F766E!important;color:#FFFFFF!important;
  border:none!important;border-radius:6px!important;
}

/* ── Alerts / messages ──────────────────────────────────────────────────── */
[data-testid="stAlert"]{
  border-radius:10px!important;font-size:13px!important;font-weight:500;
  padding:12px 16px!important;
}
.stAlert[data-baseweb="notification"]{
  border-left:4px solid currentColor;
}

/* ── Download button ────────────────────────────────────────────────────── */
[data-testid="stDownloadButton"] button{
  background:linear-gradient(135deg,#1D4ED8 0%,#2563EB 100%)!important;
  color:#FFFFFF!important;border-radius:8px!important;
  font-weight:600!important;border:none!important;
  box-shadow:0 4px 12px rgba(29,78,216,.3)!important;
}
[data-testid="stDownloadButton"] button:hover{
  transform:translateY(-1px);
  box-shadow:0 6px 18px rgba(29,78,216,.4)!important;
}

/* ── Progress bar ───────────────────────────────────────────────────────── */
[data-testid="stProgressBar"]>div{
  background:#E2E8F0!important;border-radius:99px!important;height:8px!important;
}
[data-testid="stProgressBar"]>div>div{
  background:linear-gradient(90deg,#0F766E 0%,#14B8A6 100%)!important;
  border-radius:99px!important;
}

/* ── Metric cards ───────────────────────────────────────────────────────── */
[data-testid="metric-container"]{
  background:#FFFFFF!important;border:1px solid #E2E8F0!important;
  border-radius:12px!important;padding:14px 18px!important;
  box-shadow:0 1px 2px rgba(15,23,42,.03)!important;
}
[data-testid="metric-container"] [data-testid="stMetricLabel"] div,
[data-testid="metric-container"] [data-testid="stMetricValue"] div{
  color:#0F172A!important;font-weight:700!important;
}
[data-testid="metric-container"] [data-testid="stMetricDelta"] div{
  color:#64748B!important;
}

/* ── Code blocks ────────────────────────────────────────────────────────── */
[data-testid="stCode"]{border-radius:8px!important;font-size:12px!important}
[data-testid="stDataFrame"] iframe{
  border-radius:8px!important;border:1px solid #E2E8F0!important;
}

/* ── Log block (terminal) ───────────────────────────────────────────────── */
.gaf-log{
  background:#0F172A;border-radius:10px;padding:14px 16px;
  max-height:340px;overflow-y:auto;
  font-family:'JetBrains Mono','Courier New',monospace;
  font-size:12px;line-height:1.85;color:#E2E8F0;
  border:1px solid #1E293B;
}
.gaf-log-line{display:flex;gap:8px;padding:1px 0}
.gaf-log-ts{color:#64748B;flex-shrink:0;font-weight:500}
.gaf-log-ok{color:#4ADE80}
.gaf-log-err{color:#F87171}
.gaf-log-warn{color:#FCD34D}
.gaf-log-info{color:#60A5FA}

/* ── Empty state ────────────────────────────────────────────────────────── */
.gaf-empty{
  text-align:center;padding:32px 20px;
  background:#F8FAFC;border:1px dashed #CBD5E1;border-radius:12px;
  color:#475569;font-size:13px;font-weight:500;
}
.gaf-empty-icon{font-size:32px;margin-bottom:8px;opacity:.7}
.gaf-empty-title{font-size:14px;font-weight:700;color:#0F172A;margin-bottom:4px}

/* ── Misc helpers ───────────────────────────────────────────────────────── */
.gaf-help{font-size:12px;color:#475569;line-height:1.55;font-weight:500}
.gaf-bullet{
  padding-left:18px;position:relative;font-size:13px;
  color:#1E293B;margin-bottom:5px;line-height:1.5;
}
.gaf-bullet::before{
  content:"";position:absolute;left:0;top:9px;
  width:6px;height:6px;background:#0F766E;border-radius:50%;
}
.gaf-link{
  color:#0F766E!important;font-weight:600;cursor:pointer;
  text-decoration:none;
}
.gaf-link:hover{color:#0D6B64!important;text-decoration:underline}
.gaf-sticky{position:sticky;top:0;z-index:10;background:#F1F5F9;padding-top:.5rem}

/* ── Form labels ────────────────────────────────────────────────────────── */
[data-testid="stForm"]{
  background:transparent!important;border:none!important;padding:0!important;
}
[data-testid="stFormSubmitButton"] button{
  background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%)!important;
  color:#FFFFFF!important;border:none!important;border-radius:8px!important;
  font-weight:600!important;
}

/* ── Tooltip / popover ──────────────────────────────────────────────────── */
[data-testid="stTooltipIcon"]{color:#64748B!important}
</style>
"""


# ─────────────────────────────────────────────────────────────────────────────
# Dark mode override
# ─────────────────────────────────────────────────────────────────────────────
DARK_CSS = r"""
<style>
[data-testid="stAppViewContainer"]{background:#020617!important}
[data-testid="stMainBlockContainer"],.main .block-container{background:transparent!important}

.main p,.main span,.main div,.main label,.main h1,.main h2,
.main h3,.main h4,.main h5,.main li{
  color:#E2E8F0!important;
}
.main h1,.main h2,.main h3,.main h4{color:#F1F5F9!important}
.main small,.main .stCaption,[data-testid="stCaptionContainer"] p{color:#94A3B8!important}
.main a{color:#5EEAD4!important}
.main a:hover{color:#99F6E4!important}

.gaf-card{background:#0F172A!important;border:1px solid #1E293B!important}
.gaf-card:hover{border-color:#334155!important}
.gaf-card-header{border-bottom-color:#1E293B!important}
.gaf-card-title{color:#F1F5F9!important}
.gaf-card-sub{color:#94A3B8!important}
.gaf-card-success{border-color:#14532D!important;background:linear-gradient(180deg,#0F172A 0%,#052E16 100%)!important}
.gaf-card-warn{border-color:#78350F!important;background:linear-gradient(180deg,#0F172A 0%,#451A03 100%)!important}
.gaf-card-error{border-color:#7F1D1D!important;background:linear-gradient(180deg,#0F172A 0%,#450A0A 100%)!important}
.gaf-card-info{border-color:#1E3A8A!important;background:linear-gradient(180deg,#0F172A 0%,#172554 100%)!important}
.gaf-card-brand{border-color:#134E4A!important;background:linear-gradient(180deg,#0F172A 0%,#042F2E 100%)!important}

.gaf-page-header{background:linear-gradient(135deg,#0F172A 0%,#020617 100%)!important;border-color:#1E293B!important}
.gaf-page-title{color:#F1F5F9!important}
.gaf-page-subtitle{color:#94A3B8!important}

.gaf-status-card{background:#0F172A!important;border-color:#1E293B!important}
.gaf-status-card:hover{border-color:#0F766E!important}
.gaf-status-text{color:#F1F5F9!important}
.gaf-status-sub{color:#94A3B8!important}
.gaf-status-ok{border-color:#14532D!important;background:linear-gradient(180deg,#0F172A 0%,#052E16 100%)!important}
.gaf-status-warn{border-color:#78350F!important;background:linear-gradient(180deg,#0F172A 0%,#451A03 100%)!important}
.gaf-status-err{border-color:#7F1D1D!important;background:linear-gradient(180deg,#0F172A 0%,#450A0A 100%)!important}

.gaf-script-row{background:#0F172A!important;border-color:#1E293B!important}
.gaf-script-row:hover{border-color:#0F766E!important}
.gaf-script-row.disabled{background:#020617!important;border-color:#1E293B!important;opacity:.7}
.gaf-script-name{color:#F1F5F9!important}
.gaf-script-desc{color:#94A3B8!important}
.gaf-script-handle{color:#475569!important}

.gaf-filetbl{background:#0F172A!important;border-color:#1E293B!important}
.gaf-filetbl thead th{background:#020617!important;color:#94A3B8!important;border-bottom-color:#1E293B!important}
.gaf-filetbl tbody td{color:#E2E8F0!important;border-bottom-color:#1E293B!important}
.gaf-filetbl tbody tr:hover td{background:#020617!important}
.gaf-filetbl .gaf-fname{color:#F1F5F9!important}
.gaf-filetbl .gaf-folder{color:#94A3B8!important}

.gaf-kpi{background:#0F172A!important;border-color:#1E293B!important}
.gaf-kpi:hover{border-color:#334155!important}
.gaf-kpi-label{color:#94A3B8!important}
.gaf-kpi-value{color:#F1F5F9!important}
.gaf-kpi-sub{color:#94A3B8!important}

.gaf-section-title{color:#F1F5F9!important}
.gaf-divider{background:#1E293B!important}
.gaf-section-bar{filter:brightness(1.15)}

.main .stButton>button{background:#0D9488!important;color:#FFFFFF!important;box-shadow:0 1px 2px rgba(0,0,0,.3)!important}
.main .stButton>button:hover{background:#0F766E!important;box-shadow:0 4px 12px rgba(15,118,110,.3)!important}
.main .stButton>button[kind="primary"]{background:linear-gradient(135deg,#0F766E 0%,#14B8A6 100%)!important}
.main .stButton>button[kind="secondary"]{background:#0F172A!important;color:#5EEAD4!important;border:1px solid #14B8A6!important}
.main .stButton>button[kind="secondary"]:hover{background:#0D2A2A!important;color:#99F6E4!important}

[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input{
  background:#0F172A!important;color:#E2E8F0!important;
  border:1px solid #334155!important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus,
[data-testid="stNumberInput"] input:focus{
  border-color:#14B8A6!important;
  box-shadow:0 0 0 3px rgba(20,184,166,.2)!important;
}
[data-testid="stTextInput"] label,
[data-testid="stTextArea"] label,
[data-testid="stNumberInput"] label,
[data-testid="stSelectbox"] label{color:#94A3B8!important}
[data-testid="stSelectbox"]>div>div,
[data-testid="stMultiSelect"]>div>div{
  background:#0F172A!important;color:#E2E8F0!important;
  border:1px solid #334155!important;
}
[data-testid="stCheckbox"] span{color:#E2E8F0!important}
[data-testid="stRadio"] label{color:#94A3B8!important}

[data-testid="stTabs"] [role="tablist"]{border-bottom-color:#1E293B!important}
[data-testid="stTabs"] button[role="tab"]{color:#94A3B8!important}
[data-testid="stTabs"] button[role="tab"]:hover{color:#FCA5A5!important;background:rgba(220,38,38,.1)!important}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{
  color:#FCA5A5!important;background:rgba(220,38,38,.15)!important;
  border-bottom-color:#DC2626!important;
}

[data-testid="stExpander"]{background:#0F172A!important;border-color:#1E293B!important}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary span,
[data-testid="stExpander"] summary p{color:#F1F5F9!important}
[data-testid="stExpander"] summary:hover{color:#5EEAD4!important}
[data-testid="stExpander"][open]{border-color:#334155!important}

[data-testid="stFileUploader"]{background:#0F172A!important;border-color:#334155!important}
[data-testid="stFileUploader"] p,
[data-testid="stFileUploader"] span,
[data-testid="stFileUploader"] small{color:#94A3B8!important}
[data-testid="stFileUploader"] button{background:#0D9488!important}

[data-testid="stAlert"]{background:#0F172A!important;color:#E2E8F0!important;border-color:#1E293B!important}

[data-testid="stCode"]{background:#020617!important;border:1px solid #1E293B!important}
[data-testid="stDataFrame"] iframe{border-color:#1E293B!important}

[data-testid="metric-container"]{background:#0F172A!important;border-color:#1E293B!important}
[data-testid="metric-container"] [data-testid="stMetricLabel"] div,
[data-testid="metric-container"] [data-testid="stMetricValue"] div{color:#F1F5F9!important}
[data-testid="metric-container"] [data-testid="stMetricDelta"] div{color:#94A3B8!important}

.gaf-log{background:#020617!important;border-color:#1E293B!important}
.gaf-log-ts{color:#475569!important}
.gaf-log-msg{color:#E2E8F0!important}

.gaf-empty{background:#0F172A!important;border-color:#334155!important;color:#94A3B8!important}
.gaf-empty-title{color:#F1F5F9!important}

.gaf-help{color:#94A3B8!important}
.gaf-bullet{color:#CBD5E1!important}
.gaf-link{color:#5EEAD4!important}
.gaf-link:hover{color:#99F6E4!important}
.gaf-footer-container{padding:16px 0 24px;margin-top:18px;text-align:center;color:#94A3B8;font-size:12px;line-height:1.55;letter-spacing:0.01em;}
.gaf-footer-container{padding:16px 0 24px;margin-top:18px;text-align:center;color:#64748B;font-size:12px;line-height:1.55;letter-spacing:0.01em;}
</style>
"""


# ─────────────────────────────────────────────────────────────────────────────
# Reusable component helpers
# ─────────────────────────────────────────────────────────────────────────────
def apply_theme() -> None:
    """Inject the global stylesheet. Call once at the top of app.py."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)
    if st.session_state.get("dark_mode"):
        st.markdown(DARK_CSS, unsafe_allow_html=True)


def page_header(icon: str, title: str, subtitle: str = "", right: str = "") -> None:
    """Render the standard page header card."""
    right_html = (f'<div style="flex-shrink:0;margin-left:12px">{right}</div>') if right else ""
    st.markdown(
        f"""
        <div class="gaf-page-header">
            <div style="display:flex;align-items:center;flex:1;min-width:0">
                <div class="gaf-page-icon">{icon}</div>
                <div style="min-width:0">
                    <div class="gaf-page-title">{title}</div>
                    <div class="gaf-page-subtitle">{subtitle}</div>
                </div>
            </div>
            {right_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_title(title: str) -> None:
    """Render a section heading with a brand-colored vertical bar."""
    st.markdown(
        f'<div class="gaf-section-title"><div class="gaf-section-bar"></div>{title}</div>',
        unsafe_allow_html=True,
    )


def kpi(label: str, value: str, sub: str = "", icon: str = "") -> str:
    """Return HTML for a KPI tile."""
    ico = f'<div class="gaf-kpi-icon">{icon}</div>' if icon else ""
    sub_html = f'<div class="gaf-kpi-sub">{sub}</div>' if sub else ""
    return (
        f'<div class="gaf-kpi">'
        f'{ico}'
        f'<div class="gaf-kpi-label">{label}</div>'
        f'<div class="gaf-kpi-value">{value}</div>'
        f'{sub_html}'
        f'</div>'
    )


def kpi_row(items: list, cols: int = None) -> None:
    """Render a row of KPIs across the given number of columns (auto if None)."""
    n = cols or len(items)
    cs = st.columns(n, gap="small")
    for c, itm in zip(cs, items):
        c.markdown(
            kpi(itm["label"], itm["value"], itm.get("sub", ""), itm.get("icon", "")),
            unsafe_allow_html=True,
        )


def chip(label: str, kind: str = "mute") -> str:
    """Return HTML for a pill-shaped status chip."""
    return f'<span class="gaf-chip gaf-chip-{kind}">{label}</span>'


def status_dot(kind: str = "mute") -> str:
    return f'<span class="gaf-dot gaf-dot-{kind}"></span>'


def divider() -> None:
    st.markdown('<hr class="gaf-divider"/>', unsafe_allow_html=True)


def empty_state(icon: str, msg: str, title: str = "") -> None:
    title_html = f'<div class="gaf-empty-title">{title}</div>' if title else ""
    st.markdown(
        f'<div class="gaf-empty"><div class="gaf-empty-icon">{icon}</div>'
        f'{title_html}<div>{msg}</div></div>',
        unsafe_allow_html=True,
    )


def card_open(variant: str = "") -> None:
    """Render a reusable Page-level card wrapper.
    Parameters
    ----------
    variant: "brand" | "success"  | "error"
            | "warn"   | "info"
            | any CSS class suffix for ``.gaf-card``.
    """
    cls = "gaf-card"
    if variant:
        cls += f" gaf-card-{variant}"
    st.markdown(f'<div class="{cls}">', unsafe_allow_html=True)


def card_header(title: str, sub: str = "") -> str:
    """Return HTML for a card header block (title + optional subtitle).

    Wrap the result in a ``<div>`` so it can be used standalone, e.g.::

        st.markdown(card_header("Vendor Insights", '12 segments'))
    """
    sub_html = f'<span class="gaf-card-sub">{sub}</span>' if sub else ""
    return f'<div class="gaf-card-header"><h3 class="gaf-card-title">{title}</h3>{sub_html}</div>'


def card_close() -> None:
    """Close a card opened with :func:`card_open`."""
    st.markdown("</div>", unsafe_allow_html=True)


def app_footer() -> None:
    """Render the site-wide bottom footer branding."""
    st.markdown(
        '<div class="gaf-footer-container">© 2026 Developed by K Ayyub Ansari</div>',
        unsafe_allow_html=True,
    )


def script_card(icon: str, name: str, desc: str, status: str = "ok") -> str:
    """Return HTML for a compact script card (used in pipeline config and result views)."""
    cls = "gaf-status-card"
    if status == "warn":
        cls += " gaf-status-warn"
    elif status == "err":
        cls += " gaf-status-err"
    elif status == "ok":
        cls += " gaf-status-ok"
    return (
        f'<div class="{cls}">'
        f'<div class="gaf-status-icon">{icon}</div>'
        f'<div style="flex:1;min-width:0">'
        f'<div class="gaf-status-text">{name}</div>'
        f'<div class="gaf-status-sub">{desc}</div>'
        f'</div></div>'
    )


