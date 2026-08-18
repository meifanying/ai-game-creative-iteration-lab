"""Small, CSS-only system hand-off between the Core and Streamlit modules."""

from __future__ import annotations

import streamlit as st


MODULES = {
    "generate": ("01", "广告生成", "CREATIVE SIGNAL / BUILDING"),
    "compare": ("02", "效果对比", "PERFORMANCE DATA / SCANNING"),
    "optimize": ("03", "下一版优化", "ITERATION MODEL / RECOMPOSING"),
}


def render_module_transition(route: str) -> None:
    """Let the destination workbench build itself after the route has changed."""
    if st.session_state.get("system_transition") != route:
        return
    number, title, signal = MODULES[route]
    accent = "#86dce3" if route == "compare" else "#d8ff3e"
    st.markdown(
        f'''<style>
        .module-boot{{position:fixed;inset:0;z-index:99999;pointer-events:none;background:radial-gradient(circle at 50% 48%,rgba(12,16,15,.60),rgba(3,4,5,.98) 68%);animation:bootOut .92s cubic-bezier(.16,1,.3,1) forwards;}}
        .module-boot:before{{content:"";position:absolute;left:-8%;right:-8%;top:0;height:2px;background:linear-gradient(90deg,transparent,{accent},transparent);box-shadow:0 0 14px {accent};animation:scan .62s cubic-bezier(.4,0,.2,1) both;}}
        .module-boot:after{{content:"";position:absolute;inset:0;background:repeating-linear-gradient(0deg,transparent 0 15px,rgba(255,255,255,.016) 16px 17px);opacity:.42}}
        .boot-copy{{display:none}}
        @keyframes scan{{0%{{transform:translateY(-4px);opacity:0}}10%{{opacity:.75}}82%{{opacity:.65}}100%{{transform:translateY(100vh);opacity:0}}}}
        @keyframes bootOut{{0%,61%{{opacity:1}}100%{{opacity:0;visibility:hidden}}}}
        div[data-testid="stAppViewContainer"] h1{{opacity:0!important;clip-path:inset(0 100% 0 0);filter:blur(7px);transform:translateY(8px);animation:systemTitle .34s .30s cubic-bezier(.16,1,.3,1) forwards!important}}
        div[data-testid="stAppViewContainer"] div[data-testid="stForm"],div[data-testid="stAppViewContainer"] div[data-testid="stMetric"],div[data-testid="stAppViewContainer"] div[data-testid="stDataFrame"],div[data-testid="stAppViewContainer"] div[data-testid="stTabs"]{{opacity:0;clip-path:inset(0 100% 0 0);filter:blur(4px);animation:systemPanel .38s .48s cubic-bezier(.16,1,.3,1) forwards;box-shadow:inset 2px 0 0 {accent}}}
        div[data-testid="stForm"] [data-baseweb]{{opacity:0;clip-path:inset(0 100% 0 0);animation:systemField .24s .66s ease-out forwards}}div[data-testid="stForm"] .stFormSubmitButton{{opacity:0;clip-path:inset(0 100% 0 0);animation:systemField .22s .80s ease-out forwards}}
        @keyframes systemTitle{{to{{opacity:1;clip-path:inset(0);filter:none;transform:none}}}}@keyframes systemPanel{{to{{opacity:1;clip-path:inset(0);filter:none;box-shadow:none}}}}@keyframes systemField{{to{{opacity:1;clip-path:inset(0)}}}}
        </style><div class="module-boot"></div>''',
        unsafe_allow_html=True,
    )
    st.session_state.pop("system_transition", None)
    st.session_state["page_state"] = "active"


def render_core_return() -> None:
    """Brief reverse data-collapse used when the in-product nav returns home."""
    st.markdown('''<style>.core-return{position:fixed;inset:0;z-index:99999;pointer-events:none;background:#050607;
    animation:returnOut .72s cubic-bezier(.16,1,.3,1) forwards}.core-return:after{content:"";position:absolute;left:50%;top:42%;width:7px;height:7px;border-radius:50%;background:#d8ff3e;box-shadow:0 0 30px #d8ff3e,0 0 120px rgba(216,255,62,.45);animation:returnCore .62s ease-in both}@keyframes returnCore{from{transform:scale(36);opacity:0}to{transform:scale(1);opacity:1}}@keyframes returnOut{0%,55%{opacity:1}100%{opacity:0;visibility:hidden}}</style><div class="core-return"></div>''',unsafe_allow_html=True)
