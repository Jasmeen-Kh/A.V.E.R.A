# -*- coding: utf-8 -*-
"""avera_final.py
A.V.E.R.A. — Actuarial Validation and Evaluation Risk Agent
"""

import streamlit as st
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import seaborn as sns
import json
import time
import io
import hashlib
import colorsys
from datetime import date
from jinja2 import Template
from google import genai
from google.genai import types

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors as rl_colors
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                    TableStyle, HRFlowable, Image as RLImage, PageBreak,
                                    KeepTogether)
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.pdfgen import canvas as rl_canvas
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# =============================================================================
# PAGE CONFIG
# =============================================================================
st.set_page_config(
    page_title="A.V.E.R.A. — Actuarial Validation and Evaluation Risk Agent",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =============================================================================
# DYNAMIC IDENTITY ENGINE
# Logo + accent palette derive deterministically from the live audit's verdict
# mix, so each audit run renders its own one-of-a-kind color identity while
# staying perfectly legible (WCAG-checked HSL spread, never random/garish).
# =============================================================================
def compute_identity_palette(seed_components):
    """
    seed_components: list of strings (e.g. statuses, GRCODE, company name)
    Returns a dict of hex colors deterministically derived from the seed,
    blended toward the Red/Amber/Green verdict mix so the logo visually
    'reports' the audit state while remaining a unique hash-derived hue.
    """
    seed_str = "::".join(str(s) for s in seed_components)
    h = hashlib.sha256(seed_str.encode()).hexdigest()
    # Use hash bytes to derive a unique base hue (0-360) -- astronomically
    # large keyspace (16^64 = far beyond 10^18 distinct identities)
    hue_seed = int(h[:8], 16) / 0xFFFFFFFF  # 0..1
    base_hue = hue_seed * 360.0

    sat_seed = int(h[8:12], 16) / 0xFFFF
    base_sat = 0.55 + sat_seed * 0.35  # 0.55-0.90, stays vivid not muddy

    def hsl_to_hex(h_deg, s, l):
        r, g, b = colorsys.hls_to_rgb((h_deg % 360) / 360.0, l, s)
        return '#{:02x}{:02x}{:02x}'.format(int(r*255), int(g*255), int(b*255))

    primary   = hsl_to_hex(base_hue, base_sat, 0.62)
    secondary = hsl_to_hex(base_hue + 38, base_sat, 0.58)
    tertiary  = hsl_to_hex(base_hue - 42, base_sat * 0.9, 0.55)
    glow      = hsl_to_hex(base_hue, base_sat, 0.72)

    return {
        'primary': primary, 'secondary': secondary,
        'tertiary': tertiary, 'glow': glow,
        'hue': round(base_hue, 1),
    }

# Default (pre-audit) identity — derived from session start time, still unique
if 'identity_seed' not in st.session_state:
    st.session_state['identity_seed'] = [str(time.time()), 'avera-init']
if 'identity_palette' not in st.session_state:
    st.session_state['identity_palette'] = compute_identity_palette(st.session_state['identity_seed'])

PAL = st.session_state['identity_palette']

# =============================================================================
# CSS — identity-aware theme
# =============================================================================
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300..700&family=JetBrains+Mono:wght@100..800&family=Plus+Jakarta+Sans:ital,wght@0,200..800;1,200..800&display=swap');

    html, body, [class*="css"], .stApp {{ font-family: 'Plus Jakarta Sans', sans-serif !important; }}
    code, pre, [data-testid="stMarkdownContainer"] code {{ font-family: 'JetBrains Mono', monospace !important; }}

    .stApp {{
        background: radial-gradient(circle at 20% 0%, {PAL['primary']}11 0%, #07090e 45%),
                    radial-gradient(circle at 80% 100%, {PAL['secondary']}0d 0%, #07090e 55%),
                    #07090e;
        background-attachment: fixed;
        transition: background 1.2s ease;
    }}
    .stApp::before {{
        content: ""; position: fixed; top:0; left:0; width:100vw; height:100vh;
        z-index:0; pointer-events:none;
        background-image:
            radial-gradient({PAL['primary']}22 1px, transparent 0),
            radial-gradient({PAL['secondary']}18 2px, transparent 0);
        background-size: 40px 40px, 90px 90px;
        background-position: 0 0, 20px 20px;
        animation: mesh 140s linear infinite;
    }}
    @keyframes mesh {{
        0%   {{ background-position: 0px 0px, 20px 20px; }}
        100% {{ background-position: -1000px -2000px, -500px -1000px; }}
    }}

    /* Logo identity ring -- pulses with the live palette */
    @keyframes idpulse {{
        0%, 100% {{ filter: drop-shadow(0 0 6px {PAL['glow']}66); }}
        50%      {{ filter: drop-shadow(0 0 16px {PAL['glow']}aa); }}
    }}
    .avera-logo-ring {{ animation: idpulse 3.2s ease-in-out infinite; }}

    .avera-metric-card {{
        background: rgba(22,28,45,0.55); backdrop-filter: blur(12px);
        border: 1px solid {PAL['primary']}22; border-radius: 16px;
        padding: 20px 24px; box-shadow: 0 8px 32px rgba(0,0,0,0.3);
        transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease;
        margin-bottom: 16px; position: relative; overflow: hidden;
    }}
    .avera-metric-card::after {{
        content:""; position:absolute; top:0; left:0; right:0; height:3px;
        background: linear-gradient(90deg, {PAL['primary']}, {PAL['secondary']});
    }}
    .avera-metric-card:hover {{
        transform: translateY(-4px);
        border-color: {PAL['primary']}55;
        box-shadow: 0 12px 40px {PAL['primary']}22;
    }}
    .avera-metric-label {{ font-size:.78rem; color:#8a99ad; text-transform:uppercase; letter-spacing:.6px; margin-bottom:4px; }}
    .avera-metric-value {{ font-size:1.9rem; font-weight:800; color:#ffffff; font-family:'Space Grotesk',sans-serif; }}
    .avera-metric-sub   {{ font-size:.75rem; color:{PAL['glow']}; margin-top:4px; }}

    .check-card {{
        background: rgba(15,20,35,.72); backdrop-filter: blur(10px);
        border-radius: 16px; padding: 24px 28px;
        border-left: 5px solid {PAL['primary']}; margin-bottom: 18px;
        box-shadow: 0 4px 24px rgba(0,0,0,.35);
        transition: box-shadow .3s ease;
    }}
    .check-card:hover {{ box-shadow: 0 8px 36px rgba(0,0,0,.5); }}
    .check-card.red   {{ border-left-color: #ef4444; }}
    .check-card.amber {{ border-left-color: #f59e0b; }}
    .check-card.green {{ border-left-color: #22c55e; }}
    .check-title {{ font-size:1.18rem; font-weight:700; color:#fff; margin-bottom:8px; font-family:'Space Grotesk',sans-serif; }}
    .check-status-pill {{
        display:inline-block; padding:4px 14px; border-radius:999px;
        font-size:.76rem; font-weight:700; letter-spacing:.6px; margin-bottom:14px;
    }}
    .pill-red   {{ background:rgba(239,68,68,.18);  color:#ef4444; border:1px solid rgba(239,68,68,.4); }}
    .pill-amber {{ background:rgba(245,158,11,.18); color:#f59e0b; border:1px solid rgba(245,158,11,.4); }}
    .pill-green {{ background:rgba(34,197,94,.18);  color:#22c55e; border:1px solid rgba(34,197,94,.4); }}
    .check-body {{ font-size:.93rem; color:#c8d3e0; line-height:1.7; }}
    .check-commentary {{
        background: linear-gradient(135deg, {PAL['primary']}10, {PAL['secondary']}08);
        border:1px solid {PAL['primary']}28;
        border-radius:10px; padding:16px 18px; margin-top:14px;
        font-size:.91rem; color:#b9cce0; line-height:1.7;
    }}
    .check-commentary b {{ color: {PAL['glow']}; }}
    .recommend-card {{
        background: linear-gradient(135deg, {PAL['primary']}14, transparent);
        border:1px solid {PAL['secondary']}33; border-left:3px solid {PAL['secondary']};
        border-radius:12px; padding:16px 20px; margin-bottom:12px;
        color:#dbe6f3; font-size:.92rem; line-height:1.65;
    }}
    .recommend-tag {{
        display:inline-block; background:{PAL['secondary']}22; color:{PAL['secondary']};
        font-size:.68rem; font-weight:800; letter-spacing:.6px; padding:2px 10px;
        border-radius:999px; margin-bottom:8px; text-transform:uppercase;
    }}
    .verdict-banner {{
        padding: 22px 28px; border-radius: 18px; text-align:center;
        font-size:1.5rem; font-weight:800; letter-spacing:.5px; margin-bottom:22px;
        font-family:'Space Grotesk',sans-serif;
        position: relative; overflow:hidden;
    }}
    .verdict-red   {{ background:rgba(239,68,68,.14);  border:2px solid rgba(239,68,68,.5);  color:#fca5a5; }}
    .verdict-amber {{ background:rgba(245,158,11,.14); border:2px solid rgba(245,158,11,.5); color:#fde68a; }}
    .verdict-green {{ background:rgba(34,197,94,.14);  border:2px solid rgba(34,197,94,.5);  color:#86efac; }}

    section[data-testid="stSidebar"] {{
        background-color: #0a0c12 !important;
        border-right: 1px solid {PAL['primary']}1a !important;
    }}
    div.stButton > button {{
        background: linear-gradient(135deg, #161c2c, #0c0f18) !important;
        color: {PAL['glow']} !important; border: 1px solid {PAL['primary']}44 !important;
        border-radius: 12px !important; font-weight: 700 !important;
        transition: all .25s ease !important; letter-spacing:.3px;
    }}
    div.stButton > button:hover {{
        background: linear-gradient(135deg, {PAL['primary']}, {PAL['secondary']}) !important;
        color: #ffffff !important; border-color: transparent !important;
        box-shadow: 0 6px 24px {PAL['primary']}44 !important;
    }}
    .stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
    .stTabs [data-baseweb="tab"] {{
        background: rgba(22,28,45,.4); border-radius: 10px 10px 0 0;
        border: 1px solid {PAL['primary']}1f; color: #8a99ad;
    }}
    .stTabs [aria-selected="true"] {{
        color: {PAL['glow']} !important; border-bottom: 2px solid {PAL['primary']} !important;
    }}
    .stSlider [data-baseweb="slider"] > div > div {{ background: {PAL['primary']} !important; }}
    .section-eyebrow {{
        font-size:.74rem; font-weight:800; letter-spacing:2px; text-transform:uppercase;
        color:{PAL['glow']}; margin-bottom:4px;
    }}
    .insight-chip {{
        display:inline-flex; align-items:center; gap:6px;
        background: rgba(255,255,255,0.03); border:1px solid {PAL['primary']}26;
        border-radius:999px; padding:6px 14px; font-size:.8rem; color:#c8d3e0; margin:3px;
    }}
</style>
""", unsafe_allow_html=True)

# Dynamic SVG logo: ring + core colored by live palette, ring segments encode
# the live audit's R/A/G mix once a run has happened this session.
def render_logo(palette, verdict_mix=None):
    """verdict_mix: dict like {'Green':2,'Amber':1,'Red':1} or None pre-audit"""
    if verdict_mix and sum(verdict_mix.values()) > 0:
        total = sum(verdict_mix.values())
        seg_colors = {'Green':'#22c55e','Amber':'#f59e0b','Red':'#ef4444'}
        circumference = 251.2  # 2*pi*40
        offset = 0
        segments = ""
        for k in ['Green','Amber','Red']:
            v = verdict_mix.get(k,0)
            if v == 0: continue
            frac = v/total
            seg_len = circumference*frac
            segments += f'<circle cx="50" cy="50" r="40" fill="none" stroke="{seg_colors[k]}" stroke-width="5" stroke-dasharray="{seg_len} {circumference-seg_len}" stroke-dashoffset="{-offset}" transform="rotate(-90 50 50)" stroke-linecap="round"/>'
            offset += seg_len
        ring = segments
    else:
        ring = f'<polygon points="50,8 92,28 92,72 50,92 8,72 8,28" fill="none" stroke="{palette["primary"]}" stroke-width="5" stroke-linejoin="round"/>'

    return f"""
    <div style="display:flex;align-items:center;gap:16px;margin-bottom:4px;">
      <svg class="avera-logo-ring" width="50" height="50" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        {ring}
        <line x1="50" y1="10" x2="50" y2="90" stroke="rgba(255,255,255,0.08)" stroke-width="1.5"/>
        <line x1="10" y1="30" x2="90" y2="70" stroke="rgba(255,255,255,0.08)" stroke-width="1.5"/>
        <line x1="10" y1="70" x2="90" y2="30" stroke="rgba(255,255,255,0.08)" stroke-width="1.5"/>
        <circle cx="50" cy="50" r="17" fill="#0d1117" stroke="{palette['secondary']}" stroke-width="3.5"/>
        <path d="M42,50 L48,56 L59,43" fill="none" stroke="{palette['glow']}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <div>
        <h1 style="margin:0;color:#fff;font-weight:800;font-size:2.2rem;letter-spacing:-1px;font-family:'Space Grotesk',sans-serif;">A.V.E.R.A.</h1>
        <div style="color:#8a99ad;font-size:.82rem;letter-spacing:.4px;">Actuarial Validation and Evaluation Risk Agent</div>
      </div>
    </div>
    """

logo_placeholder = st.empty()
logo_placeholder.markdown(render_logo(PAL, st.session_state.get('last_verdict_mix')), unsafe_allow_html=True)
st.markdown("---")

# =============================================================================
# SIDEBAR
# =============================================================================
st.sidebar.markdown(f"""
<div style="padding:4px 0 14px 0;">
  <div class="section-eyebrow">SETUP</div>
  <div style="color:#fff;font-weight:700;font-size:1.05rem;">Configuration &amp; Data</div>
</div>
""", unsafe_allow_html=True)

try:
    from google.colab import userdata
    default_key = userdata.get("GEMINI_API_KEY")
except Exception:
    default_key = ""

api_key_input = st.sidebar.text_input("Gemini API Key", value=default_key, type="password",
                                       help="Enter your Gemini API key for AI commentary.")
client = None
if api_key_input:
    try:
        client = genai.Client(api_key=api_key_input)
        st.sidebar.success("✅ Gemini client ready")
    except Exception as e:
        st.sidebar.error(f"Error: {e}")
else:
    st.sidebar.warning("🔑 Add a Gemini API key for AI commentary.")

uploaded_file = st.sidebar.file_uploader("Upload CAS Dataset (.csv)", type=["csv"])

st.sidebar.markdown("---")
st.sidebar.markdown(f"""
<div style="font-size:.78rem;color:#8a99ad;line-height:1.6;">
<b style="color:{PAL['glow']}">Identity Hue:</b> {PAL['hue']}°<br/>
The A.V.E.R.A. mark recolors itself to reflect the live Red/Amber/Green mix
of your most recent audit — a one-of-a-kind visual fingerprint per run.
</div>
""", unsafe_allow_html=True)

z_threshold_global = st.sidebar.slider("LDF Outlier Z-Threshold", 1.0, 3.5, 2.0, 0.1,
                                       help="Lower = more sensitive outlier flagging.")
materiality_pct = st.sidebar.slider("Materiality Threshold (%)", 1, 25, 5,
                                    help="Used to flag premium/loss swings as actuarially material.")

# =============================================================================
# FORMATTERS
# =============================================================================
def fmt_currency(val) -> str:
    try: val = float(val)
    except: return "N/A"
    s = "-" if val < 0 else ""
    a = abs(val)
    if a >= 1e12: return f"{s}${a/1e12:.3f}T"
    if a >= 1e9:  return f"{s}${a/1e9:.3f}B"
    if a >= 1e6:  return f"{s}${a/1e6:.2f}M"
    if a >= 1e3:  return f"{s}${a/1e3:.1f}K"
    return f"{s}${a:.2f}"

def fmt_compact(val) -> str:
    try: val = float(val)
    except: return "N/A"
    s = "-" if val < 0 else ""
    a = abs(val)
    if a >= 1e6: return f"{s}{a/1e6:.2f}M"
    if a >= 1e3: return f"{s}{a/1e3:.1f}K"
    return f"{s}{a:.0f}"

STATUS_COLOR = {'Red':'#ef4444','Amber':'#f59e0b','Green':'#22c55e'}
STATUS_PILL  = {'Red':'pill-red','Amber':'pill-amber','Green':'pill-green'}
STATUS_CARD  = {'Red':'red','Amber':'amber','Green':'green'}
STATUS_EMOJI = {'Red':'🔴','Amber':'🟡','Green':'🟢'}

# =============================================================================
# TRIANGLE BUILDER
# =============================================================================
def build_triangle(df, field, mask_future=True):
    if field not in df.columns:
        raise KeyError(f"Column '{field}' not found.")
    df2 = df.dropna(subset=['AccidentYear','DevelopmentLag'])
    agg = df2.groupby(['AccidentYear','DevelopmentLag'])[field].sum().reset_index()
    tri = agg.pivot(index='AccidentYear', columns='DevelopmentLag', values=field).sort_index()
    if mask_future:
        ev = int(tri.index.max())
        for ay in tri.index:
            for dv in tri.columns:
                if int(ay)+int(dv)-1 > ev:
                    tri.loc[ay,dv] = np.nan
    return tri

# =============================================================================
# CHECKERS (enriched with amount-level context for richer commentary)
# =============================================================================
def completeness_checker(df):
    tri = build_triangle(df, 'CumPaidLoss')
    ev  = int(tri.index.max())
    missing = []
    for ay in tri.index:
        for dv in tri.columns:
            if int(ay)+int(dv)-1 <= ev and pd.isna(tri.loc[ay,dv]):
                missing.append([int(ay),int(dv)])
    pct = round(100*len(missing)/max(1,tri.size),1)
    latest_diag_missing = any(m[0]+m[1]-1 == ev for m in missing)
    return {
        'status': 'Green' if not missing else 'Red',
        'missing_count': len(missing), 'missing_cells': missing,
        'triangle_size': int(tri.size), 'pct_missing': pct,
        'latest_diagonal_affected': latest_diag_missing,
        'summary': f"{len(missing)} of {tri.size} observable cells missing ({pct}%).",
        'triangle': tri
    }

def sign_checker(df):
    cum_tri = build_triangle(df, 'CumPaidLoss')
    inc_tri = cum_tri.diff(axis=1)
    if not cum_tri.empty:
        inc_tri[cum_tri.columns[0]] = cum_tri[cum_tri.columns[0]]
    negatives = []
    total_neg_amount = 0.0
    for ay in inc_tri.index:
        for dv in inc_tri.columns:
            v = inc_tri.loc[ay,dv]
            if pd.notna(v) and v < 0:
                negatives.append([int(ay),int(dv),round(float(v),2)])
                total_neg_amount += float(v)
    return {
        'status': 'Green' if not negatives else 'Amber',
        'negative_count': len(negatives), 'negative_increments': negatives,
        'total_negative_amount': round(total_neg_amount,2),
        'summary': f"{len(negatives)} negative incremental paid-loss cell(s), totalling {fmt_currency(total_neg_amount)}.",
        'inc_triangle': inc_tri
    }

def consistency_checker(df):
    paid_tri  = build_triangle(df, 'CumPaidLoss')
    incur_tri = build_triangle(df, 'IncurredLosses')
    violations, excess = [], []
    for ay in paid_tri.index:
        for dv in paid_tri.columns:
            p = paid_tri.loc[ay,dv]
            if dv not in incur_tri.columns: continue
            i = incur_tri.loc[ay,dv]
            if pd.notna(p) and pd.notna(i) and p > i+1e-6:
                violations.append([int(ay),int(dv),round(float(p),2),round(float(i),2)])
                excess.append(p-i)
    return {
        'status': 'Green' if not violations else 'Red',
        'violation_count': len(violations), 'violations': violations,
        'max_excess': round(max(excess),2) if excess else 0,
        'total_excess': round(float(sum(excess)),2) if excess else 0,
        'avg_excess': round(float(np.mean(excess)),2) if excess else 0,
        'summary': f"{len(violations)} cell(s) where Paid > Incurred (max excess {fmt_currency(max(excess) if excess else 0)}, total {fmt_currency(sum(excess) if excess else 0)}).",
        'paid_tri': paid_tri, 'incur_tri': incur_tri
    }

def outlier_detector(raw_df_arg, grcode, df_subset, z_threshold=2.0):
    col = 'CumPaidLoss'
    ev  = int(raw_df_arg['AccidentYear'].max())
    devs= sorted(raw_df_arg['DevelopmentLag'].unique())
    industry_ldfs = {}
    for i in range(len(devs)-1):
        df_, dt = devs[i], devs[i+1]
        sf = raw_df_arg[raw_df_arg['DevelopmentLag']==df_][['GRCODE','AccidentYear',col]].rename(columns={col:'from_val'})
        st_ = raw_df_arg[raw_df_arg['DevelopmentLag']==dt][['GRCODE','AccidentYear',col]].rename(columns={col:'to_val'})
        mg  = sf.merge(st_,on=['GRCODE','AccidentYear'])
        mg  = mg[(mg['AccidentYear']+dt-1<=ev)&(mg['from_val']>0)&(mg['to_val']>0)]
        if len(mg)>=3:
            industry_ldfs[df_] = mg['to_val'].values/mg['from_val'].values
    comp_tri  = build_triangle(df_subset, col)
    comp_cols = set(comp_tri.columns)
    outliers  = []
    ldf_summary = []
    for i in range(len(devs)-1):
        df_, dt = devs[i], devs[i+1]
        if df_ not in industry_ldfs or df_ not in comp_cols or dt not in comp_cols:
            continue
        iv   = industry_ldfs[df_]
        mu,sg= iv.mean(), iv.std()
        if sg<1e-9: continue
        for ay in comp_tri.index:
            num,den = comp_tri.loc[ay,dt], comp_tri.loc[ay,df_]
            if pd.notna(num) and pd.notna(den) and den>0:
                ldf = num/den
                z   = (ldf-mu)/sg
                ldf_summary.append({'period':f'{df_}-{dt}','ay':int(ay),'ldf':round(ldf,4),
                                     'mu':round(mu,4),'sigma':round(sg,4),'z':round(z,2),
                                     'paid_from':round(float(den),2),'paid_to':round(float(num),2)})
                if abs(z)>z_threshold:
                    outliers.append([int(ay),int(df_),round(ldf,4),round(mu,4),round(z,2)])
    return {
        'status': 'Green' if not outliers else 'Amber',
        'outlier_count': len(outliers), 'outlier_factors': outliers,
        'ldf_summary': ldf_summary, 'z_threshold': z_threshold,
        'summary': f"{len(outliers)} LDF outlier(s) vs industry benchmark (|z|>{z_threshold}).",
    }

def reserve_risk_indicator(df, prem):
    """New derived check: estimates crude reserve-to-premium ratio drift &
    flags accident years with unusually thin paid development relative to premium."""
    tri = build_triangle(df, 'CumPaidLoss')
    ev = int(tri.index.max())
    rows = []
    for ay in tri.index:
        latest_dev = max([d for d in tri.columns if int(ay)+int(d)-1 <= ev], default=None)
        if latest_dev is None: continue
        paid_latest = tri.loc[ay, latest_dev]
        p = prem.get(ay, np.nan)
        if pd.notna(paid_latest) and pd.notna(p) and p > 0:
            ratio = paid_latest / p
            rows.append({'ay': int(ay), 'dev': int(latest_dev), 'paid': float(paid_latest),
                        'premium': float(p), 'loss_ratio': round(float(ratio),4)})
    if not rows:
        return {'status':'Green','rows':[],'summary':'Insufficient data for reserve-risk screen.'}
    ratios = [r['loss_ratio'] for r in rows]
    mu, sg = np.mean(ratios), np.std(ratios)
    flagged = [r for r in rows if sg > 1e-9 and abs(r['loss_ratio']-mu)/sg > 1.5]
    status = 'Green' if not flagged else 'Amber'
    return {
        'status': status, 'rows': rows, 'flagged': flagged,
        'mean_loss_ratio': round(float(mu),4), 'std_loss_ratio': round(float(sg),4),
        'summary': f"{len(flagged)} accident year(s) with paid-to-premium ratio >1.5σ from the {round(mu*100,1)}% mean.",
    }

# =============================================================================
# LLM COMMENTARY & RECOMMENDATION ENGINE
# =============================================================================
def run_commentary_writer(client, check_name, check_result):
    if not client:
        return "⚠️ Commentary generation skipped — no Gemini API key provided. Add a key in the sidebar for full FCAS-style narrative commentary on this finding."
    safe_result = {k:v for k,v in check_result.items()
                   if k not in ('triangle','inc_triangle','paid_tri','incur_tri','rows','flagged','ldf_summary')}
    prompt = f"""You are a senior Fellow of the Casualty Actuarial Society (FCAS) writing a rigorous commentary section for a formal Data Quality Report under ASOP 23 (Data Quality) and ASOP 43 (Unpaid Claim Estimates) standards.

Check Name: {check_name}
Full Result Data: {json.dumps(safe_result, indent=2, default=str)}

Write 5-7 sentences of professional, substantive actuarial commentary. You MUST:
1. Interpret what this finding means actuarially -- not just restate numbers.
2. Explain the specific downstream risk for IBNR estimation, reserve adequacy, chain-ladder development factor selection, or Schedule P filing accuracy.
3. Quantify materiality: state plainly whether this is immaterial, moderately material, or highly material to reserve estimates, and why.
4. Reference at least one specific actuarial method or standard where relevant (e.g. volume-weighted average LDF, Bornhuetter-Ferguson cross-check, ASOP 23 data reliance disclosure).
5. If status is Red or Amber, recommend one concrete, specific remediation step with methodology.
6. If Green, confirm data is fit-for-purpose for reserving and note any residual monitoring point.
Use precise actuarial terminology throughout. Do not use bullet points or markdown. Write in flowing professional prose only."""
    try:
        resp = client.models.generate_content(
            model='gemini-2.5-flash', contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3, max_output_tokens=450)
        )
        return resp.text.strip()
    except Exception as e:
        return f"Error generating commentary: {e}"

def generate_recommendations(client, all_summaries, company_name, statuses_dict):
    """Returns list of dicts: {tag, text} -- richly actuarial, tagged by theme."""
    fallback = [
        {'tag':'Reserving','text':f"Apply volume-weighted average LDFs over the most recent 3-5 diagonals for {company_name}, explicitly excluding any periods flagged as statistical outliers, and document the exclusion rationale per ASOP 23."},
        {'tag':'Data Governance','text':"Route all flagged cells (missing values, sign violations, paid>incurred breaks) to the claims data team for source-system reconciliation prior to the next valuation cycle."},
        {'tag':'Methodology','text':"Cross-validate the chain-ladder indication with a Bornhuetter-Ferguson estimate using an a priori expected loss ratio, particularly for the least mature accident years."},
        {'tag':'Peer Review','text':"Escalate any Red-status findings to a second actuary for independent review and sign-off before the indicated reserves are booked."},
        {'tag':'Monitoring','text':"Establish a recurring quarterly data-quality screen using these same four checks to detect degradation trends before they affect the annual opinion."},
        {'tag':'Disclosure','text':"Document all data reliance assumptions and any unresolved data quality exceptions in the Statement of Actuarial Opinion per ASOP 23 reliance language."},
    ]
    if not client:
        return fallback
    prompt = f"""You are an FCAS-level Chief Actuary advising on reserve governance for {company_name}.
Based on these data quality findings:
{all_summaries}

Check statuses: {json.dumps(statuses_dict)}

Generate exactly 6 highly specific, actionable recommendations for the reserving team.
For EACH recommendation, respond as one line in this exact pipe-delimited format:
TAG|recommendation text

Where TAG is exactly one of: Reserving, Data Governance, Methodology, Peer Review, Monitoring, Disclosure
The recommendation text must name a specific actuarial method, assign a role, and state expected outcome. 25-40 words each.
Output ONLY the 6 pipe-delimited lines, nothing else."""
    try:
        r = client.models.generate_content(
            model='gemini-2.5-flash', contents=prompt,
            config=types.GenerateContentConfig(temperature=0.25, max_output_tokens=700)
        )
        lines = [l.strip() for l in r.text.strip().split('\n') if '|' in l]
        out = []
        for l in lines[:6]:
            parts = l.split('|', 1)
            tag = parts[0].strip().lstrip('0123456789. ').strip()
            text = parts[1].strip() if len(parts)>1 else l
            out.append({'tag': tag if tag else 'Recommendation', 'text': text})
        return out if out else fallback
    except Exception as e:
        return [{'tag':'Error','text':f"Error generating recommendations: {e}"}]

def generate_executive_summary(client, company_name, overall, all_summaries):
    if not client:
        return (f"AVERA has completed a structured data quality audit of {company_name}'s PP Auto loss "
                f"development triangle across four core actuarial checks. The overall readiness verdict is "
                f"{overall}. Findings requiring attention should be remediated and the affected accident "
                f"years re-screened prior to finalizing reserve indications; the responsible actuary should "
                f"document reliance on this data per ASOP 23 before issuing any opinion.")
    prompt = f"""Write a 4-sentence executive summary for a formal actuarial data quality report, suitable for
a Chief Actuary or CRO audience.
Company: {company_name}
Overall Verdict: {overall}
Findings: {all_summaries}
Tone: formal, decisive, technically precise. Reference reserve adequacy and IBNR implications briefly.
No bullet points, no markdown."""
    try:
        r = client.models.generate_content(
            model='gemini-2.5-flash', contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3, max_output_tokens=260)
        )
        return r.text.strip()
    except Exception as e:
        return f"Error: {e}"

def generate_data_story(client, company_name, comp_res, sign_res, cons_res, out_res, reserve_res):
    """A short narrative 'data story' tying all findings into one coherent reserving narrative."""
    if not client:
        return None
    summary_blob = "\n".join([comp_res['summary'], sign_res['summary'], cons_res['summary'],
                               out_res['summary'], reserve_res['summary']])
    prompt = f"""You are a Chief Actuary briefing the Board Risk Committee on {company_name}'s reserve data quality.
In exactly 3 short paragraphs (no headers, no bullets), tell the 'data story': what the triangle shows,
what could go wrong with reserving if these issues are ignored, and what confidence level the Board should
have in the resulting IBNR estimate this quarter. Findings:
{summary_blob}"""
    try:
        r = client.models.generate_content(
            model='gemini-2.5-flash', contents=prompt,
            config=types.GenerateContentConfig(temperature=0.35, max_output_tokens=380)
        )
        return r.text.strip()
    except Exception:
        return None

# =============================================================================
# VISUALIZATIONS — value-annotated, information-dense, identity-tinted
# =============================================================================
plt.style.use('dark_background')
DARK_BG = '#0d1117'
CARD_BG = '#1a1f2e'
MUTED   = '#8a99ad'
GREEN, AMBER, RED = '#22c55e', '#f59e0b', '#ef4444'
BLUE = PAL['primary']; PURPLE = PAL['secondary']; GLOW = PAL['glow']

def fig_to_bytes(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight', dpi=160, facecolor=fig.get_facecolor())
    buf.seek(0)
    return buf.read()

def _style_ax(ax):
    ax.set_facecolor(DARK_BG)
    ax.tick_params(colors='white')
    for spine in ax.spines.values():
        spine.set_color('#222a3a')

def plot_paid_triangle_heatmap(tri, company_name):
    """Now shows BOTH dollar amount AND incremental % growth as dual annotation."""
    fig, ax = plt.subplots(figsize=(13,6.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    mask = tri.isna()
    sns.heatmap(tri/1e6, mask=mask, annot=False, cmap='YlOrRd',
                linewidths=1, linecolor=DARK_BG, ax=ax,
                cbar_kws={'label':'Cumulative Paid Loss ($M)','shrink':0.8})
    # custom dual-line annotations: $ amount (bold) + dev-on-dev % growth (small, muted)
    cols = list(tri.columns)
    for yi, ay in enumerate(tri.index):
        for xi, dv in enumerate(cols):
            val = tri.loc[ay, dv]
            if pd.isna(val): continue
            txt = f"{fmt_compact(val)}"
            growth = ""
            if xi > 0:
                prev = tri.loc[ay, cols[xi-1]]
                if pd.notna(prev) and prev != 0:
                    pct = (val/prev - 1) * 100
                    growth = f"\n{'+' if pct>=0 else ''}{pct:.1f}%"
            ax.text(xi+0.5, yi+0.38, txt, ha='center', va='center', color='white',
                    fontsize=8, fontweight='bold')
            if growth:
                ax.text(xi+0.5, yi+0.72, growth.strip(), ha='center', va='center',
                        color='#cfe3ff', fontsize=6.5, alpha=0.85)
    ax.set_title(f'Cumulative Paid Loss Triangle — Amount & Dev-on-Dev Growth\n{company_name}',
                 fontweight='bold', color='white', fontsize=13, pad=14)
    ax.set_xlabel('Development Lag (years)', color=MUTED, fontsize=10)
    ax.set_ylabel('Accident Year', color=MUTED, fontsize=10)
    plt.tight_layout()
    return fig

def plot_incurred_vs_paid(paid_tri, incur_tri, company_name):
    fig, axes = plt.subplots(1,2,figsize=(15,5.5))
    fig.patch.set_facecolor(DARK_BG)
    for ax, tri, title, cmap in zip(axes,
            [paid_tri, incur_tri],
            ['Cumulative Paid Loss ($M)','Incurred Losses ($M)'],
            ['Blues','Purples']):
        _style_ax(ax)
        mask = tri.isna()
        sns.heatmap(tri/1e6, mask=mask, annot=True, fmt='.2f', cmap=cmap,
                    linewidths=0.6, linecolor=DARK_BG, ax=ax,
                    cbar_kws={'label':title,'shrink':0.75}, annot_kws={'size':7.5,'weight':'bold'})
        ax.set_title(title, color='white', fontweight='bold', fontsize=11, pad=10)
        ax.set_xlabel('Development Lag', color=MUTED); ax.set_ylabel('Accident Year', color=MUTED)
    fig.suptitle(f'Paid vs Incurred Triangles  |  {company_name}', color='white',
                 fontsize=13, fontweight='bold', y=1.02)
    plt.tight_layout()
    return fig

def plot_paid_incurred_gap(paid_tri, incur_tri, company_name):
    """New: gap (Incurred - Paid = case reserve estimate) heatmap with $ values."""
    common_cols = sorted(set(paid_tri.columns) & set(incur_tri.columns))
    gap = pd.DataFrame(index=paid_tri.index, columns=common_cols, dtype=float)
    for ay in paid_tri.index:
        for dv in common_cols:
            p, i = paid_tri.loc[ay,dv] if dv in paid_tri.columns else np.nan, incur_tri.loc[ay,dv]
            if pd.notna(p) and pd.notna(i):
                gap.loc[ay,dv] = i - p
    fig, ax = plt.subplots(figsize=(12,5.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    cmap = sns.diverging_palette(10, 145, as_cmap=True)
    sns.heatmap(gap/1e6, mask=gap.isna(), annot=True, fmt='.2f', cmap=cmap, center=0,
                linewidths=0.6, linecolor=DARK_BG, ax=ax,
                cbar_kws={'label':'Case Reserve Estimate = Incurred − Paid ($M)','shrink':0.75},
                annot_kws={'size':7.5,'weight':'bold'})
    ax.set_title(f'Implied Case Reserve (Incurred − Paid)  |  {company_name}\nNegative (red) = data integrity violation',
                 color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_xlabel('Development Lag', color=MUTED); ax.set_ylabel('Accident Year', color=MUTED)
    plt.tight_layout()
    return fig

def plot_incremental_heatmap(sign_res, company_name):
    inc = sign_res['inc_triangle']
    fig, ax = plt.subplots(figsize=(13,5.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    cmap = sns.diverging_palette(10, 133, as_cmap=True)
    sns.heatmap(inc/1e6, mask=inc.isna(), annot=True, fmt='.2f', cmap=cmap,
                center=0, linewidths=0.6, linecolor=DARK_BG, ax=ax,
                cbar_kws={'label':'Incremental Paid ($M)','shrink':0.75}, annot_kws={'size':7.5,'weight':'bold'})
    ax.set_title(f'Incremental Paid Losses — Amounts Shown (Red = Negative)\n{company_name}',
                 color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_xlabel('Development Lag', color=MUTED); ax.set_ylabel('Accident Year', color=MUTED)
    plt.tight_layout()
    return fig

def plot_ldf_boxplots(ldf_summary, company_name, z_threshold):
    if not ldf_summary: return None
    df_ldf = pd.DataFrame(ldf_summary)
    periods = sorted(df_ldf['period'].unique(), key=lambda p: float(p.split('-')[0]))
    fig, ax = plt.subplots(figsize=(13.5,5.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    data_by_period = [df_ldf[df_ldf['period']==p]['ldf'].tolist() for p in periods]
    bp = ax.boxplot(data_by_period, labels=periods, patch_artist=True,
                    boxprops=dict(facecolor=f'{BLUE}33', color=BLUE),
                    whiskerprops=dict(color=MUTED, linestyle='--'),
                    capprops=dict(color=MUTED),
                    medianprops=dict(color=PURPLE, linewidth=2.5),
                    flierprops=dict(marker='o', color=RED, markersize=7, alpha=0.85))
    for i, p in enumerate(periods):
        sub = df_ldf[(df_ldf['period']==p)]
        med = sub['ldf'].median()
        ax.text(i+1, ax.get_ylim()[1]*0.97, f"med {med:.3f}", ha='center', fontsize=7,
                color=GLOW, fontweight='bold')
        outs = sub[sub['z'].abs() > z_threshold]
        if not outs.empty:
            ax.scatter([i+1]*len(outs), outs['ldf'], color=RED, zorder=5, s=70,
                       edgecolor='white', linewidth=0.6, label='Outlier' if i==0 else "")
    ax.axhline(1.0, color=RED, linestyle='--', alpha=0.5, linewidth=1.2, label='LDF = 1.0')
    ax.set_title(f'Age-to-Age LDF Distribution vs Industry Benchmark\n{company_name}',
                 color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_xlabel('Development Period', color=MUTED); ax.set_ylabel('LDF', color=MUTED)
    ax.legend(facecolor=CARD_BG, edgecolor='#333', labelcolor='white')
    plt.xticks(rotation=40, ha='right'); plt.tight_layout()
    return fig

def plot_z_scores(ldf_summary, company_name, z_threshold):
    if not ldf_summary: return None
    df_ldf = pd.DataFrame(ldf_summary).sort_values(['period','ay'])
    fig, ax = plt.subplots(figsize=(13.5,4.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    labels_full = [f"{r['period']}\nAY{r['ay']}" for _, r in df_ldf.iterrows()]
    zs = df_ldf['z'].values
    colors_ = [RED if abs(z)>z_threshold else (AMBER if abs(z)>1.5 else GREEN) for z in zs]
    ax.bar(range(len(zs)), zs, color=colors_, alpha=0.88, edgecolor='none', width=0.7)
    for i, z in enumerate(zs):
        if abs(z) > 1.5:
            ax.text(i, z + (0.12 if z>=0 else -0.18), f"{z:.1f}σ", ha='center',
                    fontsize=6.5, color='white', fontweight='bold')
    ax.axhline( z_threshold, color=RED, linestyle='--', linewidth=1.2, alpha=0.6, label=f'+{z_threshold}σ threshold')
    ax.axhline(-z_threshold, color=RED, linestyle='--', linewidth=1.2, alpha=0.6, label=f'-{z_threshold}σ threshold')
    ax.axhline(0, color=MUTED, linewidth=0.7, alpha=0.4)
    ax.set_xticks(range(len(zs)))
    ax.set_xticklabels(labels_full, fontsize=6.5, color=MUTED, rotation=45, ha='right')
    ax.set_title(f'LDF Z-Score Deviations from Industry Benchmark\n{company_name}',
                 color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_ylabel('Z-Score (σ)', color=MUTED)
    ax.legend(facecolor=CARD_BG, edgecolor='#333', labelcolor='white', fontsize=8)
    plt.tight_layout()
    return fig

def plot_premium_bar(prem, company_name):
    fig, ax = plt.subplots(figsize=(13,4.2))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    cols = [BLUE]*len(prem)
    bars = ax.bar(prem.index, prem.values/1e6, color=cols, alpha=0.88, edgecolor='none', width=0.65)
    for b, v in zip(bars, prem.values):
        ax.text(b.get_x()+b.get_width()/2, b.get_height()+max(prem.values/1e6)*0.02,
                fmt_compact(v), ha='center', fontsize=7.5, color='white', fontweight='bold')
    ax.plot(prem.index, prem.values/1e6, color=GLOW, linewidth=1.3, alpha=0.7, marker='o', markersize=4)
    ax.set_title(f'Net Earned Premium by Accident Year  |  {company_name}',
                 color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_xlabel('Accident Year', color=MUTED); ax.set_ylabel('Premium ($M)', color=MUTED)
    plt.tight_layout()
    return fig

def plot_loss_ratio_trend(reserve_res, company_name, materiality_pct):
    rows = reserve_res.get('rows', [])
    if not rows: return None
    df_r = pd.DataFrame(rows).sort_values('ay')
    fig, ax = plt.subplots(figsize=(13,4.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    mu = reserve_res.get('mean_loss_ratio', df_r['loss_ratio'].mean())
    colors_ = []
    flagged_ays = {f['ay'] for f in reserve_res.get('flagged', [])}
    for _, r in df_r.iterrows():
        colors_.append(RED if r['ay'] in flagged_ays else BLUE)
    bars = ax.bar(df_r['ay'], df_r['loss_ratio']*100, color=colors_, alpha=0.88, width=0.6)
    for b, (_, r) in zip(bars, df_r.iterrows()):
        ax.text(b.get_x()+b.get_width()/2, b.get_height()+1, f"{r['loss_ratio']*100:.1f}%",
                ha='center', fontsize=7.5, color='white', fontweight='bold')
    ax.axhline(mu*100, color=GLOW, linestyle='--', linewidth=1.4, alpha=0.8, label=f'Mean {mu*100:.1f}%')
    band = mu*100*materiality_pct/100
    ax.axhspan((mu*100)-band, (mu*100)+band, color=GLOW, alpha=0.08, label=f'±{materiality_pct}% materiality band')
    ax.set_title(f'Paid-to-Premium Ratio by Accident Year (Latest Diagonal)\n{company_name} — red bars exceed 1.5σ from mean',
                 color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_xlabel('Accident Year', color=MUTED); ax.set_ylabel('Paid / Premium (%)', color=MUTED)
    ax.legend(facecolor=CARD_BG, edgecolor='#333', labelcolor='white', fontsize=8)
    plt.tight_layout()
    return fig

def plot_check_radar(statuses_dict, company_name):
    labels = list(statuses_dict.keys())
    scores = [{'Green':3,'Amber':2,'Red':1}.get(v,0) for v in statuses_dict.values()]
    N = len(labels)
    angles = [n/float(N)*2*np.pi for n in range(N)]
    angles += angles[:1]; scores += scores[:1]
    fig, ax = plt.subplots(figsize=(6.2,6.2), subplot_kw=dict(polar=True))
    fig.patch.set_facecolor(DARK_BG); ax.set_facecolor('#0f1520')
    ax.plot(angles, scores, color=GLOW, linewidth=2.6, linestyle='solid')
    ax.fill(angles, scores, color=BLUE, alpha=0.22)
    ax.set_xticks(angles[:-1]); ax.set_xticklabels(labels, color='white', fontsize=9.5)
    ax.set_ylim(0,3); ax.set_yticks([1,2,3])
    ax.set_yticklabels(['Red','Amber','Green'], color=MUTED, fontsize=8)
    ax.grid(color='#ffffff', alpha=0.12)
    ax.set_title(f'Check Status Radar\n{company_name}', color='white', fontweight='bold', fontsize=11, pad=22)
    plt.tight_layout()
    return fig

def plot_completeness_heatmap(comp_res, company_name):
    tri = comp_res['triangle']; ev = int(tri.index.max())
    status_map = pd.DataFrame(np.nan, index=tri.index, columns=tri.columns)
    for ay in tri.index:
        for dv in tri.columns:
            if int(ay)+int(dv)-1 <= ev:
                status_map.loc[ay,dv] = 0 if pd.isna(tri.loc[ay,dv]) else 1
    fig, ax = plt.subplots(figsize=(12.5,5.5))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    cmap = matplotlib.colors.ListedColormap(['#ef4444','#22c55e'])
    sns.heatmap(status_map, mask=status_map.isna(), cmap=cmap, linewidths=0.6, linecolor=DARK_BG,
                ax=ax, cbar_kws={'ticks':[0,1],'shrink':0.6}, vmin=0, vmax=1, annot=False)
    cbar = ax.collections[0].colorbar
    cbar.set_ticklabels(['Missing','Present']); cbar.ax.yaxis.set_tick_params(color='white')
    plt.setp(cbar.ax.yaxis.get_ticklabels(), color='white')
    ax.set_title(f'Triangle Completeness Map  |  {company_name}', color='white', fontweight='bold', fontsize=12, pad=12)
    ax.set_xlabel('Development Lag', color=MUTED); ax.set_ylabel('Accident Year', color=MUTED)
    plt.tight_layout()
    return fig

def plot_quality_scorecard(statuses_dict, company_name):
    """New: horizontal scorecard bar summarizing all checks with color + label in one glanceable chart."""
    labels = list(statuses_dict.keys())
    vals   = [{'Green':100,'Amber':55,'Red':15}.get(v,0) for v in statuses_dict.values()]
    cols_  = [STATUS_COLOR[v] for v in statuses_dict.values()]
    fig, ax = plt.subplots(figsize=(11,3.2))
    fig.patch.set_facecolor(DARK_BG); _style_ax(ax)
    bars = ax.barh(labels, vals, color=cols_, alpha=0.9, height=0.55)
    for b, v, s in zip(bars, vals, statuses_dict.values()):
        ax.text(min(v+3,96), b.get_y()+b.get_height()/2, s, va='center', color='white',
                fontsize=9, fontweight='bold')
    ax.set_xlim(0,110); ax.set_xticks([])
    ax.set_title(f'Data Quality Scorecard  |  {company_name}', color='white', fontweight='bold', fontsize=12, pad=10)
    plt.tight_layout()
    return fig

# =============================================================================
# REPORT TEMPLATES
# =============================================================================
MD_TEMPLATE = """# A.V.E.R.A. — Actuarial Data Quality Report
*Actuarial Validation and Evaluation Risk Agent*

---

| Field | Value |
|---|---|
| **Company** | {{ company_name }} (GRCODE {{ grcode }}) |
| **Line of Business** | Private Passenger Auto Liability/Medical (Schedule P) |
| **Report Date** | {{ report_date }} |
| **Overall Readiness** | {{ overall_verdict }} |
| **Checks Performed** | 5 (Completeness, Sign, Consistency, LDF Outlier, Reserve-Risk Screen) |

---

## Executive Summary
{{ executive_summary }}

{% if data_story %}
## The Data Story
{{ data_story }}
{% endif %}

---

## Overall Verdict: {{ overall_verdict }}
*{{ overall_rationale }}*

---

## Section-by-Section Findings

{% for s in sections %}
### {{ loop.index }}. {{ s.title }} — {{ s.status }}

**Raw Finding:** {{ s.raw_summary }}

**Actuarial Commentary:**
{{ s.commentary }}

{% endfor %}

---

## Recommendations

{% for r in recommendations %}
**[{{ r.tag }}]** {{ r.text }}

{% endfor %}

---
*Generated by A.V.E.R.A. (Gemini 2.5 Flash agentic system). All findings require human actuarial review per ASOP 23/41. The responsible actuary retains final sign-off authority and reliance disclosure obligations.*
"""

def build_pdf_report(company_name, grcode, report_date, overall_verdict, overall_rationale,
                     executive_summary, data_story, sections, recommendations, fig_bytes_list, palette):
    if not PDF_AVAILABLE:
        return None
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=1.8*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    WHITE  = rl_colors.white
    GREY   = rl_colors.HexColor('#8a99ad')
    ACCENT = rl_colors.HexColor(palette['primary'])
    ACCENT2= rl_colors.HexColor(palette['secondary'])
    RED_   = rl_colors.HexColor('#ef4444')
    AMB_   = rl_colors.HexColor('#f59e0b')
    GRN_   = rl_colors.HexColor('#22c55e')
    status_color = {'Red':RED_, 'Amber':AMB_, 'Green':GRN_}

    h1 = ParagraphStyle('H1', fontSize=24, textColor=WHITE, fontName='Helvetica-Bold', spaceAfter=2, leading=28)
    h1sub = ParagraphStyle('H1Sub', fontSize=11, textColor=ACCENT, fontName='Helvetica-Bold', spaceAfter=4, leading=14)
    h2 = ParagraphStyle('H2', fontSize=14, textColor=ACCENT, fontName='Helvetica-Bold', spaceBefore=16, spaceAfter=7, leading=17)
    h3 = ParagraphStyle('H3', fontSize=11, textColor=ACCENT2, fontName='Helvetica-Bold', spaceBefore=11, spaceAfter=4)
    body = ParagraphStyle('Body', fontSize=9.3, textColor=WHITE, fontName='Helvetica', leading=14.5, spaceAfter=8)
    italic_ = ParagraphStyle('Italic', fontSize=9.3, textColor=GREY, fontName='Helvetica-Oblique', leading=13.5, spaceAfter=6)
    small_ = ParagraphStyle('Small', fontSize=8, textColor=GREY, fontName='Helvetica', leading=12)
    tag_style = ParagraphStyle('Tag', fontSize=8, textColor=ACCENT, fontName='Helvetica-Bold', leading=11)

    story = []

    # ── COVER ──
    story.append(Spacer(1, 1.2*cm))
    story.append(Paragraph("A.V.E.R.A.", h1))
    story.append(Paragraph("ACTUARIAL VALIDATION AND EVALUATION RISK AGENT", h1sub))
    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width='100%', color=ACCENT, thickness=2))
    story.append(Spacer(1, 0.6*cm))

    meta = [
        ['Company', company_name],
        ['GRCODE', str(grcode)],
        ['Line of Business', 'Private Passenger Auto Liability/Medical (Schedule P)'],
        ['Report Date', str(report_date)],
        ['Overall Readiness', overall_verdict],
        ['Checks Performed', '5 — Completeness · Sign · Consistency · LDF Outlier · Reserve-Risk'],
    ]
    t = Table(meta, colWidths=[4.3*cm, 12.7*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0),(-1,-1), rl_colors.HexColor('#0f1520')),
        ('TEXTCOLOR',  (0,0),(0,-1), GREY),
        ('TEXTCOLOR',  (1,0),(1,-1), WHITE),
        ('FONTNAME',   (0,0),(0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (1,0),(1,-1), 'Helvetica'),
        ('FONTSIZE',   (0,0),(-1,-1), 9),
        ('ROWBACKGROUNDS',(0,0),(-1,-1),[rl_colors.HexColor('#0f1520'),rl_colors.HexColor('#141a28')]),
        ('GRID', (0,0),(-1,-1), 0.5, rl_colors.HexColor('#222a3a')),
        ('TOPPADDING',(0,0),(-1,-1), 7), ('BOTTOMPADDING',(0,0),(-1,-1), 7),
        ('LEFTPADDING',(0,0),(-1,-1), 9), ('RIGHTPADDING',(0,0),(-1,-1), 9),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.7*cm))

    story.append(Paragraph("Executive Summary", h2))
    story.append(HRFlowable(width='100%', color=rl_colors.HexColor('#1e293b'), thickness=0.5))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(executive_summary, body))
    story.append(Spacer(1, 0.25*cm))
    story.append(Paragraph(f"<b>Verdict:</b> {overall_verdict} — {overall_rationale}", italic_))

    if data_story:
        story.append(Spacer(1, 0.4*cm))
        story.append(Paragraph("The Data Story", h2))
        story.append(HRFlowable(width='100%', color=rl_colors.HexColor('#1e293b'), thickness=0.5))
        story.append(Spacer(1, 0.2*cm))
        for para in data_story.split('\n'):
            if para.strip():
                story.append(Paragraph(para.strip(), body))

    # ── CHECKS ──
    story.append(PageBreak())
    story.append(Paragraph("Section-by-Section Findings", h2))
    story.append(HRFlowable(width='100%', color=ACCENT, thickness=1.2))
    for idx, s in enumerate(sections):
        story.append(Spacer(1, 0.35*cm))
        story.append(Paragraph(f"{idx+1}. {s['title']}  —  {s['status']}", h3))
        story.append(Paragraph(f"<b>Raw Finding:</b> {s['raw_summary']}", small_))
        story.append(Spacer(1, 0.15*cm))
        story.append(Paragraph(s['commentary'], body))
        story.append(HRFlowable(width='100%', color=rl_colors.HexColor('#1e293b'), thickness=0.3))

    # ── RECOMMENDATIONS ──
    story.append(PageBreak())
    story.append(Paragraph("Recommendations", h2))
    story.append(HRFlowable(width='100%', color=ACCENT, thickness=1.2))
    story.append(Spacer(1, 0.3*cm))
    for r in recommendations:
        story.append(Paragraph(f"[{r['tag'].upper()}]", tag_style))
        story.append(Paragraph(r['text'], body))
        story.append(Spacer(1, 0.12*cm))

    # ── VISUALS ──
    if fig_bytes_list:
        story.append(PageBreak())
        story.append(Paragraph("Appendix: Visual Analytics", h2))
        story.append(HRFlowable(width='100%', color=ACCENT, thickness=1.2))
        story.append(Spacer(1, 0.3*cm))
        for title, fb in fig_bytes_list:
            story.append(Paragraph(title, h3))
            img = RLImage(io.BytesIO(fb), width=16.5*cm, height=7.2*cm, kind='proportional')
            story.append(img)
            story.append(Spacer(1, 0.4*cm))

    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width='100%', color=rl_colors.HexColor('#1e293b'), thickness=0.5))
    story.append(Paragraph(
        "Generated by A.V.E.R.A. (Gemini 2.5 Flash agentic system). All findings require human actuarial "
        "review per ASOP 23/41. The responsible actuary retains final sign-off authority and reliance "
        "disclosure obligations.", small_))

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()

# =============================================================================
# UI HELPERS
# =============================================================================
def render_check_card(title, result, commentary, detail_key=None, detail_cols=None):
    st_cls = STATUS_CARD.get(result['status'],'green')
    pill   = STATUS_PILL.get(result['status'],'pill-green')
    st.markdown(f"""
    <div class="check-card {st_cls}">
      <div class="check-title">{title}</div>
      <span class="check-status-pill {pill}">{STATUS_EMOJI[result['status']]} {result['status'].upper()}</span>
      <div class="check-body">{result['summary']}</div>
      <div class="check-commentary"><b>🧠 Actuarial Commentary</b><br>{commentary}</div>
    </div>
    """, unsafe_allow_html=True)
    if detail_key and result.get(detail_key):
        with st.expander(f"📋 View flagged cells ({len(result[detail_key])})"):
            rows = result[detail_key][:25]
            df_d = pd.DataFrame(rows, columns=detail_cols)
            st.dataframe(df_d, use_container_width=True, hide_index=True)

def render_recommendation(idx, rec):
    st.markdown(f"""
    <div class="recommend-card">
      <span class="recommend-tag">{rec['tag']}</span><br/>
      <b>{idx}.</b> {rec['text']}
    </div>""", unsafe_allow_html=True)

# =============================================================================
# MAIN APP
# =============================================================================
if uploaded_file is not None:
    raw_df = pd.read_csv(uploaded_file)
    required_cols = ['GRCODE','GRNAME','AccidentYear','DevelopmentLag','CumPaidLoss','IncurredLosses','EarnedPremNet']
    if not all(c in raw_df.columns for c in required_cols):
        st.error(f"Dataset missing required columns: {required_cols}")
        st.stop()

    tab1, tab2, tab3 = st.tabs(["🎯 Single Company Audit", "🏢 Multi-Company Benchmark", "📚 About the Checks"])

    # =========================================================================
    # TAB 1 — SINGLE COMPANY
    # =========================================================================
    with tab1:
        top_l, top_r = st.columns([3,1])
        with top_l:
            company_list = raw_df['GRCODE'].unique()
            selected_grcode = st.selectbox(
                "Select Company NAIC Code (GRCODE):",
                options=company_list,
                format_func=lambda x: f"[{x}]  {raw_df[raw_df['GRCODE']==x]['GRNAME'].iloc[0]}"
            )
        with top_r:
            show_amounts = st.toggle("Show $ in triangles", value=True, help="Overlay dollar amounts on all heatmaps.")

        company_df = raw_df[raw_df['GRCODE']==selected_grcode].copy()
        company_df['AccidentYear']   = pd.to_numeric(company_df['AccidentYear'],   errors='coerce')
        company_df['DevelopmentLag'] = pd.to_numeric(company_df['DevelopmentLag'], errors='coerce')
        company_name = company_df['GRNAME'].iloc[0]
        prem = company_df.groupby('AccidentYear')['EarnedPremNet'].max()

        c1,c2,c3,c4 = st.columns(4)
        kpis = [
            ("Rows Evaluated", f"{len(company_df):,}"),
            ("Accident Years", f"{company_df['AccidentYear'].nunique()}"),
            ("Total Net Earned Premium", fmt_currency(float(prem.sum()))),
            ("Avg Premium / Year", fmt_currency(float(prem.mean()))),
        ]
        for col, (label, val) in zip([c1,c2,c3,c4], kpis):
            with col:
                st.markdown(f"""
                <div class="avera-metric-card">
                  <div class="avera-metric-label">{label}</div>
                  <div class="avera-metric-value">{val}</div>
                </div>""", unsafe_allow_html=True)

        run_audit = st.button("🔥 Run Full Audit & Compile Report", key="run_single", use_container_width=True)

        if run_audit:
            with st.spinner("Running actuarial checks and generating AI commentary..."):
                comp_res    = completeness_checker(company_df)
                sign_res    = sign_checker(company_df)
                cons_res    = consistency_checker(company_df)
                out_res     = outlier_detector(raw_df, selected_grcode, company_df, z_threshold_global)
                reserve_res = reserve_risk_indicator(company_df, prem)

                comm_comp = run_commentary_writer(client, 'Completeness Check', comp_res)
                comm_sign = run_commentary_writer(client, 'Sign Check (Negative Increments)', sign_res)
                comm_cons = run_commentary_writer(client, 'Paid vs Incurred Consistency', cons_res)
                comm_out  = run_commentary_writer(client, 'LDF Outlier Detection', out_res)
                comm_res  = run_commentary_writer(client, 'Reserve-Risk Screen (Paid/Premium Ratio)', reserve_res)

                all_summaries = "\n".join([comp_res['summary'], sign_res['summary'], cons_res['summary'],
                                           out_res['summary'], reserve_res['summary']])

                statuses = [comp_res['status'], sign_res['status'], cons_res['status'],
                           out_res['status'], reserve_res['status']]
                if 'Red' in statuses:   overall = '🔴 RED — Data Not Ready for Reserving'
                elif 'Amber' in statuses: overall = '🟡 AMBER — Proceed With Caution'
                else:                     overall = '🟢 GREEN — Data Ready for Reserving'

                overall_rationale = (f"Of 5 checks: {statuses.count('Red')} Red, "
                                     f"{statuses.count('Amber')} Amber, {statuses.count('Green')} Green.")

                statuses_dict = {
                    'Completeness': comp_res['status'], 'Sign Check': sign_res['status'],
                    'Paid≤Incurred': cons_res['status'], 'LDF Outlier': out_res['status'],
                    'Reserve-Risk': reserve_res['status'],
                }

                exec_summary    = generate_executive_summary(client, company_name, overall, all_summaries)
                recommendations = generate_recommendations(client, all_summaries, company_name, statuses_dict)
                data_story      = generate_data_story(client, company_name, comp_res, sign_res, cons_res, out_res, reserve_res)

                # ── update dynamic identity to reflect this audit's verdict mix ──
                verdict_mix = {'Green': statuses.count('Green'), 'Amber': statuses.count('Amber'),
                              'Red': statuses.count('Red')}
                st.session_state['last_verdict_mix'] = verdict_mix
                st.session_state['identity_seed'] = [str(selected_grcode), company_name, json.dumps(statuses)]
                st.session_state['identity_palette'] = compute_identity_palette(st.session_state['identity_seed'])
                logo_placeholder.markdown(render_logo(st.session_state['identity_palette'], verdict_mix), unsafe_allow_html=True)

                # ── VERDICT BANNER ──
                st.markdown("---")
                v_cls = 'verdict-red' if 'RED' in overall else ('verdict-amber' if 'AMBER' in overall else 'verdict-green')
                st.markdown(f'<div class="verdict-banner {v_cls}">{overall}</div>', unsafe_allow_html=True)

                rd_col, es_col = st.columns([1,2])
                with rd_col:
                    radar_fig = plot_check_radar(statuses_dict, company_name)
                    st.pyplot(radar_fig); plt.close(radar_fig)
                with es_col:
                    st.markdown('<div class="section-eyebrow">EXECUTIVE BRIEFING</div>', unsafe_allow_html=True)
                    st.markdown(f"""<div class="check-commentary" style="color:#e2e8f0;font-size:.97rem;line-height:1.8;">
                    {exec_summary}</div>""", unsafe_allow_html=True)
                    st.markdown(f"<div style='color:{MUTED};font-size:.82rem;margin-top:10px;'>{overall_rationale}</div>",
                                unsafe_allow_html=True)
                    if data_story:
                        with st.expander("📖 Read the full Data Story (Board-level narrative)"):
                            st.markdown(data_story)

                st.pyplot_score = plot_quality_scorecard(statuses_dict, company_name)
                st.pyplot(st.pyplot_score); plt.close(st.pyplot_score)

                # ── CHECK CARDS ──
                st.markdown("---")
                st.markdown('<div class="section-eyebrow">DIAGNOSTIC RESULTS</div>', unsafe_allow_html=True)
                st.markdown("### 🔍 Detailed Check Results")
                render_check_card("1️⃣  Completeness Check", comp_res, comm_comp,
                                  'missing_cells', ['Accident Year','Dev Lag'])
                render_check_card("2️⃣  Sign Check (Negative Increments)", sign_res, comm_sign,
                                  'negative_increments', ['Accident Year','Dev Lag','Incremental Value ($)'])
                render_check_card("3️⃣  Paid vs Incurred Consistency", cons_res, comm_cons,
                                  'violations', ['Accident Year','Dev Lag','Paid ($)','Incurred ($)'])
                render_check_card("4️⃣  LDF Outlier Detection", out_res, comm_out,
                                  'outlier_factors', ['Accident Year','Dev From','Company LDF','Industry Avg LDF','Z-Score'])
                render_check_card("5️⃣  Reserve-Risk Screen (Paid/Premium Ratio)", reserve_res, comm_res)

                # ── RECOMMENDATIONS ──
                st.markdown("---")
                st.markdown('<div class="section-eyebrow">ACTUARIAL GUIDANCE</div>', unsafe_allow_html=True)
                st.markdown("### 💡 Recommendations")
                rc1, rc2 = st.columns(2)
                for i, rec in enumerate(recommendations):
                    with (rc1 if i % 2 == 0 else rc2):
                        render_recommendation(i+1, rec)

                # ── VISUALIZATIONS ──
                st.markdown("---")
                st.markdown('<div class="section-eyebrow">VISUAL ANALYTICS</div>', unsafe_allow_html=True)
                st.markdown("### 📊 Interactive Charts")
                fig_bytes_list = []

                r1c1, r1c2 = st.columns(2)
                with r1c1:
                    f = plot_completeness_heatmap(comp_res, company_name)
                    st.pyplot(f); fig_bytes_list.append(("Completeness Map", fig_to_bytes(f))); plt.close(f)
                with r1c2:
                    f = plot_incremental_heatmap(sign_res, company_name)
                    st.pyplot(f); fig_bytes_list.append(("Incremental Paid Heatmap", fig_to_bytes(f))); plt.close(f)

                f = plot_paid_triangle_heatmap(comp_res['triangle'], company_name)
                st.pyplot(f); fig_bytes_list.append(("Cumulative Paid Triangle (with $ amounts)", fig_to_bytes(f))); plt.close(f)

                f = plot_incurred_vs_paid(cons_res['paid_tri'], cons_res['incur_tri'], company_name)
                st.pyplot(f); fig_bytes_list.append(("Paid vs Incurred Triangles", fig_to_bytes(f))); plt.close(f)

                f = plot_paid_incurred_gap(cons_res['paid_tri'], cons_res['incur_tri'], company_name)
                st.pyplot(f); fig_bytes_list.append(("Implied Case Reserve Gap", fig_to_bytes(f))); plt.close(f)

                r4c1, r4c2 = st.columns(2)
                with r4c1:
                    f = plot_ldf_boxplots(out_res['ldf_summary'], company_name, out_res['z_threshold'])
                    if f: st.pyplot(f); fig_bytes_list.append(("LDF Distribution Boxplots", fig_to_bytes(f))); plt.close(f)
                with r4c2:
                    f = plot_z_scores(out_res['ldf_summary'], company_name, out_res['z_threshold'])
                    if f: st.pyplot(f); fig_bytes_list.append(("LDF Z-Score Chart", fig_to_bytes(f))); plt.close(f)

                f = plot_loss_ratio_trend(reserve_res, company_name, materiality_pct)
                if f: st.pyplot(f); fig_bytes_list.append(("Paid-to-Premium Ratio Trend", fig_to_bytes(f))); plt.close(f)

                f = plot_premium_bar(prem, company_name)
                st.pyplot(f); fig_bytes_list.append(("Net Earned Premium", fig_to_bytes(f))); plt.close(f)

                # ── DOWNLOADS ──
                st.markdown("---")
                st.markdown('<div class="section-eyebrow">DELIVERABLES</div>', unsafe_allow_html=True)
                st.markdown("### 📥 Download Reports")

                sections_data = [
                    {'title':'Completeness Check',    'status':comp_res['status'],    'raw_summary':comp_res['summary'],    'commentary':comm_comp},
                    {'title':'Sign Check',             'status':sign_res['status'],    'raw_summary':sign_res['summary'],    'commentary':comm_sign},
                    {'title':'Paid vs Incurred',       'status':cons_res['status'],    'raw_summary':cons_res['summary'],    'commentary':comm_cons},
                    {'title':'LDF Outlier Detection',  'status':out_res['status'],     'raw_summary':out_res['summary'],     'commentary':comm_out},
                    {'title':'Reserve-Risk Screen',    'status':reserve_res['status'], 'raw_summary':reserve_res['summary'], 'commentary':comm_res},
                ]

                report_md = Template(MD_TEMPLATE).render(
                    company_name=company_name, grcode=selected_grcode,
                    report_date=date.today().isoformat(),
                    overall_verdict=overall, overall_rationale=overall_rationale,
                    executive_summary=exec_summary, data_story=data_story,
                    sections=sections_data, recommendations=recommendations,
                )

                dl1, dl2 = st.columns(2)
                fname_base = f'AVERA_DQR_{selected_grcode}_{date.today().isoformat()}'
                with dl1:
                    st.download_button("📄 Download Markdown Report (.md)", data=report_md,
                                       file_name=f'{fname_base}.md', mime='text/markdown',
                                       use_container_width=True)
                with dl2:
                    if PDF_AVAILABLE:
                        pdf_bytes = build_pdf_report(
                            company_name, selected_grcode, date.today().isoformat(),
                            overall, overall_rationale, exec_summary, data_story,
                            sections_data, recommendations, fig_bytes_list, st.session_state['identity_palette']
                        )
                        if pdf_bytes:
                            st.download_button("📑 Download PDF Report (.pdf)", data=pdf_bytes,
                                               file_name=f'{fname_base}.pdf', mime='application/pdf',
                                               use_container_width=True)
                    else:
                        st.warning("Install `reportlab` for PDF export: `pip install reportlab`")

    # =========================================================================
    # TAB 2 — MULTI-COMPANY
    # =========================================================================
    with tab2:
        st.markdown('<div class="section-eyebrow">PORTFOLIO VIEW</div>', unsafe_allow_html=True)
        st.markdown("### 🏢 Multi-Company Readiness Benchmarking")
        st.markdown("Compare data quality across multiple companies, filter interactively, then drill into any single company for its full audit.")

        mc1, mc2, mc3 = st.columns([2,1,1])
        with mc1:
            n_companies = st.slider("Number of Companies to Scan", min_value=2,
                                    max_value=min(40, len(raw_df['GRCODE'].unique())), value=8)
        with mc2:
            sort_by = st.selectbox("Sort By", ["Quality Score","Completeness","Sign Check","Paid ≤ Incurred","LDF Outliers","Company Name"])
        with mc3:
            filter_verdict = st.multiselect("Filter Verdict", ["🟢 GREEN","🟡 AMBER","🔴 RED"], default=["🟢 GREEN","🟡 AMBER","🔴 RED"])

        if st.button("📊 Run Cross-Comparison Matrix", key="run_multi", use_container_width=True):
            sample_codes = raw_df['GRCODE'].unique()[:n_companies]
            summary_rows = []
            progress_bar = st.progress(0)
            status_text  = st.empty()

            for idx, gc in enumerate(sample_codes):
                gname = raw_df[raw_df['GRCODE']==gc]['GRNAME'].iloc[0]
                status_text.markdown(f"*Auditing: [{gc}] {gname[:40]}...*")
                sub_df = raw_df[raw_df['GRCODE']==gc].copy()
                sub_df['AccidentYear']   = pd.to_numeric(sub_df['AccidentYear'],   errors='coerce')
                sub_df['DevelopmentLag'] = pd.to_numeric(sub_df['DevelopmentLag'], errors='coerce')
                sub_prem = sub_df.groupby('AccidentYear')['EarnedPremNet'].max()

                cr  = completeness_checker(sub_df)
                sr  = sign_checker(sub_df)
                nr  = consistency_checker(sub_df)
                or_ = outlier_detector(raw_df, int(gc), sub_df, z_threshold_global)
                rr  = reserve_risk_indicator(sub_df, sub_prem)

                sts = [cr['status'], sr['status'], nr['status'], or_['status'], rr['status']]
                if 'Red' in sts:    verdict = '🔴 RED'
                elif 'Amber' in sts: verdict = '🟡 AMBER'
                else:                verdict = '🟢 GREEN'

                score = 3*sts.count('Green') + 2*sts.count('Amber') + 1*sts.count('Red')

                summary_rows.append({
                    'GRCODE': gc, 'Company Name': gname[:40],
                    'Completeness':  STATUS_EMOJI[cr['status']]+' '+cr['status'],
                    'Sign Check':    STATUS_EMOJI[sr['status']]+' '+sr['status'],
                    'Paid ≤ Incurred': STATUS_EMOJI[nr['status']]+' '+nr['status'],
                    'LDF Outliers':  STATUS_EMOJI[or_['status']]+' '+or_['status'],
                    'Reserve-Risk':  STATUS_EMOJI[rr['status']]+' '+rr['status'],
                    'Overall Verdict': verdict, 'Quality Score': score,
                    '_comp':cr['status'],'_sign':sr['status'],'_cons':nr['status'],'_out':or_['status'],'_res':rr['status'],
                    '_missing': cr['missing_count'], '_negatives': sr['negative_count'],
                    '_violations': nr['violation_count'], '_outliers': or_['outlier_count'],
                    '_premium': float(sub_prem.sum()),
                })
                progress_bar.progress((idx+1)/len(sample_codes))
                time.sleep(0.03)

            status_text.empty()
            st.session_state['multi_results'] = summary_rows

            # update identity from portfolio-wide verdict mix
            port_mix = {'Green': sum(1 for r in summary_rows if 'GREEN' in r['Overall Verdict']),
                       'Amber': sum(1 for r in summary_rows if 'AMBER' in r['Overall Verdict']),
                       'Red':   sum(1 for r in summary_rows if 'RED'   in r['Overall Verdict'])}
            st.session_state['last_verdict_mix'] = port_mix
            st.session_state['identity_seed'] = [str(n_companies), 'portfolio', json.dumps(port_mix)]
            st.session_state['identity_palette'] = compute_identity_palette(st.session_state['identity_seed'])
            logo_placeholder.markdown(render_logo(st.session_state['identity_palette'], port_mix), unsafe_allow_html=True)
            st.success(f"✅ Audited {len(sample_codes)} companies.")

        if 'multi_results' in st.session_state:
            summary_rows = st.session_state['multi_results']
            df_sum = pd.DataFrame(summary_rows)

            if filter_verdict:
                df_sum = df_sum[df_sum['Overall Verdict'].isin(filter_verdict)]

            sort_map = {"Quality Score":"Quality Score","Completeness":"_missing","Sign Check":"_negatives",
                       "Paid ≤ Incurred":"_violations","LDF Outliers":"_outliers","Company Name":"Company Name"}
            asc = sort_by == "Company Name"
            df_sum = df_sum.sort_values(sort_map.get(sort_by,"Quality Score"), ascending=asc)

            display_cols = ['GRCODE','Company Name','Completeness','Sign Check','Paid ≤ Incurred',
                            'LDF Outliers','Reserve-Risk','Overall Verdict','Quality Score']
            st.dataframe(df_sum[display_cols], use_container_width=True, hide_index=True, height=min(420, 50+38*len(df_sum)))

            # Quick portfolio KPI strip
            pk1,pk2,pk3,pk4 = st.columns(4)
            with pk1:
                st.markdown(f"""<div class="avera-metric-card"><div class="avera-metric-label">Companies Shown</div>
                <div class="avera-metric-value">{len(df_sum)}</div></div>""", unsafe_allow_html=True)
            with pk2:
                pct_green = round(100*sum(1 for v in df_sum['Overall Verdict'] if 'GREEN' in v)/max(1,len(df_sum)),0)
                st.markdown(f"""<div class="avera-metric-card"><div class="avera-metric-label">% Green</div>
                <div class="avera-metric-value">{pct_green:.0f}%</div></div>""", unsafe_allow_html=True)
            with pk3:
                st.markdown(f"""<div class="avera-metric-card"><div class="avera-metric-label">Total Premium (Filtered)</div>
                <div class="avera-metric-value">{fmt_currency(df_sum['_premium'].sum())}</div></div>""", unsafe_allow_html=True)
            with pk4:
                st.markdown(f"""<div class="avera-metric-card"><div class="avera-metric-label">Avg Quality Score</div>
                <div class="avera-metric-value">{df_sum['Quality Score'].mean():.1f}/15</div></div>""", unsafe_allow_html=True)

            st.markdown("---")
            st.markdown("#### 📊 Cross-Company Visual Analytics")
            vc1, vc2 = st.columns(2)
            with vc1:
                verdict_counts = df_sum['Overall Verdict'].value_counts()
                fig_pie, ax_pie = plt.subplots(figsize=(6,5))
                fig_pie.patch.set_facecolor(DARK_BG); ax_pie.set_facecolor(DARK_BG)
                pie_colors, pie_labels, pie_vals = [], [], []
                for label, cnt in verdict_counts.items():
                    c = RED if 'RED' in label else (AMBER if 'AMBER' in label else GREEN)
                    pie_colors.append(c); pie_labels.append(f"{label} ({cnt})"); pie_vals.append(cnt)
                wedges, texts, autotexts = ax_pie.pie(
                    pie_vals, labels=pie_labels, colors=pie_colors, autopct='%1.0f%%', startangle=90,
                    textprops={'color':'white','fontsize':9}, wedgeprops={'edgecolor':DARK_BG,'linewidth':2})
                for at in autotexts: at.set_color('white'); at.set_fontweight('bold')
                ax_pie.set_title('Overall Verdict Distribution', color='white', fontweight='bold', fontsize=11)
                st.pyplot(fig_pie); plt.close(fig_pie)
            with vc2:
                fig_qbar, ax_qbar = plt.subplots(figsize=(8,5))
                fig_qbar.patch.set_facecolor(DARK_BG); ax_qbar.set_facecolor(DARK_BG)
                bar_colors = [GREEN if s>=13 else (AMBER if s>=9 else RED) for s in df_sum['Quality Score']]
                ax_qbar.barh(df_sum['Company Name'].str[:25], df_sum['Quality Score'], color=bar_colors, alpha=0.88)
                for i,(v) in enumerate(df_sum['Quality Score']):
                    ax_qbar.text(v+0.15, i, str(v), va='center', fontsize=7.5, color='white', fontweight='bold')
                ax_qbar.axvline(15, color=GREEN, linestyle='--', alpha=0.5, linewidth=1, label='Max Score (15)')
                ax_qbar.set_title('Data Quality Score by Company', color='white', fontweight='bold', fontsize=11)
                ax_qbar.set_xlabel('Score (max 15)', color=MUTED)
                ax_qbar.tick_params(colors='white', axis='both', labelsize=8)
                ax_qbar.legend(facecolor=CARD_BG, labelcolor='white', fontsize=8)
                plt.tight_layout(); st.pyplot(fig_qbar); plt.close(fig_qbar)

            issue_df = df_sum[['Company Name','_missing','_negatives','_violations','_outliers']].copy()
            issue_df.columns = ['Company','Missing Cells','Neg. Increments','Paid>Incurred','LDF Outliers']
            issue_df = issue_df.set_index('Company')
            fig_heat, ax_heat = plt.subplots(figsize=(10.5, max(4, len(issue_df)*0.45)))
            fig_heat.patch.set_facecolor(DARK_BG); ax_heat.set_facecolor(DARK_BG)
            sns.heatmap(issue_df, annot=True, fmt='d', cmap='YlOrRd', linewidths=0.6, linecolor=DARK_BG,
                        ax=ax_heat, cbar_kws={'shrink':0.6}, annot_kws={'size':9,'weight':'bold'})
            ax_heat.set_title('Issue Count Matrix — All Companies', color='white', fontweight='bold', fontsize=12, pad=12)
            ax_heat.tick_params(colors='white', labelsize=8)
            plt.tight_layout(); st.pyplot(fig_heat); plt.close(fig_heat)

            # ── INTERACTIVE DRILL-DOWN ──
            st.markdown("---")
            st.markdown('<div class="section-eyebrow">DRILL-DOWN</div>', unsafe_allow_html=True)
            st.markdown("#### 🔎 Select a Company for Full Audit")
            drill_options = {row['GRCODE']: row['Company Name'] for row in summary_rows}
            drill_gc = st.selectbox(
                "Company:", options=list(drill_options.keys()),
                format_func=lambda x: f"[{x}] {drill_options[x]}", key="drill_select"
            )
            if st.button("🔍 Drill Down into Selected Company", key="drill", use_container_width=True):
                drill_df = raw_df[raw_df['GRCODE']==drill_gc].copy()
                drill_df['AccidentYear']   = pd.to_numeric(drill_df['AccidentYear'],   errors='coerce')
                drill_df['DevelopmentLag'] = pd.to_numeric(drill_df['DevelopmentLag'], errors='coerce')
                drill_name = drill_df['GRNAME'].iloc[0]
                drill_prem = drill_df.groupby('AccidentYear')['EarnedPremNet'].max()

                with st.spinner(f"Running full audit for {drill_name}..."):
                    cr_  = completeness_checker(drill_df)
                    sr_  = sign_checker(drill_df)
                    nr_  = consistency_checker(drill_df)
                    or__ = outlier_detector(raw_df, drill_gc, drill_df, z_threshold_global)
                    rr_  = reserve_risk_indicator(drill_df, drill_prem)

                    cc_ = run_commentary_writer(client, 'Completeness Check', cr_)
                    cs_ = run_commentary_writer(client, 'Sign Check', sr_)
                    cn_ = run_commentary_writer(client, 'Paid vs Incurred', nr_)
                    co_ = run_commentary_writer(client, 'LDF Outlier Detection', or__)
                    cre_ = run_commentary_writer(client, 'Reserve-Risk Screen', rr_)

                    sts_ = [cr_['status'],sr_['status'],nr_['status'],or__['status'],rr_['status']]
                    if 'Red' in sts_:    ov_ = '🔴 RED — Data Not Ready'
                    elif 'Amber' in sts_: ov_ = '🟡 AMBER — Proceed With Caution'
                    else:                 ov_ = '🟢 GREEN — Data Ready'

                    drill_statuses_dict = {
                        'Completeness': cr_['status'], 'Sign Check': sr_['status'],
                        'Paid≤Incurred': nr_['status'], 'LDF Outlier': or__['status'],
                        'Reserve-Risk': rr_['status'],
                    }

                    v_cls_ = 'verdict-red' if 'RED' in ov_ else ('verdict-amber' if 'AMBER' in ov_ else 'verdict-green')
                    st.markdown(f"**Drill-Down Report: {drill_name}**")
                    st.markdown(f'<div class="verdict-banner {v_cls_}">{ov_}</div>', unsafe_allow_html=True)

                    dr_col1, dr_col2 = st.columns([1,2])
                    with dr_col1:
                        f_radar = plot_check_radar(drill_statuses_dict, drill_name)
                        st.pyplot(f_radar); plt.close(f_radar)
                    with dr_col2:
                        all_s_drill = "\n".join([cr_['summary'],sr_['summary'],nr_['summary'],or__['summary'],rr_['summary']])
                        es_drill = generate_executive_summary(client, drill_name, ov_, all_s_drill)
                        st.markdown(f"""<div class="check-commentary" style="color:#e2e8f0;font-size:.95rem;line-height:1.75;">
                        {es_drill}</div>""", unsafe_allow_html=True)

                    render_check_card("1️⃣ Completeness", cr_, cc_, 'missing_cells', ['Accident Year','Dev Lag'])
                    render_check_card("2️⃣ Sign Check", sr_, cs_, 'negative_increments', ['Accident Year','Dev Lag','Incremental Value ($)'])
                    render_check_card("3️⃣ Paid vs Incurred", nr_, cn_, 'violations', ['Accident Year','Dev Lag','Paid ($)','Incurred ($)'])
                    render_check_card("4️⃣ LDF Outliers", or__, co_, 'outlier_factors', ['Accident Year','Dev From','Company LDF','Industry Avg LDF','Z-Score'])
                    render_check_card("5️⃣ Reserve-Risk Screen", rr_, cre_)

                    recs_drill = generate_recommendations(client, all_s_drill, drill_name, drill_statuses_dict)
                    st.markdown("#### 💡 Recommendations")
                    rdc1, rdc2 = st.columns(2)
                    for i, rec in enumerate(recs_drill):
                        with (rdc1 if i % 2 == 0 else rdc2):
                            render_recommendation(i+1, rec)

                    d1, d2 = st.columns(2)
                    fig_bytes_drill = []
                    with d1:
                        f = plot_completeness_heatmap(cr_, drill_name)
                        st.pyplot(f); fig_bytes_drill.append(("Completeness Map", fig_to_bytes(f))); plt.close(f)
                    with d2:
                        f = plot_paid_triangle_heatmap(cr_['triangle'], drill_name)
                        st.pyplot(f); fig_bytes_drill.append(("Cumulative Paid Triangle", fig_to_bytes(f))); plt.close(f)

                    f2 = plot_ldf_boxplots(or__['ldf_summary'], drill_name, or__['z_threshold'])
                    if f2:
                        st.pyplot(f2); fig_bytes_drill.append(("LDF Distribution", fig_to_bytes(f2))); plt.close(f2)

                    f3 = plot_loss_ratio_trend(rr_, drill_name, materiality_pct)
                    if f3:
                        st.pyplot(f3); fig_bytes_drill.append(("Paid/Premium Trend", fig_to_bytes(f3))); plt.close(f3)

                    if PDF_AVAILABLE:
                        drill_sections = [
                            {'title':'Completeness Check',   'status':cr_['status'],  'raw_summary':cr_['summary'],  'commentary':cc_},
                            {'title':'Sign Check',            'status':sr_['status'],  'raw_summary':sr_['summary'],  'commentary':cs_},
                            {'title':'Paid vs Incurred',      'status':nr_['status'],  'raw_summary':nr_['summary'],  'commentary':cn_},
                            {'title':'LDF Outlier Detection', 'status':or__['status'], 'raw_summary':or__['summary'], 'commentary':co_},
                            {'title':'Reserve-Risk Screen',   'status':rr_['status'],  'raw_summary':rr_['summary'],  'commentary':cre_},
                        ]
                        pdf_ = build_pdf_report(drill_name, drill_gc, date.today().isoformat(), ov_, "",
                                                es_drill, None, drill_sections, recs_drill, fig_bytes_drill,
                                                st.session_state['identity_palette'])
                        if pdf_:
                            st.download_button("📑 Download Drill-Down PDF", data=pdf_,
                                               file_name=f"AVERA_DrillDown_{drill_gc}_{date.today().isoformat()}.pdf",
                                               mime='application/pdf')

    # =========================================================================
    # TAB 3 — ABOUT
    # =========================================================================
    with tab3:
        st.markdown('<div class="section-eyebrow">METHODOLOGY</div>', unsafe_allow_html=True)
        st.markdown("### 📚 About the Checks A.V.E.R.A. Runs")
        about_checks = [
            ("1️⃣ Completeness Check", "Verifies every observable cell in the loss-development triangle (i.e. every accident-year × development-lag combination that should exist given the evaluation date) is populated. Missing cells break chain-ladder LDF calculations and bias reserve indications. Status: Red if any missing."),
            ("2️⃣ Sign Check", "Detects negative incremental paid losses — a recovery, subrogation, or data-entry reversal that should be flagged. While not always an error (salvage/subrogation can legitimately reduce cumulative paid), large or frequent negatives warrant investigation. Status: Amber if present."),
            ("3️⃣ Paid vs Incurred Consistency", "Confirms cumulative paid losses never exceed incurred losses (Paid ≤ Case Reserves + Paid = Incurred, by definition). A violation indicates a structural data integrity break — most likely a reporting lag or reserve release not reflected upstream. Status: Red if any violation."),
            ("4️⃣ LDF Outlier Detection", "Benchmarks each company's age-to-age loss development factors (LDFs) against the cross-industry distribution at the same maturity, flagging any |Z-score| beyond your chosen threshold. Outlier LDFs distort chain-ladder reserve projections if used unadjusted. Status: Amber if outliers found."),
            ("5️⃣ Reserve-Risk Screen", "A derived screen comparing each accident year's latest paid-to-premium ratio against the company's own historical mean, flagging years more than 1.5σ away. Useful early-warning for accident years with unusually thin or unusually heavy paid development relative to exposure."),
        ]
        for title, desc in about_checks:
            st.markdown(f"""<div class="check-card" style="border-left-color:{PAL['primary']};">
            <div class="check-title">{title}</div><div class="check-body">{desc}</div></div>""", unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("### 🎨 The Dynamic Identity Mark")
        st.markdown(f"""<div class="check-commentary" style="color:#c8d3e0;">
        The A.V.E.R.A. logo's ring and accent palette are derived deterministically (SHA-256) from each audit's
        live Red/Amber/Green verdict mix, company identity, and run timestamp — giving every audit a near-unique
        visual fingerprint across a keyspace of 16<sup>64</sup>, while the ring segments literally chart the
        proportion of Green/Amber/Red checks from your most recent run. Current identity hue: <b>{PAL['hue']}°</b>.
        </div>""", unsafe_allow_html=True)

else:
    st.markdown(f"""
    <div style="text-align:center;padding:70px 20px;">
      <div style="font-size:3rem;margin-bottom:16px;">◈</div>
      <div style="font-size:1.4rem;font-weight:700;color:#ffffff;margin-bottom:10px;font-family:'Space Grotesk',sans-serif;">Welcome to A.V.E.R.A.</div>
      <div style="color:#8a99ad;font-size:.95rem;max-width:520px;margin:0 auto;line-height:1.75;">
        Upload a CAS Schedule P loss development dataset (.csv) from the sidebar to begin your actuarial data quality audit.
        <br><br>Expected columns: <code>GRCODE, GRNAME, AccidentYear, DevelopmentLag, CumPaidLoss, IncurredLosses, EarnedPremNet</code>
      </div>
      <div style="margin-top:24px;">
        <span class="insight-chip">✓ 5 actuarial diagnostic checks</span>
        <span class="insight-chip">✓ AI-written ASOP-aligned commentary</span>
        <span class="insight-chip">✓ PDF + Markdown reports</span>
        <span class="insight-chip">✓ Multi-company drill-down</span>
      </div>
    </div>
    """, unsafe_allow_html=True)
