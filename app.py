from __future__ import annotations

from html import escape
import logging
import sys
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from utils.analytics import analyze_performance, calculate_metrics, demo_performance, empty_performance, validate_performance
from utils.creative_generator import default_brief, generate_creatives
from utils.particle_home import render_particle_home
from utils.module_transition import render_core_return, render_module_transition
from utils.storage import (
    load_next_ab_test,
    load_performance,
    load_project,
    save_next_ab_test,
    save_performance,
    save_project,
)


LOGGER = logging.getLogger("game_ad_workbench")


def _configure_utf8_streams() -> None:
    """Keep multilingual diagnostics safe on Windows consoles using GBK by default."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, OSError):
            # Streamlit may provide a proxy stream that cannot be reconfigured.
            # Application rendering remains Unicode-safe; diagnostics avoid raw
            # multilingual payloads in that case.
            pass


_configure_utf8_streams()


STATUS_TO_CN = {
    "Idea": "想法阶段",
    "Producing": "制作中",
    "Ready": "制作完成",
    "Testing": "测试中",
    "Finished": "已结束",
}
CN_TO_STATUS = {value: key for key, value in STATUS_TO_CN.items()}

MARKET_OPTIONS = ["全球", "北美", "中国大陆", "中国香港", "中国澳门", "中国台湾", "日本", "韩国", "东南亚", "东南亚整体", "新加坡", "马来西亚", "泰国", "越南", "菲律宾", "印度尼西亚", "柬埔寨", "缅甸", "印度", "巴基斯坦", "美国", "加拿大", "欧洲", "西欧", "北欧", "英国", "法国", "德国", "意大利", "西班牙", "葡萄牙", "荷兰", "比利时", "瑞士", "奥地利", "波兰", "捷克", "瑞典", "挪威", "芬兰", "丹麦", "拉丁美洲", "巴西", "墨西哥", "阿根廷", "智利", "哥伦比亚", "秘鲁", "中东", "沙特阿拉伯", "阿联酋", "卡塔尔", "科威特", "土耳其", "以色列", "澳大利亚", "新西兰"]
PLATFORM_OPTIONS = ["TikTok", "Instagram", "Instagram Reels", "Facebook", "X / Twitter", "Reddit", "Snapchat", "Pinterest", "Discord", "YouTube", "YouTube Shorts", "Twitch", "抖音", "Bilibili", "快手", "小红书", "微博", "微信视频号", "Meta Ads", "Google Ads", "Google App Campaigns / UAC", "AppLovin", "Unity Ads", "ironSource", "Mintegral", "Liftoff", "Moloco", "App Store", "Google Play", "官网", "线下大屏"]


def version_label(creative_id: str) -> str:
    return creative_id.replace("Creative ", "") + "版"


def humanize_versions(text: str) -> str:
    for letter in "ABCD":
        text = text.replace(f"Creative {letter}", f"{letter}版")
    return text


def display_game_title(name: str) -> str:
    """Render a game name consistently, whether or not the Brief includes 《》."""
    cleaned = str(name or "未命名项目").strip().strip("《》").strip()
    return f"《{cleaned or '未命名项目'}》"


BRIEF_WIDGET_KEYS = {
    "game_name": "brief_game_name",
    "genre": "brief_genre",
    "genre_detail": "brief_genre_detail",
    "game_description": "brief_game_description",
    "core_selling_point": "brief_selling_point",
    "core_character": "brief_character",
    "gameplay": "brief_gameplay",
    "world_theme": "brief_world_theme",
    "target_audience": "brief_target_audience",
    "art_direction": "brief_art_direction",
    "ad_goal": "brief_ad_goal",
    "market": "brief_market",
    "platform": "brief_platform",
    "duration": "brief_duration",
    "aspect_ratio": "brief_aspect_ratio",
}


def sync_brief_widgets(brief: dict, force: bool = False) -> None:
    defaults = default_brief()
    for field, widget_key in BRIEF_WIDGET_KEYS.items():
        if force or widget_key not in st.session_state:
            st.session_state[widget_key] = brief.get(field, defaults.get(field, ""))


def render_animated_metrics(report: dict | None, creative_count: int, completed_count: int) -> None:
    """Render the dashboard KPI cards with a restrained count-up animation."""
    if report:
        cards = [
            ("参与测试版本", float(creative_count), "int", "A / B / C 三个版本", "当前进入 A / B / C 测试的素材版本数量"),
            ("已完成分析", float(completed_count), "int", "A / B / C 三个版本", "已录入有效投放数据并完成分析的版本数量"),
            ("综合最佳", version_label(report["overall_id"]), "text", "兼顾点击、安装与成本", "综合比较点击率、安装转化率和拉新成本"),
            ("CTR（点击率）", report["best_ctr"]["value"] * 100, "percent", version_label(report["best_ctr"]["creative_id"]), "每 100 次广告曝光中，有多少次产生点击"),
            ("CVR（安装转化率）", report["best_cvr"]["value"] * 100, "percent", version_label(report["best_cvr"]["creative_id"]), "点击广告后，有多少用户完成游戏安装"),
            ("CPI（单个新增用户成本）", report["best_cpi"]["value"], "currency", version_label(report["best_cpi"]["creative_id"]), "获得一个新增安装用户平均需要花费多少钱"),
        ]
    else:
        cards = [
            ("参与测试版本", float(creative_count), "int", "A / B / C 三个版本", "当前进入 A / B / C 测试的素材版本数量"),
            ("正在测试", float(completed_count), "int", "个版本", "状态为“测试中”的广告版本数量"),
            ("综合最佳", "待录入", "text", "需要完整投放数据", "综合比较点击率、安装转化率和拉新成本"),
            ("CTR（点击率）", "—", "text", "等待数据", "每 100 次广告曝光中，有多少次产生点击"),
            ("CVR（安装转化率）", "—", "text", "等待数据", "点击广告后，有多少用户完成游戏安装"),
            ("CPI（单个新增用户成本）", "—", "text", "等待数据", "获得一个新增安装用户平均需要花费多少钱"),
        ]

    def metric_note(label: str, note: str) -> str:
        if report and label == "综合最佳":
            return '<span class="iteration-badge">推荐进入下一轮迭代</span><span class="metric-note-copy">兼顾点击、安装与成本</span>'
        return escape(note)

    card_html = "".join(
        f'''<div class="metric-card" title="{escape(help_text)}">
              <div class="metric-label">{escape(label)} <span class="info">i</span></div>
              <div class="metric-value" data-kind="{kind}" data-value="{escape(str(value))}">{escape(str(value))}</div>
              <div class="metric-note">{metric_note(label, note)}</div>
            </div>'''
        for label, value, kind, note, help_text in cards
    )
    components.html(
        f"""
        <!doctype html><html><head><style>
        *{{box-sizing:border-box}} html,body{{margin:0;background:transparent;color:#f7f7f8;
        font-family:Inter,"PingFang SC","Microsoft YaHei",sans-serif}}
        .grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:2px}}
        .metric-card{{min-height:128px;padding:20px 22px;border-radius:1px;background:#111315;
        border:1px solid rgba(255,255,255,.09);box-shadow:none;position:relative;overflow:hidden;
        opacity:0;transform:translateY(10px);animation:rise .42s cubic-bezier(.2,.8,.2,1) forwards;
        transition:transform .28s ease,background .28s ease,box-shadow .28s ease}}
        .metric-card:nth-child(2){{animation-delay:.05s}}.metric-card:nth-child(3){{animation-delay:.1s}}
        .metric-card:nth-child(4){{animation-delay:.15s}}.metric-card:nth-child(5){{animation-delay:.2s}}
        .metric-card:nth-child(6){{animation-delay:.25s}}
        .metric-card:before{{content:"";position:absolute;left:0;top:0;width:3px;height:100%;background:#d8ff3e;transform:scaleY(0);transform-origin:top;transition:transform .25s ease}}
        .metric-card:hover{{transform:translateX(3px);background:#171a1c;box-shadow:none}}.metric-card:hover:before{{transform:scaleY(1)}}
        .metric-label{{font-size:12px;color:#92929d;display:flex;align-items:center;gap:7px}}
        .info{{width:15px;height:15px;border:1px solid #5f5f6c;border-radius:1px;display:inline-flex;
        align-items:center;justify-content:center;font:10px serif;color:#8b8b98}}
        .metric-value{{font-size:30px;font-weight:650;letter-spacing:-.04em;margin-top:15px;line-height:1}}
        .metric-note{{font-size:12px;color:#6f6f7b;margin-top:12px}}.iteration-badge{{display:inline-block;color:#d8ff3e;border:1px solid rgba(216,255,62,.42);padding:2px 5px;margin-right:7px;font-size:10px;line-height:1.1}}.metric-note-copy{{color:#6f6f7b}}
        @keyframes rise{{to{{opacity:1;transform:translateY(0)}}}}
        @media(max-width:760px){{.grid{{grid-template-columns:repeat(2,1fr)}}.metric-card{{min-height:118px}}}}
        @media(prefers-reduced-motion:reduce){{*{{animation:none!important;transition:none!important;opacity:1!important;transform:none!important}}}}
        </style></head><body><div class="grid">{card_html}</div><script>
        const duration=480;
        document.querySelectorAll('.metric-value').forEach((el)=>{{
          const kind=el.dataset.kind; if(kind==='text') return;
          const target=parseFloat(el.dataset.value); const start=performance.now();
          const tick=(now)=>{{const p=Math.min((now-start)/duration,1);const eased=1-Math.pow(1-p,3);const v=target*eased;
            if(kind==='int') el.textContent=Math.round(v);
            if(kind==='percent') el.textContent=v.toFixed(2)+'%';
            if(kind==='currency') el.textContent='$'+v.toFixed(2);
            if(p<1) requestAnimationFrame(tick);
          }}; requestAnimationFrame(tick);
        }});
        </script></body></html>
        """,
        height=282,
        scrolling=False,
    )


def render_brief_generation_sequence(game_name: str) -> None:
    """A lightweight visual explanation of Brief → Core → A/B/C.

    This is presentation-only: the existing local generator, validation and
    persistence flow remain the single source of truth.
    """
    safe_name = escape(game_name)
    components.html(
        f"""
        <!doctype html><html lang="zh-CN"><head><style>
        *{{box-sizing:border-box}}html,body{{margin:0;background:transparent;color:#f4f5f5;
          font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}}
        .sequence{{height:164px;position:relative;overflow:hidden;background:#0e1011;
          border:1px solid rgba(255,255,255,.1)}}
        canvas{{position:absolute;inset:0;width:100%;height:100%;opacity:.78}}
        .brief,.core,.variant{{position:absolute;z-index:2}}
        .brief{{left:22px;top:57px;width:130px;color:#a8adb2;font-size:11px;line-height:1.45;
          animation:briefOut 1.45s cubic-bezier(.2,.8,.2,1) forwards}}
        .brief b{{display:block;color:#f5f6f6;font-size:13px;font-weight:620;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
        .brief small,.core small{{display:block;color:#656c71;font:600 9px/1.4 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.12em}}
        .core{{left:50%;top:50%;width:68px;height:68px;transform:translate(-50%,-50%);display:grid;place-items:center;
          clip-path:polygon(50% 0,94% 25%,100% 75%,50% 100%,0 75%,6% 25%);background:linear-gradient(145deg,#3b4243,#121617 52%,#252c2b);
          animation:coreForm .55s .24s both cubic-bezier(.16,1,.3,1)}}
        .core:before{{content:"";position:absolute;inset:14px;background:radial-gradient(circle,#d8ff3e 0,rgba(216,255,62,.22) 32%,transparent 65%);animation:pulse .72s .52s infinite alternate}}
        .core small{{position:relative;color:#eff1ee;font-size:8px;text-align:center;letter-spacing:.08em}}
        .rail{{position:absolute;left:130px;right:130px;top:50%;height:1px;background:rgba(255,255,255,.08);z-index:1}}
        .rail:after{{content:"";position:absolute;width:30%;height:1px;background:#d8ff3e;left:0;animation:flow 1.25s .22s cubic-bezier(.2,.8,.2,1) forwards}}
        .variant{{right:18px;width:78px;padding-left:10px;border-left:1px solid rgba(216,255,62,.65);color:#eef0ed;
          font:650 10px/1.25 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.06em;opacity:0;transform:translateX(-10px);
          animation:variantIn .32s cubic-bezier(.16,1,.3,1) forwards}}
        .variant span{{display:block;margin-top:3px;color:#7e8589;font:400 9px/1.3 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;letter-spacing:0}}
        .a{{top:26px;animation-delay:.72s}}.b{{top:70px;animation-delay:.89s}}.c{{top:114px;animation-delay:1.06s}}
        .stage{{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);z-index:3;color:#879096;
          font:600 9px/1 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.12em;white-space:nowrap}}
        .stage i{{display:inline-block;width:5px;height:5px;background:#d8ff3e;margin-right:7px;vertical-align:1px;animation:blink .55s infinite alternate}}
        @keyframes briefOut{{0%,38%{{opacity:1;transform:none}}100%{{opacity:.2;transform:translateX(26px)}}}}
        @keyframes coreForm{{from{{opacity:0;transform:translate(-50%,-50%) scale(.45) rotate(-20deg)}}to{{opacity:1;transform:translate(-50%,-50%) scale(1) rotate(0)}}}}
        @keyframes pulse{{to{{filter:brightness(1.5);transform:scale(1.14)}}}}@keyframes flow{{to{{width:100%}}}}
        @keyframes variantIn{{to{{opacity:1;transform:translateX(0)}}}}@keyframes blink{{to{{opacity:.28}}}}
        @media(max-width:620px){{.brief{{left:12px;width:94px}}.brief b{{font-size:11px}}.rail{{left:92px;right:90px}}.variant{{right:7px;width:67px;font-size:9px}}}}
        @media(prefers-reduced-motion:reduce){{*,*:before,*:after{{animation:none!important}}.variant{{opacity:1;transform:none}}}}
        </style></head><body><div class="sequence"><canvas id="particles"></canvas><div class="rail"></div>
        <div class="brief"><small>INPUT / BRIEF</small><b>{safe_name}</b>游戏信息正在解析</div>
        <div class="core"><small>AI<br>CORE</small></div>
        <div class="variant a">A<span>创意方向</span></div><div class="variant b">B<span>创意方向</span></div><div class="variant c">C<span>创意方向</span></div>
        <div class="stage" id="stage"><i></i>ANALYZING GAME</div></div>
        <script>
        const stage=document.querySelector('#stage');setTimeout(()=>stage.innerHTML='<i></i>FINDING CREATIVE ANGLES',470);setTimeout(()=>stage.innerHTML='<i></i>GENERATING TEST VARIANTS',860);
        const c=document.querySelector('#particles'),x=c.getContext('2d');let w,h,dpr,ps=[];
        function resize(){{const r=c.getBoundingClientRect();dpr=Math.min(devicePixelRatio||1,1.5);w=r.width;h=r.height;c.width=w*dpr;c.height=h*dpr;x.setTransform(dpr,0,0,dpr,0,0);ps=Array.from({{length:58}},()=>({{x:Math.random()*w,y:Math.random()*h,v:(Math.random()*.3+.15),a:Math.random()*.35+.08}}));}}
        function draw(t){{x.clearRect(0,0,w,h);ps.forEach((p,i)=>{{let target=i%3===0?w*.5:i%3===1?w*.79:w*.82;p.x+=(target-p.x)*.0028;p.y+=Math.sin(t*.001+p.x)*.08;p.x+=p.v;x.fillStyle=`rgba(216,255,62,${{p.a}})`;x.fillRect(p.x%w,p.y, i%5?1.1:2.6, i%5?1.1:1);}});requestAnimationFrame(draw)}}
        resize();addEventListener('resize',resize,{{passive:true}});requestAnimationFrame(draw);
        </script></body></html>
        """,
        height=164,
        scrolling=False,
    )


st.set_page_config(
    page_title="AI Game Creative Iteration Lab",
    page_icon="GA",
    layout="wide",
    initial_sidebar_state="auto",
)

st.markdown(
    """
    <style>
    :root { --bg:#0b0b0e; --surface:#151518; --surface-2:#1a1a1f; --text:#f7f7f8;
            --muted:#92929d; --faint:#686874; --accent:#9c8cff; --accent-2:#68d8ff; }
    html { scroll-behavior:smooth; }
    .stApp { color:var(--text); font-family:Inter,"PingFang SC","Microsoft YaHei",sans-serif;
             background:radial-gradient(900px 500px at 72% -8%,rgba(125,105,255,.10),transparent 58%),var(--bg); }
    [data-testid="stSidebar"] { background:rgba(14,14,17,.94); border-right:1px solid rgba(255,255,255,.045);
                                 backdrop-filter:blur(18px); }
    [data-testid="stSidebar"] .block-container { padding-top:1.5rem; }
    .block-container { max-width:1240px; padding-top:3rem; padding-bottom:6rem;
                       animation:pageEnter .42s cubic-bezier(.2,.8,.2,1) both; }
    h1,h2,h3,h4 { letter-spacing:-.025em!important; font-weight:600!important; }
    h1 { font-size:clamp(2rem,4vw,3.35rem)!important; line-height:1.12!important; }
    h3 { margin-top:2.4rem!important; }
    p,li { line-height:1.72; }
    hr { border-color:rgba(255,255,255,.055)!important; margin:2.6rem 0!important; }
    .eyebrow { display:inline-flex;align-items:center;color:#b7acff;background:rgba(156,140,255,.10);
               border:1px solid rgba(156,140,255,.16);border-radius:999px;padding:6px 10px;
               font-size:.68rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase; }
    .subtitle { color:var(--muted); margin-top:-.45rem; font-size:1.02rem; }
    .panel-note { background:rgba(255,255,255,.035);border:0;border-radius:18px;padding:1rem 1.1rem;
                  color:#aaaab4;box-shadow:inset 0 0 0 1px rgba(255,255,255,.045); }
    .page-purpose { color:#b4b4be;margin:.7rem 0 2rem;padding:0;background:none;border:0;font-size:.95rem; }
    .page-purpose strong { color:#e7e7ec; }
    .hero-shell { position:relative;overflow:hidden;background:linear-gradient(145deg,#17171c,#121216);
                  border-radius:32px;padding:42px 44px 30px;box-shadow:0 28px 80px rgba(0,0,0,.28),
                  inset 0 0 0 1px rgba(255,255,255,.055);margin-bottom:2.5rem; }
    .hero-shell:after { content:"";position:absolute;width:420px;height:420px;right:-140px;top:-230px;
                        background:radial-gradient(circle,rgba(130,112,255,.22),transparent 67%);pointer-events:none; }
    .hero-kicker { color:#aaa0ff;font-size:.7rem;font-weight:700;letter-spacing:.13em;text-transform:uppercase; }
    .hero-title { max-width:850px;font-size:clamp(2.1rem,4.4vw,3.55rem);line-height:1.12;letter-spacing:-.05em;
                  font-weight:620;margin:14px 0;color:#fafafe; }
    .hero-subtitle { color:#9898a4;max-width:720px;font-size:1rem;line-height:1.7; }
    .process-strip { display:flex;align-items:center;gap:8px;margin:32px 0 0;padding-top:24px;
                     border-top:1px solid rgba(255,255,255,.06);position:relative;z-index:1; }
    .process-item { flex:1;min-width:0;background:transparent;border:0;padding:0;transition:transform .28s ease; }
    .process-item:hover { transform:translateY(-2px); }
    .process-item .step { color:#777784;font-size:.62rem;font-weight:700;letter-spacing:.08em; }
    .process-item .label { color:#e8e8ed;font-size:.78rem;font-weight:550;margin-top:7px;line-height:1.35; }
    .process-item .meta { color:#686875;font-size:.66rem;margin-top:3px; }
    .process-arrow { display:flex;align-items:center;color:#44444e;font-size:.95rem; }
    .conclusion-card,.hero-card,.ai-card,.hook-card,.shot-card,.risk-card { background:var(--surface);
                       border:1px solid rgba(255,255,255,.045);border-radius:24px;
                       box-shadow:0 16px 48px rgba(0,0,0,.16);transition:transform .28s ease,
                       background .28s ease,box-shadow .28s ease; }
    .conclusion-card:hover,.hero-card:hover,.ai-card:hover,.hook-card:hover,.shot-card:hover,.risk-card:hover {
                       transform:translateY(-3px);background:#19191e;box-shadow:0 24px 58px rgba(0,0,0,.24); }
    .conclusion-card { padding:1.35rem 1.45rem;min-height:150px;opacity:0;transform:translateY(12px);
                       animation:cardRise .42s cubic-bezier(.2,.8,.2,1) forwards; }
    [data-testid="column"]:nth-child(2) .conclusion-card { animation-delay:.07s; }
    [data-testid="column"]:nth-child(3) .conclusion-card { animation-delay:.14s; }
    .conclusion-card .answer { color:#f5f5f7;font-size:1.08rem;font-weight:620;line-height:1.45; }
    .conclusion-card .proof { color:#858590;font-size:.8rem;margin-top:14px;line-height:1.55; }
    .hero-card { padding:1.5rem 1.6rem;min-height:176px; }
    .hero-card h3 { margin:.55rem 0 .7rem!important; }
    .creative-hero { display:flex;justify-content:space-between;gap:24px;align-items:flex-start;
                     background:linear-gradient(145deg,#1a1a20,#141418);border-radius:28px;padding:28px 30px;
                     box-shadow:inset 0 0 0 1px rgba(255,255,255,.055),0 18px 50px rgba(0,0,0,.18); }
    .creative-hero .version { color:#a99eff;font-size:.7rem;font-weight:700;letter-spacing:.12em; }
    .creative-hero h2 { margin:8px 0!important;font-size:1.75rem!important; }
    .creative-hero p { color:#888894;margin:0; }
    .cta-chip { background:rgba(156,140,255,.11);border:1px solid rgba(156,140,255,.18);color:#d1caff;
                border-radius:16px;padding:12px 15px;text-align:right;white-space:nowrap; }
    .cta-chip small { display:block;color:#817b9e;font-size:.62rem;text-transform:uppercase;letter-spacing:.1em; }
    .ai-card { padding:22px 24px;margin:14px 0; }
    .ai-card .card-label,.hook-card .card-label { color:#8f82ff;font-size:.66rem;font-weight:700;letter-spacing:.1em; }
    .ai-card .card-copy { color:#e6e6ea;font-size:1.02rem;margin-top:10px;line-height:1.65; }
    .hook-grid { display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:14px 0; }
    .hook-card { padding:22px 24px; }
    .hook-card .time { font-size:1.45rem;font-weight:620;margin:8px 0;color:#f5f5f7; }
    .hook-card p { color:#aaaab4;margin:0;font-size:.9rem; }
    .reason-bar { color:#aba6c8;background:rgba(156,140,255,.065);border-radius:18px;padding:15px 18px;margin:12px 0 30px; }
    .shot-grid { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:14px 0 20px; }
    .shot-card { padding:20px 22px;min-height:180px; }
    .shot-top { display:flex;align-items:center;justify-content:space-between;gap:12px; }
    .shot-time { color:#b7adff;font-size:.72rem;font-weight:650; }
    .shot-id { color:#60606b;font-size:.68rem; }
    .shot-card h4 { margin:12px 0 8px!important;font-size:1rem!important;color:#efeff2; }
    .shot-card p { color:#9999a4;font-size:.82rem;margin:0;line-height:1.6; }
    .shot-meta { color:#686874;font-size:.72rem;margin-top:12px;line-height:1.55; }
    .risk-card { padding:22px 24px;min-height:200px;color:#a6a6b0; }
    .risk-card h4 { margin:0 0 12px!important;color:#eeeeF2; }
    .risk-card li { margin-bottom:6px;font-size:.84rem; }
    .generation-trace { display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 20px; }
    .sequence-heading { margin:24px 0 10px;color:#cfd5d1;font-size:.88rem;font-weight:600;
                         border-left:2px solid var(--accent);padding-left:12px; }
    .gen-step { opacity:.35;transform:translateY(6px);background:#17171b;border-radius:999px;padding:9px 13px;
                color:#a7a7b2;font-size:.73rem;animation:genStep .42s ease forwards; }
    .gen-step:nth-child(2){animation-delay:.12s}.gen-step:nth-child(3){animation-delay:.24s}.gen-step:nth-child(4){animation-delay:.36s}
    .gen-step:before { content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:#9c8cff;margin-right:7px;
                       box-shadow:0 0 12px rgba(156,140,255,.55); }
    .workflow-grid { display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:1.4rem 0; }
    .workflow-step { background:var(--surface);border:1px solid rgba(255,255,255,.04);border-radius:22px;padding:22px;
                     min-height:132px;opacity:0;transform:translateY(12px);animation:cardRise .42s ease forwards;
                     transition:transform .28s ease,background .28s ease; }
    .workflow-step:nth-child(2){animation-delay:.04s}.workflow-step:nth-child(3){animation-delay:.08s}
    .workflow-step:nth-child(4){animation-delay:.12s}.workflow-step:nth-child(5){animation-delay:.16s}
    .workflow-step:nth-child(6){animation-delay:.20s}.workflow-step:nth-child(7){animation-delay:.24s}
    .workflow-step:nth-child(8){animation-delay:.28s}.workflow-step:nth-child(9){animation-delay:.32s}
    .workflow-step:nth-child(10){animation-delay:.36s}.workflow-step:nth-child(11){animation-delay:.40s}
    .workflow-step:hover { transform:translateY(-4px);background:#1a1a1f; }
    .workflow-step .num { color:#9588ff;font-size:.65rem;font-weight:700;letter-spacing:.1em; }
    .workflow-step .name { color:#f3f3f5;font-size:.98rem;font-weight:600;margin-top:18px; }
    .workflow-step .output { color:#777782;font-size:.74rem;margin-top:8px;line-height:1.45; }
    div[data-testid="stForm"] { background:rgba(21,21,24,.72);border:1px solid rgba(255,255,255,.045)!important;
                                border-radius:28px;padding:26px 28px;box-shadow:0 20px 60px rgba(0,0,0,.16); }
    div[data-baseweb="input"]>div,div[data-baseweb="textarea"]>div,div[data-baseweb="select"]>div {
                                border-radius:14px!important;border-color:rgba(255,255,255,.07)!important;background:#111114!important; }
    div[data-testid="stExpander"] { border:1px solid rgba(255,255,255,.045)!important;background:var(--surface)!important;
                                    border-radius:18px!important;overflow:hidden;margin-bottom:10px;transition:transform .25s ease; }
    div[data-testid="stExpander"]:hover { transform:translateY(-1px); }
    div[data-testid="stDataFrame"] { border-radius:18px;overflow:hidden;border:1px solid rgba(255,255,255,.045); }
    div[data-testid="stMetric"] { background:var(--surface);border:0;border-radius:20px;padding:1.15rem 1.2rem;
                                  box-shadow:inset 0 0 0 1px rgba(255,255,255,.045);transition:transform .28s ease; }
    div[data-testid="stMetric"]:hover { transform:translateY(-2px); }
    div[data-testid="stMetricLabel"] { color:var(--muted); }
    .stButton>button,.stFormSubmitButton>button { border-radius:14px!important;border:1px solid rgba(255,255,255,.07)!important;
                       min-height:44px;transition:transform .22s ease,box-shadow .22s ease,background .22s ease!important; }
    .stButton>button:hover,.stFormSubmitButton>button:hover { transform:translateY(-1px);box-shadow:0 10px 28px rgba(0,0,0,.2); }
    button[kind="primary"] { background:linear-gradient(135deg,#8f7fff,#6e61df)!important;color:white!important;border:0!important; }
    div[data-testid="stTabs"] [data-baseweb="tab-list"] { gap:6px;background:#121216;padding:6px;border-radius:18px; }
    div[data-testid="stTabs"] button[role="tab"] { border-radius:13px;padding:10px 18px;border:0; }
    div[data-testid="stTabs"] button[aria-selected="true"] { background:#222228;color:#f5f5f7; }
    div[data-testid="stAlert"] { border-radius:18px;border:0;background:rgba(156,140,255,.07); }
    [data-testid="stAppDeployButton"] { display:none; }
    @keyframes pageEnter { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:translateY(0)} }
    @keyframes cardRise { to{opacity:1;transform:translateY(0)} }
    @keyframes genStep { to{opacity:1;transform:translateY(0)} }
    @media (max-width: 900px) {
      .block-container { padding-top:1.7rem; }
      .hero-shell { padding:30px 26px 24px;border-radius:25px; }
      .workflow-grid,.shot-grid { grid-template-columns:repeat(2,1fr); }
      .process-strip { display:grid; grid-template-columns:repeat(2,1fr); }
      .process-arrow { display:none; }
    }
    @media (max-width: 620px) {
      .hook-grid,.shot-grid,.workflow-grid { grid-template-columns:1fr; }
      .creative-hero { flex-direction:column; }
      .cta-chip { text-align:left; }
      .process-strip { grid-template-columns:1fr 1fr; }
    }
    @media (prefers-reduced-motion: reduce) { *,*:before,*:after { animation:none!important;transition:none!important;scroll-behavior:auto!important; } }

    /* Industrial game-UI layer: original visual system, no third-party brand assets. */
    :root { --bg:#08090a; --surface:#111315; --surface-2:#17191c; --text:#f2f3f4;
            --muted:#90959b; --faint:#5d6268; --accent:#d8ff3e; --accent-2:#ffffff; }
    .stApp { background-color:var(--bg);background-image:
             linear-gradient(rgba(255,255,255,.018) 1px,transparent 1px),
             linear-gradient(90deg,rgba(255,255,255,.018) 1px,transparent 1px);
             background-size:64px 64px; }
    [data-testid="stSidebar"] { background:rgba(8,9,10,.97);border-right:1px solid rgba(255,255,255,.09); }
    .eyebrow { color:#0a0b0c;background:var(--accent);border:0;border-radius:0;padding:5px 9px;
               clip-path:polygon(0 0,calc(100% - 7px) 0,100% 7px,100% 100%,0 100%); }
    .page-purpose { border-left:2px solid var(--accent);padding:.1rem 0 .1rem 14px;color:#9b9fa5; }
    .home-hero { position:relative;overflow:hidden;background:#0d0f10;border:1px solid rgba(255,255,255,.12);
                 min-height:390px;padding:44px 46px 34px;margin-bottom:28px;
                 clip-path:polygon(0 0,calc(100% - 24px) 0,100% 24px,100% 100%,24px 100%,0 calc(100% - 24px)); }
    .home-hero:before { content:"AD_CREATIVE / ITERATION";position:absolute;right:30px;top:24px;color:#4b5055;
                        font-size:10px;letter-spacing:.18em; }
    .home-hero:after { content:"";position:absolute;right:0;bottom:0;width:34%;height:4px;background:var(--accent); }
    .home-index { color:var(--accent);font-size:11px;font-weight:700;letter-spacing:.18em; }
    .home-title { max-width:790px;margin:28px 0 18px;color:#f7f8f8;font-size:clamp(2.4rem,5.3vw,4.7rem);
                  font-weight:700;line-height:1.04;letter-spacing:-.055em; }
    .home-subtitle { color:#8c9197;max-width:680px;font-size:1rem;line-height:1.7; }
    .core-flow { display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:rgba(255,255,255,.12);
                 border:1px solid rgba(255,255,255,.12);margin-top:44px;position:relative;z-index:1; }
    .core-flow-item { position:relative;background:#101214;padding:17px 18px;min-height:88px;
                      transition:background .24s ease,transform .24s ease; }
    .core-flow-item:hover { background:#181b1e;transform:translateY(-2px); }
    .core-flow-item .n { color:var(--accent);font:700 10px/1 monospace;letter-spacing:.1em; }
    .core-flow-item .t { color:#eceeef;font-size:.85rem;font-weight:600;margin-top:12px;line-height:1.35; }
    .core-flow-item:not(:last-child):after { content:"→";position:absolute;right:-8px;top:35px;z-index:2;
                                             color:var(--accent);font-size:12px; }
    .project-strip { display:flex;justify-content:space-between;gap:20px;align-items:flex-end;border-bottom:1px solid rgba(255,255,255,.12);
                     padding:18px 0 14px;margin:16px 0 26px; }
    .project-strip .id { color:#5f646a;font:10px monospace;letter-spacing:.12em; }
    .project-strip .name { font-size:1.4rem;font-weight:650;margin-top:5px; }
    .project-strip .meta { color:#7c8187;font-size:.78rem;text-align:right; }
    .signal-grid { display:grid;grid-template-columns:1.35fr .65fr;gap:12px; }
    .signal-stack { display:grid;grid-template-rows:1fr 1fr;gap:12px; }
    .signal-panel { background:var(--surface);border:1px solid rgba(255,255,255,.08);padding:26px 28px;position:relative;
                    min-height:150px;transition:transform .26s ease,background .26s ease;overflow:hidden; }
    .signal-panel:hover { transform:translateX(3px);background:#15181a; }
    .signal-panel:before { content:"";position:absolute;left:0;top:0;width:3px;height:100%;background:var(--accent);transform:scaleY(0);
                           transform-origin:top;transition:transform .26s ease; }
    .signal-panel:hover:before { transform:scaleY(1); }
    .signal-panel.main { min-height:312px;display:flex;flex-direction:column;justify-content:flex-end;
                         clip-path:polygon(0 0,calc(100% - 20px) 0,100% 20px,100% 100%,0 100%); }
    .signal-label { color:#676c72;font:700 10px monospace;letter-spacing:.14em; }
    .signal-title { color:#f2f3f4;font-size:clamp(1.25rem,2.3vw,2rem);font-weight:650;line-height:1.3;margin-top:13px; }
    .signal-copy { color:#858a90;font-size:.82rem;line-height:1.6;margin-top:10px; }
    .conclusion-card,.hero-card,.ai-card,.hook-card,.shot-card,.risk-card,.workflow-step,
    div[data-testid="stMetric"],div[data-testid="stForm"],div[data-testid="stExpander"] {
      border-radius:2px!important;background:var(--surface)!important;border-color:rgba(255,255,255,.08)!important;
      box-shadow:none!important; }
    .creative-hero { border-radius:0;background:#101214;border-left:4px solid var(--accent);
                     clip-path:polygon(0 0,calc(100% - 18px) 0,100% 18px,100% 100%,0 100%); }
    .creative-hero .version,.ai-card .card-label,.hook-card .card-label,.workflow-step .num,.shot-time { color:var(--accent); }
    .cta-chip { background:var(--accent);border:0;color:#08090a;border-radius:0;clip-path:polygon(0 0,calc(100% - 10px) 0,100% 10px,100% 100%,0 100%); }
    .cta-chip small { color:#414a22; }
    .reason-bar { border-radius:0;background:rgba(216,255,62,.055);border-left:2px solid var(--accent); }
    .shot-card { border-top:1px solid rgba(255,255,255,.14)!important; }
    .shot-card:hover,.ai-card:hover,.hook-card:hover,.risk-card:hover { transform:translateX(3px);background:#16191b!important; }
    .gen-step { border-radius:0;background:#131517;border:1px solid rgba(255,255,255,.08); }
    .gen-step:before { background:var(--accent);box-shadow:0 0 10px rgba(216,255,62,.45); }
    .workflow-step { border-top:1px solid rgba(255,255,255,.16)!important; }
    div[data-baseweb="input"]>div,div[data-baseweb="textarea"]>div,div[data-baseweb="select"]>div,
    .stButton>button,.stFormSubmitButton>button,div[data-testid="stTabs"] [data-baseweb="tab-list"],
    div[data-testid="stTabs"] button[role="tab"],div[data-testid="stAlert"] { border-radius:1px!important; }
    button[kind="primary"] { background:var(--accent)!important;color:#08090a!important;font-weight:700!important; }
    div[data-testid="stTabs"] button[aria-selected="true"] { background:#f0f1f2;color:#090a0b; }
    @keyframes pageEnter { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
    @keyframes cardRise { from{opacity:0;transform:translateX(-9px)} to{opacity:1;transform:translateX(0)} }
    @media(max-width:900px) { .core-flow{grid-template-columns:repeat(2,1fr)}.signal-grid{grid-template-columns:1fr}.signal-panel.main{min-height:240px} }
    @media(max-width:620px) { .home-hero{padding:34px 24px 26px;min-height:auto}.core-flow{grid-template-columns:1fr}.project-strip{align-items:flex-start;flex-direction:column}.project-strip .meta{text-align:left} }

    /* AI Core landing system — original geometry, no third-party assets. */
    body, .stApp { font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei","Noto Sans SC",system-ui,sans-serif; }
    [data-testid="stSidebar"], [data-testid="collapsedControl"] { display:none!important; }
    .block-container { max-width:1280px;padding-top:24px; }
    .core-home { min-height:calc(100vh - 54px);display:grid;place-items:center;position:relative;overflow:hidden; }
    .core-home:before { content:"";position:absolute;inset:8% 4%;pointer-events:none;opacity:.22;
      background:linear-gradient(90deg,transparent 49.9%,rgba(255,255,255,.12) 50%,transparent 50.1%),
                 linear-gradient(transparent 49.9%,rgba(255,255,255,.08) 50%,transparent 50.1%); }
    .core-home:after { content:"CORE / 0001";position:absolute;left:22px;top:20px;color:#555b61;
      font:500 10px/1.2 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.18em; }
    .core-stage { width:min(950px,96vw);height:620px;position:relative;display:grid;place-items:center;isolation:isolate; }
    .core-orbit { position:absolute;left:50%;top:46%;width:274px;height:274px;transform:translate(-50%,-50%);
      border:1px solid rgba(255,255,255,.07);border-radius:50%;transition:width .55s cubic-bezier(.16,1,.3,1),height .55s cubic-bezier(.16,1,.3,1),opacity .4s; }
    .core-orbit:before,.core-orbit:after { content:"";position:absolute;inset:30px;border:1px dashed rgba(216,255,62,.08);border-radius:50%; }
    .core-orbit:after { inset:78px;border-style:solid;border-color:rgba(255,255,255,.07); }
    .ai-core { position:absolute;left:50%;top:46%;width:154px;height:178px;transform:translate(-50%,-50%);
      display:grid;place-items:center;z-index:3;filter:drop-shadow(0 24px 55px rgba(0,0,0,.6));
      animation:coreBreathe 4.2s ease-in-out infinite;transition:filter .45s ease,transform .45s cubic-bezier(.16,1,.3,1); }
    .ai-core:before { content:"";position:absolute;inset:0;background:linear-gradient(145deg,#303438 0%,#0e1012 45%,#1b1f20 100%);
      clip-path:polygon(50% 0,92% 24%,100% 72%,50% 100%,0 72%,8% 24%);border:1px solid rgba(255,255,255,.15); }
    .ai-core:after { content:"";position:absolute;inset:18px;background:radial-gradient(circle at 50% 42%,rgba(216,255,62,.85),rgba(216,255,62,.18) 18%,#111416 52%);
      clip-path:polygon(50% 0,92% 24%,100% 72%,50% 100%,0 72%,8% 24%);opacity:.74;transition:opacity .4s ease,filter .4s ease; }
    .core-mark { position:relative;z-index:2;text-align:center;color:#f4f5f5;font:600 10px/1.4 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.2em; }
    .core-mark b { display:block;color:var(--accent);font-size:22px;letter-spacing:.04em;margin-bottom:4px; }
    .core-stage:hover .ai-core { filter:drop-shadow(0 0 34px rgba(216,255,62,.22));transform:translate(-50%,-50%) scale(1.035); }
    .core-stage:hover .ai-core:after { opacity:1;filter:brightness(1.18); }
    .core-stage:hover .core-orbit { width:520px;height:520px;opacity:.7; }
    .core-line { position:absolute;left:50%;top:46%;height:1px;width:0;background:linear-gradient(90deg,rgba(216,255,62,.78),rgba(216,255,62,.08));
      transform-origin:left;z-index:1;transition:width .34s cubic-bezier(.16,1,.3,1); }
    .core-line.l1 { transform:rotate(202deg); }.core-line.l2 { transform:rotate(-22deg); }.core-line.l3 { transform:rotate(90deg); }
    .core-stage:hover .core-line { width:270px;transition-delay:.08s; }
    .core-node { position:absolute;z-index:4;width:200px;color:#7c8288;text-decoration:none!important;opacity:0;pointer-events:none;
      transform:translateY(8px);transition:opacity .22s ease,transform .32s cubic-bezier(.16,1,.3,1),color .2s ease,filter .2s ease; }
    .core-node.n1 { left:6%;top:22%;transition-delay:.28s; }.core-node.n2 { right:5%;top:22%;transition-delay:.38s; }.core-node.n3 { left:calc(50% - 100px);bottom:2%;text-align:center;transition-delay:.48s; }
    .core-stage:hover .core-node { opacity:1;pointer-events:auto;transform:translateY(0); }
    .node-dot { display:inline-block;width:11px;height:11px;background:#272b2e;border:1px solid #6d7479;transform:rotate(45deg);
      transition:background .2s,box-shadow .2s,transform .2s; }
    .node-id { margin-top:14px;color:#eef0f0;font:650 12px/1.2 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.16em; }
    .node-cn { margin-top:7px;color:#e9ebeb;font-size:18px;font-weight:600;letter-spacing:0; }
    .node-en { color:#666c72;font:500 10px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.18em; }
    .node-help { max-height:0;overflow:hidden;opacity:0;margin-top:8px;color:#a8adb1;font-size:13px;line-height:1.5;transition:max-height .25s,opacity .25s; }
    .core-node:hover { color:#fff;transform:translateY(-3px)!important;filter:brightness(1.1); }
    .core-node:hover .node-dot { background:var(--accent);border-color:var(--accent);box-shadow:0 0 18px rgba(216,255,62,.42);transform:rotate(45deg) scale(1.18); }
    .core-node:hover .node-help { max-height:48px;opacity:1; }
    .core-stage:has(.core-node:hover) .core-node:not(:hover) { opacity:.28; }
    .core-copy { position:absolute;left:50%;bottom:77px;transform:translateX(-50%);width:min(660px,90vw);text-align:center;z-index:2;transition:opacity .25s; }
    .core-copy h1 { margin:0!important;font-size:clamp(32px,4vw,58px)!important;font-weight:680!important;letter-spacing:-.055em!important;line-height:1.08!important; }
    .core-copy p { margin:14px 0 0;color:#93989d;font-size:16px;line-height:1.6; }.core-copy small { display:block;margin-top:22px;color:#5f656a;font-size:12px; }
    .core-stage:hover .core-copy { opacity:.18; }
    .inner-nav { display:flex;align-items:center;gap:22px;margin:0 0 36px;padding:14px 0;border-bottom:1px solid rgba(255,255,255,.09); }
    .inner-nav a { color:#73797e!important;text-decoration:none!important;font:550 10px/1 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.12em;transition:color .2s; }
    .inner-nav a:hover,.inner-nav a.active { color:var(--accent)!important; }.inner-nav .brand { margin-right:auto;color:#f0f1f1!important; }.inner-nav .brand:hover { color:var(--accent)!important;cursor:pointer; }
    .inner-nav + div h1 { animation:moduleTitleIn .58s cubic-bezier(.16,1,.3,1) both; }
    div[data-testid="stForm"],div[data-testid="stDataFrame"],div[data-testid="stMetric"],div[data-testid="stTabs"] { animation:moduleBlockIn .62s cubic-bezier(.16,1,.3,1) both; }
    div[data-testid="stForm"] { animation-delay:.08s; } div[data-testid="stTabs"] { animation-delay:.18s; }
    div[data-baseweb="input"]>div,div[data-baseweb="textarea"]>div { transition:border-color .25s ease,box-shadow .25s ease,background .25s ease!important; }
    div[data-baseweb="input"]>div:focus-within,div[data-baseweb="textarea"]>div:focus-within { border-color:rgba(216,255,62,.6)!important;box-shadow:0 0 0 1px rgba(216,255,62,.18),inset 0 0 20px rgba(216,255,62,.025)!important; }
    @keyframes moduleTitleIn { from{opacity:0;filter:blur(10px);transform:translateY(18px)}to{opacity:1;filter:none;transform:none} }
    @keyframes moduleBlockIn { from{opacity:0;filter:blur(8px);transform:translateY(14px) scale(.975)}to{opacity:1;filter:none;transform:none} }
    .stFormSubmitButton button[data-testid="stBaseButton-primary"],button[data-testid="stBaseButton-primary"],button[data-testid="stBaseButton-primaryFormSubmit"] { background:var(--accent)!important;color:#08090a!important;border-color:var(--accent)!important;font-weight:750!important; }
    .stFormSubmitButton button[data-testid="stBaseButton-primary"]:hover,button[data-testid="stBaseButton-primary"]:hover,button[data-testid="stBaseButton-primaryFormSubmit"]:hover { background:#ecff8a!important;box-shadow:0 0 24px rgba(216,255,62,.18)!important; }
    div[data-testid="stRadio"] > div { gap:8px;flex-wrap:wrap; }
    div[data-testid="stRadio"] label { min-height:40px;padding:0 14px;border:1px solid rgba(255,255,255,.13);background:#111315;display:inline-flex;align-items:center; }
    @keyframes coreBreathe { 0%,100%{transform:translate(-50%,-50%) scale(1)} 50%{transform:translate(-50%,-51.5%) scale(1.025)} }
    @media(max-width:760px) { .core-stage{height:700px}.core-orbit{top:38%}.ai-core{top:38%}.core-line{display:none}.core-stage:hover .core-orbit{width:330px;height:330px}
       .core-node{opacity:1;pointer-events:auto;transform:none;width:150px}.core-node.n1{left:3%;top:61%}.core-node.n2{right:3%;top:61%}.core-node.n3{bottom:2%;left:calc(50% - 75px)}
        .core-copy{bottom:205px}.core-copy h1{font-size:30px!important}.core-copy small{display:none}.core-stage:hover .core-copy{opacity:1}.inner-nav{gap:10px;overflow-x:auto;margin-bottom:28px}.inner-nav a{white-space:nowrap;min-height:44px;display:inline-flex;align-items:center}
        div[data-testid="stTabs"] [data-baseweb="tab-list"]{overflow-x:auto;scroll-snap-type:x mandatory;padding:5px;scrollbar-width:none}
        div[data-testid="stTabs"] [data-baseweb="tab-list"]::-webkit-scrollbar{display:none}
        div[data-testid="stTabs"] button[role="tab"]{flex:0 0 auto;scroll-snap-align:start;padding:10px 14px} }

    /* Cloud-safe text contrast: BaseWeb widgets do not consistently inherit .stApp color. */
    :root { --text:#FFFFFF; --muted:#AEB8C4; --faint:#AEB8C4; }
    .stApp, .stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stCaptionContainer"] { color:#E8EDF3; }
    .stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp [data-testid="stHeading"] { color:#FFFFFF!important; }
    .stApp p,.stApp li,.stApp [data-testid="stCaptionContainer"],.stApp [data-testid="stWidgetLabel"] p { color:#E8EDF3; }
    .page-purpose,.subtitle,.hero-subtitle,.creative-hero p,.hook-card p,.shot-card p,.shot-meta,
    .risk-card,.conclusion-card .proof,.workflow-step .output,.signal-copy,.project-strip .meta,
    .node-en,.node-help,.core-copy p,.core-copy small,.signal-label,.project-strip .id,.gen-step,
    .process-item .step,.process-item .meta,.workflow-step .output { color:#AEB8C4!important; }

    /* Inputs, selects and text areas (including number inputs) */
    div[data-baseweb="input"] input,div[data-baseweb="textarea"] textarea,
    div[data-baseweb="select"] input,div[data-baseweb="select"] div[role="combobox"],
    div[data-baseweb="select"] span { color:#E8EDF3!important;-webkit-text-fill-color:#E8EDF3!important; }
    div[data-baseweb="input"] input::placeholder,div[data-baseweb="textarea"] textarea::placeholder { color:#AEB8C4!important;opacity:1!important; }
    div[data-baseweb="popover"] li,div[data-baseweb="menu"] li,div[role="listbox"] li,
    div[role="option"],div[role="option"] * { color:#E8EDF3!important; }
    [data-testid="stWidgetLabel"] label,[data-testid="stWidgetLabel"] p,
    [data-testid="stRadio"] label,[data-testid="stCheckbox"] label { color:#E8EDF3!important; }

    /* Controls and data views */
    .stButton>button:not([data-testid*="primary"]),.stFormSubmitButton>button:not([data-testid*="primary"]),
    button[kind="secondary"] { color:#E8EDF3!important; }
    div[data-testid="stTabs"] button[role="tab"] { color:#E8EDF3!important; }
    div[data-testid="stTabs"] button[aria-selected="true"] { color:#090A0B!important; }
    div[data-testid="stMetricLabel"],div[data-testid="stMetricLabel"] *,
    div[data-testid="stMetricValue"],div[data-testid="stMetricValue"] * { color:#E8EDF3!important; }
    div[data-testid="stDataFrame"],div[data-testid="stDataFrame"] * { color:#E8EDF3; }
    div[data-testid="stAlert"] *,div[data-testid="stExpander"] summary,div[data-testid="stExpander"] summary * { color:#E8EDF3!important; }
    .inner-nav a:not(.brand),.shot-id { color:#AEB8C4!important; }
    .cta-chip,.cta-chip *,button[kind="primary"],button[kind="primary"] * { color:#08090A!important; }
    </style>
    """,
    unsafe_allow_html=True,
)


def brief_form() -> dict:
    current = st.session_state.get("brief", default_brief())
    sync_brief_widgets(current)
    previous_error = st.session_state.get("creative_generation_error")
    if previous_error:
        st.error(f"生成失败：{previous_error}\n\n请检查输入后点击下方“重新生成广告方案”。")
    with st.form("brief_form"):
        st.subheader("填写游戏信息（Brief）")
        st.caption("先填写带 * 的核心信息；其余内容用于适配全球渠道、镜头语言与 AI 生成约束。")
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("**01 / 游戏与玩法**")
            game_name = st.text_input("游戏名称 *", key="brief_game_name")
            genre = st.selectbox("游戏类型", ["SLG", "RPG", "二次元", "放置", "模拟经营", "生存", "休闲", "其他"], key="brief_genre")
            genre_detail = st.text_input("具体 / 混合类型", placeholder="例如：恋爱 + 悬疑、开放世界 + 生存", key="brief_genre_detail")
            game_description = st.text_area("游戏介绍", height=84, key="brief_game_description")
            core_selling_point = st.text_area("游戏核心卖点 *", height=84, key="brief_selling_point")
            core_character = st.text_area("核心角色", height=90, key="brief_character")
            gameplay = st.text_area("主要玩法 *", height=84, key="brief_gameplay")
        with right:
            st.markdown("**02 / 投放与制作约束**")
            world_theme = st.text_area("世界观 / 题材", height=90, key="brief_world_theme")
            target_audience = st.text_input("目标用户", key="brief_target_audience")
            art_direction = st.text_input("美术方向", key="brief_art_direction")
            ad_goal = st.text_input("广告目标", key="brief_ad_goal")
            saved_markets = current.get("markets") or [current.get("market", "北美")]
            saved_platforms = current.get("platforms") or [current.get("platform", "TikTok")]
            markets = st.multiselect("目标市场（可搜索、多选）", MARKET_OPTIONS, default=[item for item in saved_markets if item in MARKET_OPTIONS], key="brief_markets")
            custom_market = st.text_input("自定义市场（可选，以逗号分隔）", key="brief_custom_market")
            platforms = st.multiselect("投放平台（可搜索、多选）", PLATFORM_OPTIONS, default=[item for item in saved_platforms if item in PLATFORM_OPTIONS], key="brief_platforms")
            custom_platform = st.text_input("自定义平台（可选，以逗号分隔）", key="brief_custom_platform")
            duration = int(st.number_input("广告总时长（5–300 秒，支持逐秒输入）", min_value=5, max_value=300, step=1, key="brief_duration"))
            aspect_ratio = st.selectbox("画幅", ["9:16", "16:9", "1:1", "4:5"], key="brief_aspect_ratio")
            must_not_text = st.text_area("禁止事项（可选，以逗号分隔）", placeholder="例如：血腥、现实枪械、其他 IP 角色", key="brief_must_not")
            st.markdown(
                '<div class="panel-note">面试演示模式：生成逻辑不依赖外部 API。输出用于创意预演与制作沟通，成片仍需结合素材、剪辑与投放数据判断。</div>',
                unsafe_allow_html=True,
            )
        button_label = "重新生成广告方案" if previous_error else "生成广告方案 →"
        submitted = st.form_submit_button(button_label, type="primary", width="stretch")

    brief = {
        "game_name": game_name.strip(),
        "genre": genre,
        "genre_detail": genre_detail.strip(),
        "game_description": game_description.strip(),
        "core_selling_point": core_selling_point.strip(),
        "core_character": core_character.strip() or "核心角色",
        "gameplay": gameplay.strip(),
        "world_theme": world_theme.strip(),
        "target_audience": target_audience.strip(),
        "art_direction": art_direction.strip(),
        "ad_goal": ad_goal.strip() or "提升点击与安装",
        "market": markets[0] if markets else "Not Specified",
        "markets": list(dict.fromkeys(markets + [item.strip() for item in custom_market.split(",") if item.strip()])),
        "platform": platforms[0] if platforms else "Not Specified",
        "platforms": list(dict.fromkeys(platforms + [item.strip() for item in custom_platform.split(",") if item.strip()])),
        "duration": duration,
        "aspect_ratio": aspect_ratio,
        "must_not": [item.strip() for item in must_not_text.replace("，", ",").split(",") if item.strip()],
    }
    if submitted:
        missing = [label for label, value in [
            ("游戏名称", brief["game_name"]),
            ("游戏核心卖点", brief["core_selling_point"]),
            ("主要玩法", brief["gameplay"]),
        ] if not value]
        if missing:
            message = "请先填写必填项：" + "、".join(missing)
            st.session_state["creative_generation_error"] = message
            st.rerun()
        else:
            try:
                with st.status("正在分析游戏信息…", expanded=True) as generation_status:
                    st.write(f"已读取{display_game_title(brief['game_name'])}的类型、卖点、玩法、市场与平台。")
                    # Keep the visual sequence legible without turning a local demo
                    # generator into a long artificial wait.
                    time.sleep(0.16)
                    generation_status.update(label="正在寻找广告 Hook…", state="running", expanded=True)
                    st.write("正在匹配前三秒冲突、角色与玩法反馈结构。")
                    time.sleep(0.14)
                    generation_status.update(label="正在构建创意方向…", state="running", expanded=True)
                    time.sleep(0.12)
                    generated = generate_creatives(brief)
                    if len(generated) != 3:
                        raise ValueError(f"生成器返回了 {len(generated)} 个方案，预期为 3 个")
                    expected_ids = ["Creative A", "Creative B", "Creative C"]
                    if [item.get("creative_id") for item in generated] != expected_ids:
                        raise ValueError("生成结果缺少 Creative A / B / C 标识")
                    if any(
                        not item.get("shots")
                        or not any(
                            shot.get(key)
                            for shot in item["shots"]
                            for key in ("video_prompt", "gameplay_capture_guide", "hybrid_production_guide")
                        )
                        for item in generated
                    ):
                        raise ValueError("生成结果缺少分镜或对应的制作指令")
                    new_performance = empty_performance(expected_ids)
                    save_project(brief, generated)
                    save_performance(new_performance)
                    save_next_ab_test(None)
                    st.session_state["brief"] = brief
                    st.session_state["creatives"] = generated
                    st.session_state["performance"] = new_performance
                    st.session_state["next_ab_test"] = None
                    st.session_state["creative_generation_error"] = None
                    st.session_state["last_generated_game"] = brief["game_name"]
                    st.session_state["generation_sequence_game"] = brief["game_name"]
                    st.session_state["generation_sequence_at"] = time.time()
                    generation_status.update(label="Creative A / B / C 已生成", state="complete", expanded=False)
                st.success(f"{display_game_title(brief['game_name'])}的三套广告方案已生成。结果已在下方更新。")
            except Exception as exc:
                LOGGER.exception("Creative generation failed for brief=%r", brief)
                error_message = f"{type(exc).__name__}: {exc}"
                st.session_state["creative_generation_error"] = error_message
                st.rerun()
    return brief


def _shot_card_html(shot: dict) -> str:
    """Render one storyboard card without nested f-string scope ambiguity."""
    beats = shot.get("Internal Beats") or []
    beat_summary = "；".join(f"{beat.get('时间', '')} {beat.get('视觉变化', '')}" for beat in beats)
    rhythm = f"<br>节奏节点：{escape(beat_summary)}" if beat_summary else ""
    return f'''<div class="shot-card"><div class="shot-top"><span class="shot-time">{escape(shot.get("duration", ""))}</span>
    <span class="shot-id">{escape(shot.get("id", ""))}</span></div><h4>{escape(shot.get("title", ""))}</h4>
    <p><strong>镜头目标：</strong>{escape(shot.get("镜头目标", "展示核心内容"))}</p>
    <p>{escape(shot.get("scene", ""))}；{escape(shot.get("action", ""))}</p>
    <div class="shot-meta">景别：{escape(shot.get("镜头景别", "未指定"))}<br>
    运动：{escape(shot.get("镜头运动", "未指定"))}<br>
    心理目的：{escape(shot.get("用户心理目的", "推进广告叙事"))}<br>
    素材：{escape(shot.get("material_type", "待确定"))} · AI：{escape(shot.get("是否适合AI生成", "待评估"))}<br>
    声音：{escape(shot.get("音效", ""))} · 转场：{escape(shot.get("转场", ""))}<br>
    素材选择：{escape(shot.get("素材选择原因", "待确认"))}{rhythm}</div></div>'''


def show_creative(creative: dict) -> None:
    st.markdown(
        f'''<div class="creative-hero">
          <div><div class="version">{escape(version_label(creative["creative_id"]))} · AI CREATIVE</div>
          <h2>{escape(creative["creative_type"])}</h2>
          <p>{escape(creative["hook_type"])} · {creative["duration"]} 秒 · {escape(creative["platform"])}</p></div>
          <div class="cta-chip"><small>结尾行动引导 CTA</small>{escape(creative["cta"])}</div>
        </div>''',
        unsafe_allow_html=True,
    )

    st.markdown("### 核心创意")
    st.markdown(
        f'<div class="ai-card"><div class="card-label">CREATIVE CONCEPT</div>'
        f'<div class="card-copy">{escape(creative["concept"])}</div></div>', unsafe_allow_html=True,
    )

    st.markdown("### 前 3 秒吸引点（Hook）")
    st.markdown(
        f'''<div class="hook-grid">
          <div class="hook-card"><div class="card-label">FIRST IMPRESSION</div><div class="time">0–1 秒</div>
          <p>{escape(creative["hook"]["0–1秒"])}</p></div>
          <div class="hook-card"><div class="card-label">ATTENTION HOLD</div><div class="time">1–3 秒</div>
          <p>{escape(creative["hook"]["1–3秒"])}</p></div>
        </div><div class="reason-bar"><strong>为什么这样设计：</strong>{escape(creative["hook"]["why"])}</div>''',
        unsafe_allow_html=True,
    )

    st.markdown("### 脚本与分镜")
    if creative.get("storyboard_mode"):
        st.caption(
            f"当前分镜策略：{creative['storyboard_mode']} · "
            "镜头时长、景别、运动与素材来源已根据游戏类型和创意方向生成。"
        )
    shots = creative["shots"]
    shot_cards = "".join(_shot_card_html(shot) for shot in shots)
    st.markdown(f'<div class="shot-grid">{shot_cards}</div>', unsafe_allow_html=True)
    rows = [{k: v for k, v in shot.items() if k not in {"image_prompt", "video_prompt", "gameplay_capture_guide", "hybrid_production_guide"}} for shot in shots]
    with st.expander("查看完整分镜表（表格）"):
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    st.markdown("### 镜头生产指令（Prompt / Capture Guide）")
    st.caption("AI镜头输出图像与视频提示词；实机镜头输出录制要求；混合镜头输出AI、实机与后期合成说明。")
    for shot in shots:
        with st.expander(f"{shot['id']} · {shot['duration']} · {shot['title']}"):
            material = shot.get("material_type")
            if material == "游戏实机录屏":
                st.markdown("**实机录制要求（Gameplay Capture Guide）**")
                st.code(shot.get("gameplay_capture_guide", ""), language=None)
            elif material == "混合制作":
                prompt_left, prompt_right = st.columns(2, gap="large")
                with prompt_left:
                    st.markdown("**图片提示词（Image Prompt）**")
                    st.code(shot.get("image_prompt", ""), language=None)
                with prompt_right:
                    st.markdown("**混合制作说明（AI / 实机 / 后期）**")
                    st.code(shot.get("hybrid_production_guide", ""), language=None)
                if shot.get("video_prompt"):
                    st.markdown("**视频提示词（Video Prompt）**")
                    st.code(shot["video_prompt"], language=None)
            elif material == "AI生成镜头":
                prompt_left, prompt_right = st.columns(2, gap="large")
                with prompt_left:
                    st.markdown("**图片提示词（Image Prompt）**")
                    st.code(shot.get("image_prompt", ""), language=None)
                with prompt_right:
                    st.markdown("**视频提示词（Video Prompt）**")
                    st.code(shot.get("video_prompt", ""), language=None)
            else:
                st.markdown("**后期包装说明**")
                st.code(shot.get("video_prompt", ""), language=None)

    risk, platform = st.columns(2, gap="large")
    with risk:
        st.markdown(
            f'<div class="risk-card"><h4>AI 生成风险与排除提示</h4><p>{escape(creative["negative_prompt"])}</p></div>',
            unsafe_allow_html=True,
        )
    with platform:
        guidance = "".join(f"<li>{escape(item)}</li>" for item in creative["platform_guidance"])
        st.markdown(
            f'<div class="risk-card"><h4>{escape(creative["platform"])} 平台适配</h4><ul>{guidance}</ul></div>',
            unsafe_allow_html=True,
        )

    st.markdown("### 制作执行清单")
    c1, c2, c3 = st.columns(3, gap="large")
    with c1:
        st.markdown("**首帧**")
        st.caption("0–1 秒内给出冲突、异常或代表性玩法，避免纯 Logo 开场。")
    with c2:
        st.markdown("**剪辑与包装**")
        st.caption("每 1–2 秒有一次有效信息变化；关键玩法保留 UI、音效反馈和字幕安全区。")
    with c3:
        st.markdown("**AI 质检**")
        st.caption("检查角色一致性、手部与武器、运动连贯性、镜头穿帮，以及 CTA 前的卖点兑现。")


def initialize_state() -> None:
    if "creatives" not in st.session_state:
        saved = load_project()
        if saved and saved.get("brief") and saved.get("creatives"):
            st.session_state["brief"] = saved["brief"]
            st.session_state["creatives"] = saved["creatives"]
        else:
            st.session_state["brief"] = default_brief()
            st.session_state["creatives"] = generate_creatives(st.session_state["brief"])
            for item in st.session_state["creatives"]:
                item["status"] = "Testing"
            save_project(st.session_state["brief"], st.session_state["creatives"])

    if "performance" not in st.session_state:
        saved_performance = load_performance()
        creative_ids = [item["creative_id"] for item in st.session_state["creatives"]]
        if saved_performance is not None and set(saved_performance["creative_id"]) == set(creative_ids):
            st.session_state["performance"] = saved_performance
        else:
            st.session_state["performance"] = demo_performance()
            save_performance(st.session_state["performance"])

    if "next_ab_test" not in st.session_state:
        st.session_state["next_ab_test"] = load_next_ab_test()


def reset_demo() -> None:
    st.session_state["brief"] = default_brief()
    st.session_state["creatives"] = generate_creatives(st.session_state["brief"])
    for item in st.session_state["creatives"]:
        item["status"] = "Testing"
    st.session_state["performance"] = demo_performance()
    st.session_state["next_ab_test"] = None
    sync_brief_widgets(st.session_state["brief"], force=True)
    save_project(st.session_state["brief"], st.session_state["creatives"])
    save_performance(st.session_state["performance"])
    save_next_ab_test(None)


def show_dashboard() -> None:
    render_particle_home()


def show_workflow() -> None:
    st.markdown('<div class="eyebrow">完整流程</div>', unsafe_allow_html=True)
    st.title("从游戏信息到下一版广告")
    st.markdown(
        '<div class="page-purpose"><strong>这个页面是做什么的：</strong>'
        '展示一条广告从想法、制作、投放到复盘迭代的完整工作流程。</div>', unsafe_allow_html=True,
    )
    steps = [
        ("01", "填写游戏信息", "明确游戏、卖点与受众"), ("02", "选择创意方向", "生成 A / B / C 三版"),
        ("03", "设计前三秒", "快速吸引注意"), ("04", "生成广告脚本", "按时间拆解内容"),
        ("05", "生成分镜", "明确每个镜头"), ("06", "生成 AI 提示词", "图片 / 视频"),
        ("07", "AI 生成素材", "Seedance / 可灵 / 即梦"), ("08", "剪辑与包装", "字幕、音效与品牌"),
        ("09", "多版本测试", "投放 A / B / C"), ("10", "查看数据", "点击、安装与成本"),
        ("11", "生成下一版", "组合成 D 版"),
    ]
    cards = "".join(
        f'<div class="workflow-step"><div class="num">第 {number} 步</div><div class="name">{name}</div>'
        f'<div class="output">{output}</div></div>' for number, name, output in steps
    )
    st.markdown(f'<div class="workflow-grid">{cards}</div>', unsafe_allow_html=True)

    st.markdown("### 每一阶段解决什么")
    stage_cols = st.columns(3)
    explanations = [
        ("先想清楚", "游戏信息 → 前三秒", "明确受众、卖点和前三秒吸引方式。"),
        ("再做出来", "脚本 → 剪辑", "把创意拆成可生成、可剪辑、可复用的素材。"),
        ("最后用数据改进", "投放测试 → 下一版", "根据点击、安装和成本，决定下一轮保留什么、修改什么。"),
    ]
    for column, (title, path, copy) in zip(stage_cols, explanations):
        with column:
            st.markdown(f"#### {title}")
            st.caption(path)
            st.write(copy)


def show_creative_studio() -> None:
    st.markdown('<div class="eyebrow">01 / GLOBAL CREATIVE PRODUCTION</div>', unsafe_allow_html=True)
    st.title("广告生成")
    st.markdown(
        '<div class="page-purpose"><strong>这个页面是做什么的：</strong>'
        '将游戏 Brief 转为可投放的创意方向、脚本、分镜与 AI Prompt，并为 TikTok、Meta、YouTube 等渠道准备制作与迭代依据。</div>',
        unsafe_allow_html=True,
    )
    brief_form()

    sequence_game = st.session_state.get("generation_sequence_game")
    sequence_at = st.session_state.get("generation_sequence_at", 0)
    # Keep the completed sequence on screen long enough to be noticed after
    # Streamlit finishes its submit rerun; it disappears on a later interaction.
    if sequence_game and time.time() - sequence_at < 12:
        st.markdown('<div class="sequence-heading">AI 将游戏 Brief 拆解为三种可测试的创意方向</div>', unsafe_allow_html=True)
        render_brief_generation_sequence(sequence_game)

    st.markdown("---")
    if st.session_state["creatives"]:
        understanding = st.session_state["creatives"][0].get("game_understanding")
        if understanding:
            with st.expander("Game Understanding｜生成前的游戏理解", expanded=True):
                st.markdown(f"**这是什么游戏：** {understanding['game_identity']}")
                st.markdown(f"**核心体验：** {understanding['core_experience']}")
                st.markdown(f"**玩家吸引力：** {understanding['player_motivation']}")
                st.markdown(f"**最值得传播的卖点：** {understanding['strongest_selling_point']}")
                st.markdown(f"**主要情绪：** {'；'.join(understanding['primary_emotions'])}")
                forbidden = '、'.join(understanding['forbidden_content']) or "Brief 没有依据的玩法与题材"
                st.markdown(f"**禁止强行加入：** {forbidden}")
    st.markdown("### 三套可测试的广告创意")
    active_brief = st.session_state.get("brief", {})
    st.caption(f"当前项目：{display_game_title(active_brief.get('game_name', ''))} · 修改 Brief 后请重新生成，以确保创意与输入一致。")
    creatives = st.session_state["creatives"]
    creative_lookup = {item["creative_id"]: item for item in creatives}
    selected_id = st.radio(
        "选择要制作的创意版本",
        options=list(creative_lookup),
        format_func=lambda item: f"{version_label(item)} · {creative_lookup[item]['creative_type']}",
        horizontal=True,
        label_visibility="collapsed",
        key="selected_creative_id",
    )
    show_creative(creative_lookup[selected_id])

    st.markdown("---")
    with st.expander("版本状态管理"):
        st.caption("记录 A / B / C 当前处于想法、制作、测试或结束阶段。")
        render_version_manager()


def render_version_manager() -> None:
    records = [
        {
            "版本": version_label(item["creative_id"]),
            "创意类型": item["creative_type"],
            "开头吸引方式": item["hook_type"],
            "核心卖点": item["core_selling_point"],
            "目标平台": item["platform"],
            "时长": f"{item['duration']}秒",
            "状态": STATUS_TO_CN.get(item["status"], item["status"]),
        }
        for item in st.session_state["creatives"]
    ]
    edited = st.data_editor(
        pd.DataFrame(records), width="stretch", hide_index=True, num_rows="fixed",
        disabled=["版本", "创意类型", "开头吸引方式", "核心卖点", "目标平台", "时长"],
        column_config={
            "状态": st.column_config.SelectboxColumn("状态", options=list(STATUS_TO_CN.values()), required=True)
        },
        key="creative_status_editor",
    )
    if st.button("保存状态", type="primary", key="save_creative_status"):
        statuses = dict(zip(edited["版本"], edited["状态"]))
        for item in st.session_state["creatives"]:
            item["status"] = CN_TO_STATUS[statuses[version_label(item["creative_id"])]]
        save_project(st.session_state["brief"], st.session_state["creatives"])
        st.success("三个广告版本的状态已经保存。")


def show_library() -> None:
    st.markdown('<div class="eyebrow">广告版本管理</div>', unsafe_allow_html=True)
    st.title("管理 A / B / C 三个广告版本")
    st.markdown(
        '<div class="page-purpose"><strong>这个页面是做什么的：</strong>'
        '查看每个广告版本的创意方向，并记录它目前处于想法、制作还是测试阶段。</div>', unsafe_allow_html=True,
    )

    render_version_manager()


MIN_NEXT_TEST_IMPRESSIONS = 1000


def _next_variant_id(control_id: str) -> str:
    """Keep the iteration labels sequential without altering the first A/B/C test."""
    return "Creative E" if control_id == "Creative D" else "Creative D"


def _next_test_outcome(metrics: pd.DataFrame, control_id: str, variant_id: str) -> tuple[str, dict[str, float]]:
    """Evaluate the one-variable test using the criteria shown on page 03."""
    rows = metrics.set_index("creative_id")
    if control_id not in rows.index or variant_id not in rows.index:
        return "insufficient", {}
    control, variant = rows.loc[control_id], rows.loc[variant_id]
    if (
        control["impressions"] < MIN_NEXT_TEST_IMPRESSIONS
        or variant["impressions"] < MIN_NEXT_TEST_IMPRESSIONS
        or control["clicks"] <= 0
        or variant["clicks"] <= 0
        or control["installs"] <= 0
        or variant["installs"] <= 0
        or pd.isna(control["cpi"])
        or pd.isna(variant["cpi"])
    ):
        return "insufficient", {}

    changes = {
        "cvr": variant["cvr"] / control["cvr"] - 1 if control["cvr"] else 0.0,
        "ctr": variant["ctr"] / control["ctr"] - 1 if control["ctr"] else 0.0,
        "cpi": variant["cpi"] / control["cpi"] - 1 if control["cpi"] else 0.0,
    }
    passed = changes["cvr"] >= 0.05 and changes["ctr"] >= -0.03 and changes["cpi"] <= 0.05
    return ("variant_won" if passed else "control_kept"), changes


def _show_next_ab_test() -> None:
    """Render the controlled next-round test without changing first-round A/B/C data."""
    test_state = st.session_state.get("next_ab_test")
    if not test_state:
        st.info("请先在 03 / 下一版优化中生成 Creative D，并点击“进入下一轮 A/B 测试”。")
        return

    control_id = test_state["control_id"]
    variant_id = test_state["variant_id"]
    st.markdown('<div class="eyebrow">02 / PERFORMANCE COMPARISON</div>', unsafe_allow_html=True)
    st.title("效果对比")
    st.markdown(
        f'<div class="page-purpose"><strong>NEXT A/B TEST / 下一轮测试</strong><br>'
        f'<strong>Control / 基准版本：</strong>{escape(version_label(control_id))}　'
        f'<strong>Variant / 新测试版本：</strong>{escape(version_label(variant_id))}<br><br>'
        '请在完成真实投放后，分别填写两版的曝光量、点击量、安装量和广告消耗，系统将自动计算 CTR、CVR 和 CPI，并判断本轮赢家。</div>',
        unsafe_allow_html=True,
    )
    st.warning("请录入真实投放数据；本页不会伪造广告平台结果。Demo 示例数据如需使用，必须明确标记为模拟数据。")

    existing = pd.DataFrame(test_state.get("performance", empty_performance([control_id, variant_id]).to_dict("records"))).set_index("creative_id")
    with st.form("next_ab_performance_form"):
        records = []
        for creative_id, role in ((control_id, "Control / 基准版本"), (variant_id, "Variant / 新测试版本")):
            current = existing.loc[creative_id] if creative_id in existing.index else pd.Series({"impressions": 0, "clicks": 0, "installs": 0, "spend": 0.0})
            st.markdown(f"#### {version_label(creative_id)} · {role}")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                impressions = st.number_input("曝光量（广告被看到的次数）", min_value=0, value=int(current["impressions"]), step=1, key=f"next_imp_{creative_id}")
            with c2:
                clicks = st.number_input("点击量（点开广告的次数）", min_value=0, value=int(current["clicks"]), step=1, key=f"next_clk_{creative_id}")
            with c3:
                installs = st.number_input("安装量（下载游戏的人数）", min_value=0, value=int(current["installs"]), step=1, key=f"next_ins_{creative_id}")
            with c4:
                spend = st.number_input("广告消耗（美元）", min_value=0.0, value=float(current["spend"]), step=0.01, format="%.2f", key=f"next_spend_{creative_id}")
            records.append({"creative_id": creative_id, "impressions": impressions, "clicks": clicks, "installs": installs, "spend": spend})
        submitted = st.form_submit_button("保存下一轮数据并判断结果", type="primary", width="stretch")

    if submitted:
        proposed = pd.DataFrame(records)
        errors = validate_performance(proposed)
        if errors:
            for error in errors:
                st.error(error)
        else:
            test_state["performance"] = proposed.to_dict("records")
            next_metrics = calculate_metrics(proposed)
            outcome, _ = _next_test_outcome(next_metrics, control_id, variant_id)
            test_state["outcome"] = outcome
            if outcome == "variant_won":
                test_state["current_baseline_id"] = variant_id
                test_state["next_variant_id"] = _next_variant_id(variant_id)
            else:
                test_state["current_baseline_id"] = control_id
                test_state["next_variant_id"] = _next_variant_id(control_id)
            st.session_state["next_ab_test"] = test_state
            save_next_ab_test(test_state)
            st.success("下一轮测试数据已保存，判断结果已更新。")

    active_metrics = calculate_metrics(pd.DataFrame(test_state.get("performance", records)))
    display = active_metrics.rename(columns={"creative_id": "版本", "impressions": "曝光量", "clicks": "点击量", "installs": "安装量", "spend": "广告消耗", "ctr": "CTR（点击率）", "cvr": "CVR（安装转化率）", "cpi": "CPI（单个新增用户成本）"})
    display["版本"] = display["版本"].map(version_label)
    display["CTR（点击率）"] *= 100
    display["CVR（安装转化率）"] *= 100
    st.markdown("### 本轮自动计算结果")
    st.dataframe(display, width="stretch", hide_index=True, column_config={"广告消耗": st.column_config.NumberColumn(format="$%.2f"), "CTR（点击率）": st.column_config.NumberColumn(format="%.2f%%"), "CVR（安装转化率）": st.column_config.NumberColumn(format="%.2f%%"), "CPI（单个新增用户成本）": st.column_config.NumberColumn(format="$%.2f")})

    outcome, changes = _next_test_outcome(active_metrics, control_id, variant_id)
    st.markdown("### 本轮判断")
    if outcome == "insufficient":
        st.info(f"数据不足，继续测试。每个版本至少需要 {MIN_NEXT_TEST_IMPRESSIONS:,} 次曝光，并完成有效点击与安装后再判断。")
    elif outcome == "variant_won":
        st.success(f"{version_label(variant_id)}赢得本轮测试，并将成为新的 Baseline。")
    else:
        st.warning(f"{version_label(control_id)}继续保持 Baseline；{version_label(variant_id)}未通过本轮验证。")
    if changes:
        st.caption(f"相对变化（不是百分点）：CVR {changes['cvr']:+.2%} · CTR {changes['ctr']:+.2%} · CPI {changes['cpi']:+.2%}。通过条件：CVR ≥ +5%，CTR ≥ -3%，CPI ≤ +5%。")


def show_performance_lab() -> None:
    if st.query_params.get("next_test") == "1" and st.session_state.get("next_ab_test"):
        _show_next_ab_test()
        return
    st.markdown('<div class="eyebrow">02 / PERFORMANCE COMPARISON</div>', unsafe_allow_html=True)
    st.title("效果对比")
    st.markdown(
        '<div class="page-purpose"><strong>这个页面是做什么的：</strong>'
        '输入曝光、点击、安装和消耗，比较 A / B / C 的吸引力、转化效率和拉新成本。</div>',
        unsafe_allow_html=True,
    )
    st.warning("Demo 中的数据为模拟数据，仅用于展示广告素材分析与迭代流程。")

    existing = st.session_state["performance"].set_index("creative_id")
    with st.form("performance_form"):
        input_records = []
        for creative in st.session_state["creatives"]:
            creative_id = creative["creative_id"]
            current = existing.loc[creative_id]
            st.markdown(f"#### {version_label(creative_id)} · {creative['creative_type']}")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                impressions = st.number_input(
                    "曝光量（广告被看到的次数）", min_value=0, value=int(current["impressions"]), step=1, key=f"imp_{creative_id}"
                )
            with c2:
                clicks = st.number_input("点击量（点开广告的次数）", min_value=0, value=int(current["clicks"]), step=1, key=f"clk_{creative_id}")
            with c3:
                installs = st.number_input(
                    "安装量（下载游戏的人数）", min_value=0, value=int(current["installs"]), step=1, key=f"ins_{creative_id}"
                )
            with c4:
                spend = st.number_input(
                    "广告消耗（美元）", min_value=0.0, value=float(current["spend"]), step=0.01, format="%.2f", key=f"spend_{creative_id}"
                )
            input_records.append(
                {"creative_id": creative_id, "impressions": impressions, "clicks": clicks, "installs": installs, "spend": spend}
            )
        submitted = st.form_submit_button("保存数据并查看分析", type="primary", width="stretch")

    proposed = pd.DataFrame(input_records)
    if submitted:
        errors = validate_performance(proposed)
        if errors:
            for error in errors:
                st.error(error)
        else:
            st.session_state["performance"] = proposed
            save_performance(proposed)
            # This flag is set only by an explicit successful save. It is
            # consumed by the chart renderer below, so navigation and normal
            # Streamlit reruns never replay the visual feedback.
            st.session_state["performance_chart_animation_pending"] = True
            st.success("模拟投放数据已保存，分析结果已经更新。")

    metrics = calculate_metrics(st.session_state["performance"])
    display = metrics.rename(
        columns={
            "creative_id": "版本", "impressions": "曝光量", "clicks": "点击量",
            "installs": "安装量", "spend": "广告消耗", "ctr": "CTR（点击率）",
            "cvr": "CVR（安装转化率）", "cpi": "CPI（单个新增用户成本）",
        }
    )
    display["版本"] = display["版本"].map(version_label)
    display["CTR（点击率）"] = display["CTR（点击率）"] * 100
    display["CVR（安装转化率）"] = display["CVR（安装转化率）"] * 100
    st.markdown("### 自动计算结果")
    st.dataframe(
        display,
        width="stretch",
        hide_index=True,
        column_config={
            "广告消耗": st.column_config.NumberColumn(format="$%.2f"),
            "CTR（点击率）": st.column_config.NumberColumn(format="%.2f%%"),
            "CVR（安装转化率）": st.column_config.NumberColumn(format="%.2f%%"),
            "CPI（单个新增用户成本）": st.column_config.NumberColumn(format="$%.2f"),
        },
    )
    st.caption(
        "CTR（点击率）= 点击量 ÷ 曝光量；CVR（安装转化率）= 安装量 ÷ 点击量；"
        "CPI（单个新增用户成本）= 广告消耗 ÷ 安装量。"
    )

    report = analyze_performance(metrics, st.session_state["creatives"])
    if report is None:
        st.info("请为 A/B/C 三个版本录入曝光数据后生成复盘。")
        return

    completed_count = int((metrics["impressions"] > 0).sum())
    render_animated_metrics(report, len(st.session_state["creatives"]), completed_count)

    st.markdown("---")
    st.markdown("### 三个版本的效果对比")
    animate_charts = bool(st.session_state.pop("performance_chart_animation_pending", False))
    chart_ctr, chart_cvr, chart_cpi = st.columns(3, gap="large")

    def metric_bar_figure(values: pd.Series, title: str, suffix: str, color: str, zero: bool = False) -> go.Figure:
        final_values = values.fillna(0)
        chart_values = final_values * 0 if zero else final_values
        axis_max = max(float(final_values.max()), 1.0) * 1.18
        texttemplate = "%{text:.2f}%" if suffix == "%" else "$%{text:.2f}"
        chart = go.Figure(go.Bar(
            x=[version_label(x) for x in metrics["creative_id"]], y=chart_values, marker_color=color,
            text=chart_values, texttemplate=texttemplate, textposition="outside",
        ))
        chart.update_layout(
            title=dict(text=title, font=dict(size=13, color="#f2f3f4"), x=0, xanchor="left"),
            height=330, margin=dict(l=20, r=20, t=48, b=20),
            yaxis=dict(range=[0, axis_max], ticksuffix=suffix),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#a0a4a8",
            transition={"duration": 820, "easing": "cubic-out"},
        )
        return chart

    slots = []
    for column in (chart_ctr, chart_cvr, chart_cpi):
        with column:
            slots.append(st.empty())
    chart_specs = [
        (metrics["ctr"] * 100, "CTR（点击率）", "%", "#d8ff3e"),
        (metrics["cvr"] * 100, "CVR（安装转化率）", "%", "#f2f3f4"),
        (metrics["cpi"], "CPI（单个新增用户成本）<br><span style='font-size:10px;color:#d8ff3e'>↓ 越低越好</span>", "", "#d8ff3e"),
    ]
    if animate_charts:
        for slot, (values, title, suffix, color) in zip(slots, chart_specs):
            slot.plotly_chart(metric_bar_figure(values, title, suffix, color, zero=True), width="stretch", config={"displayModeBar": False})
        time.sleep(0.06)
    for slot, (values, title, suffix, color) in zip(slots, chart_specs):
        slot.plotly_chart(metric_bar_figure(values, title, suffix, color), width="stretch", config={"displayModeBar": False})

    st.markdown("### 自动复盘结论")
    r1, r2, r3 = st.columns(3)
    with r1:
        st.metric("最容易吸引点击", version_label(report["best_ctr"]["creative_id"]), f"点击率 {report['best_ctr']['value']:.2%}")
        st.caption(humanize_versions(report["best_ctr"]["explanation"]))
    with r2:
        st.metric("最能推动安装", version_label(report["best_cvr"]["creative_id"]), f"安装转化率 {report['best_cvr']['value']:.2%}")
        st.caption(humanize_versions(report["best_cvr"]["explanation"]))
    with r3:
        cpi_value = report["best_cpi"]["value"]
        st.metric("拉新成本最低", version_label(report["best_cpi"]["creative_id"]), f"CPI ${cpi_value:.2f}" if cpi_value is not None else "—", delta_color="normal", delta_arrow="down")
        st.caption(humanize_versions(report["best_cpi"]["explanation"]))

    st.caption("下一步：进入“下一版优化”，查看系统如何把高点击 Hook 与高转化玩法段重组为 Creative D。")


def show_next_iteration() -> None:
    metrics = calculate_metrics(st.session_state["performance"])
    report = analyze_performance(metrics, st.session_state["creatives"])
    st.markdown('<div class="eyebrow">03 / NEXT ITERATION</div>', unsafe_allow_html=True)
    st.title("下一版优化")
    st.markdown(
        '<div class="page-purpose"><strong>这个页面是做什么的：</strong>'
        '根据上一轮测试结果选出表现最好的版本，只修改一个变量生成 Creative D，再与原版本进行 A/B 测试。</div>',
        unsafe_allow_html=True,
    )
    if report is None:
        st.info("请先完成 02 / 效果对比，再生成下一版优化方案。")
        return

    creative_map = {item["creative_id"]: item for item in st.session_state["creatives"]}
    iteration_state = st.session_state.get("next_ab_test") or {}
    promoted_variant = iteration_state.get("outcome") == "variant_won" and iteration_state.get("current_baseline_id") == "Creative D"
    baseline_id = iteration_state["current_baseline_id"] if promoted_variant else report["overall_id"]
    source_id = iteration_state.get("source_creative_id", report["overall_id"])
    baseline = creative_map[source_id]
    if promoted_variant:
        next_metrics = calculate_metrics(pd.DataFrame(iteration_state.get("performance", [])))
        baseline_metrics = next_metrics.loc[next_metrics["creative_id"] == baseline_id].iloc[0]
    else:
        baseline_metrics = metrics.loc[metrics["creative_id"] == baseline_id].iloc[0]
    variant_id = _next_variant_id(baseline_id)
    all_winner = (
        report["best_ctr"]["creative_id"] == baseline_id
        and report["best_cvr"]["creative_id"] == baseline_id
        and report["best_cpi"]["creative_id"] == baseline_id
    )
    winner_reason = (
        f"在当前测试样本中，{version_label(baseline_id)} 已满足本轮 CVR、CTR 与 CPI 的受控实验规则，因此成为新的基准版本（Baseline）。"
        "下一轮继续只修改一个变量，与该基准版本进行对照测试。"
        if promoted_variant else
        f"在当前模拟样本中，{version_label(baseline_id)} 取得最高 CTR、最高 CVR 和最低 CPI，因此暂时作为本轮基准版本（Baseline）。"
        f"下一轮不重新制作整套广告，只修改一个变量，与 {version_label(baseline_id)} 进行对照测试，确认变化究竟来自哪里。"
        if all_winner else
        f"在当前模拟样本中，{version_label(baseline_id)} 在 CTR、CVR 与 CPI 的综合排名中表现最好，因此暂时作为本轮基准版本（Baseline）。"
        "下一轮只修改一个变量，与基准版本进行对照测试，确认变化究竟来自哪里。"
    )
    test_pool = ["Hook 主角", "Hook 文案", "前 3 秒剪辑节奏", "核心玩法镜头", "角色特写景别"]

    if st.button(f"生成下一轮 {variant_id}", type="primary", key="regenerate_creative_d"):
        with st.status("正在生成受控迭代方案…", expanded=True) as d_status:
            for step in ["读取当前赢家与投放指标", "继承赢家广告结构", "锁定唯一测试变量：CTA 出现时间", "生成下一轮实验计划"]:
                st.write(step)
                time.sleep(0.10)
            d_status.update(label=f"{variant_id} 已生成，等待投放验证", state="complete", expanded=False)

    st.markdown(
        '<div class="generation-trace"><div class="gen-step">读取 / 当前测试数据</div>'
        '<div class="gen-step">锁定 / 当前赢家</div><div class="gen-step">控制 / 单一变量</div>'
        f'<div class="gen-step">输出 / 待验证 {escape(version_label(variant_id))}</div></div>', unsafe_allow_html=True,
    )

    st.markdown(
        f'''<div class="creative-hero"><div><div class="version">CURRENT WINNER</div>
        <h2>当前基准：{escape(version_label(baseline_id))}</h2>
        <p>CTR {baseline_metrics['ctr']:.2%}　·　CVR {baseline_metrics['cvr']:.2%}　·　CPI ${baseline_metrics['cpi']:.2f}</p></div>
        <div class="cta-chip"><small>BASELINE / CONTROL · 基准版本</small>{escape(version_label(baseline_id))}</div></div>''',
        unsafe_allow_html=True,
    )
    st.markdown(f"### WHY IT WON / 为什么选择 {version_label(baseline_id)}")
    st.markdown(
        f'<div class="ai-card"><div class="card-copy">{escape(winner_reason)}</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown(f"### OUTPUT / {version_label(variant_id).upper()}")
    st.markdown(
        f'''<div class="creative-hero"><div><div class="version">受控迭代方案</div>
        <h2>Baseline / 基准版本：{escape(version_label(baseline_id))}　→　Variant / 新测试版本：{escape(version_label(variant_id))}</h2>
        <p>继承 {escape(version_label(baseline_id))} 已表现良好的 Hook、玩法证明和整体叙事结构；本轮只修改一个核心变量，便于判断性能变化来源。</p></div>
        <div class="cta-chip"><small>STATUS</small>READY FOR TEST<br><small>已生成 · 待投放验证</small></div></div>''',
        unsafe_allow_html=True,
    )
    if st.button("进入下一轮 A/B 测试", type="primary", key="start_next_ab_test", width="stretch"):
        next_test = {
            "control_id": baseline_id,
            "variant_id": variant_id,
            "current_baseline_id": baseline_id,
            "source_creative_id": source_id,
            "traffic_split": "50% / 50%",
            "markets": st.session_state["brief"].get("markets") or [st.session_state["brief"].get("market", "未设置")],
            "platforms": st.session_state["brief"].get("platforms") or [st.session_state["brief"].get("platform", "未设置")],
            "performance": empty_performance([baseline_id, variant_id]).to_dict("records"),
            "outcome": "ready",
        }
        st.session_state["next_ab_test"] = next_test
        save_next_ab_test(next_test)
        st.query_params.clear()
        st.query_params["page"] = "compare"
        st.query_params["internal"] = "1"
        st.query_params["next_test"] = "1"
        st.rerun()

    st.markdown("### PRIMARY TEST VARIABLE / 本轮只改这一项")
    test_left, test_right = st.columns([3, 2], gap="large")
    with test_left:
        st.markdown(
            '<div class="ai-card"><div class="card-label">ONE VARIABLE ONLY / 其他内容全部不变</div>'
            '<div class="card-copy"><strong>本轮只测试：CTA 出现时间</strong><br><br>'
            f'{escape(version_label(baseline_id))}：保持原来的 CTA 时间<br>{escape(version_label(variant_id))}：CTA 提前约 2 秒<br><br>'
            '<strong>为什么测试它：</strong><br>假设用户看完核心玩法和结果后，更早看到 CTA，可以减少尾段流失并提高安装转化。</div></div>',
            unsafe_allow_html=True,
        )
    with test_right:
        pool_html = "".join(f"<li>{escape(item)}</li>" for item in test_pool)
        st.markdown(f'<div class="risk-card"><h4>TEST POOL / 以后可以测试，但这一轮不动</h4><p>以下变量本轮全部保持不变。</p><ul>{pool_html}</ul></div>', unsafe_allow_html=True)

    st.markdown(f"### {version_label(variant_id).upper()} STRUCTURE / {version_label(variant_id)}广告结构")
    timeline_rows: list[str] = []
    baseline_shots = baseline.get("shots", [])
    for index, shot in enumerate(baseline_shots):
        is_cta = index == len(baseline_shots) - 1
        action = "CHANGE · CTA 提前约 2 秒进入" if is_cta else f"KEEP · 继承{version_label(baseline_id)}已验证结构"
        title = str(shot.get("title") or shot.get("字幕") or "已确认广告镜头")
        timing = str(shot.get("duration") or shot.get("时间") or "以现有分镜为准")
        timeline_rows.append(
            f'<li><strong>{escape(timing)}</strong>　<span>{escape(action)}</span><br>{escape(title)}</li>'
        )
    timeline_html = "".join(timeline_rows) or "<li>需要先生成当前基准版本的分镜，才能继承结构。</li>"
    st.markdown(
        f'<div class="ai-card"><div class="card-label">INHERITED FROM {escape(version_label(baseline_id))}</div>'
        f'<ul>{timeline_html}</ul><p>仅调整 CTA 出现时间；不新增玩法、角色、资源、UI 或游戏规则。</p></div>',
        unsafe_allow_html=True,
    )

    st.markdown("### KEEP / CHANGE / TEST POOL")
    columns = st.columns(3, gap="large")
    groups = [
        ("KEEP / 保持不变", [
            f"保留 {version_label(baseline_id)}「{baseline['creative_type']}」Hook",
            "保留当前核心玩法证明段与真实游戏画面",
            "保留当前世界观、视觉方向和整体叙事结构",
            "保留当前主 CTA 文案",
        ]),
        ("CHANGE / 本轮修改", [
            "唯一修改：CTA 出现时间",
            f"{version_label(baseline_id)}：保持原 CTA 时点",
            f"{version_label(variant_id)}：CTA 提前约 2 秒",
            "AI / POST-PRODUCTION AVAILABLE：仅调整字幕、CTA 与包装时点，不伪造真实 UI。",
        ]),
        ("TEST POOL / 以后可以测试", ["以下变量本轮全部保持不变。", *test_pool]),
    ]
    for column, (label, items) in zip(columns, groups):
        with column:
            item_html = "".join(f"<li>{escape(humanize_versions(item))}</li>" for item in items)
            st.markdown(f'<div class="risk-card"><h4>{label}</h4><ul>{item_html}</ul></div>', unsafe_allow_html=True)

    st.markdown("### NEXT TEST PLAN / 下一轮 A/B 测试计划")
    markets = "、".join(st.session_state["brief"].get("markets") or [st.session_state["brief"].get("market", "未设置")])
    platforms = "、".join(st.session_state["brief"].get("platforms") or [st.session_state["brief"].get("platform", "未设置")])
    st.markdown(
        f'''<div class="ai-card"><div class="card-label">CONTROLLED A/B TEST</div>
        <div class="card-copy"><strong>Control / 基准版本：</strong>{escape(version_label(baseline_id))}　　<strong>Variant / 新测试版本：</strong>{escape(version_label(variant_id))}　　<strong>Traffic Split：</strong>50% / 50%<br><br>
        其他条件保持一致：国家 / 地区（{escape(markets)}）、投放平台（{escape(platforms)}）、受众、投放时间段、预算条件、广告位与游戏版本。</div></div>''',
        unsafe_allow_html=True,
    )

    kpi1, kpi2, kpi3 = st.columns(3, gap="large")
    for column, label, value, detail in [
        (kpi1, "PRIMARY KPI / 主要判断指标", "CVR / 安装转化率", "目标：提升安装转化。"),
        (kpi2, "SECONDARY KPI / 辅助判断指标", "CPI / 单个新增用户成本", "目标：降低获客成本。"),
        (kpi3, "GUARDRAIL / 不能明显变差的指标", "CTR / 点击率", "要求：不出现明显下降。"),
    ]:
        with column:
            st.markdown(f'<div class="risk-card"><h4>{label}</h4><strong>{value}</strong><p>{detail}</p></div>', unsafe_allow_html=True)

    st.markdown(f"### SUCCESS CRITERIA / 什么情况下算 {version_label(variant_id)} 赢？")
    st.markdown(
        f'<div class="ai-card"><div class="card-copy"><strong>{escape(version_label(variant_id))} 只有在下一轮真实测试数据达到以下条件后，才能成为新的基准版本：</strong><br><br>'
        f'• CVR：相对 {escape(version_label(baseline_id))} 提升 ≥ 5%<br>• CTR：相对 {escape(version_label(baseline_id))} 下降不得超过 3%<br>• CPI：相对 {escape(version_label(baseline_id))} 上升不得超过 5%<br><small>以上均为相对变化，不是百分点变化。</small><br>• 达到最低有效样本量后再判断结果<br><br>'
        f'数据不足 → 继续测试　　达标 → {escape(version_label(variant_id))} 成为新的 Baseline　　未达标 → 保留 {escape(version_label(baseline_id))}，测试下一个单变量<br><br>'
        '<strong>STATUS：READY FOR TEST / 已生成 · 待投放验证</strong><br><br>'
        '<small>Demo 说明：以上阈值仅用于展示实验判断流程，真实项目应根据投放规模、样本量和统计显著性调整。</small></div></div>',
        unsafe_allow_html=True,
    )


def render_inner_nav(active: str) -> None:
    items = [("generate", "01 / 广告生成"), ("compare", "02 / 效果对比"), ("optimize", "03 / 下一版优化")]
    links = "".join(
        f'<a class="{"active" if key == active else ""}" href="?page={key}&internal=1" target="_self">{label}</a>'
        for key, label in items
    )
    st.markdown(f'<nav class="inner-nav"><a class="brand" href="?page=home&return=1" target="_self">← 回到主页</a>{links}</nav>', unsafe_allow_html=True)


initialize_state()
page = st.query_params.get("page", "home")
internal_navigation = st.query_params.get("internal") == "1"
if page not in {"home", "generate", "compare", "optimize"}:
    page = "home"

# A browser launch must never reopen an old deep link.  Only navigation that
# originated inside this live Data Core session may activate a workbench page.
if page != "home" and st.session_state.get("active_page", "home") == "home" and not internal_navigation:
    st.query_params.clear()
    st.query_params["page"] = "home"
    st.rerun()

if page != "home" and internal_navigation and st.session_state.get("last_internal_route") != page:
    st.session_state["active_page"] = page
    st.session_state["page_state"] = "building"
    st.session_state["system_transition"] = page
    st.session_state["last_internal_route"] = page

if page == "home":
    st.session_state["active_page"] = "home"
    if st.query_params.get("return") == "1":
        render_core_return()
    show_dashboard()
elif page == "generate":
    render_module_transition(page)
    render_inner_nav(page)
    show_creative_studio()
elif page == "compare":
    render_module_transition(page)
    render_inner_nav(page)
    show_performance_lab()
else:
    render_module_transition(page)
    render_inner_nav(page)
    show_next_iteration()

if page != "home":
    with st.expander("Demo 工具"):
        st.caption("需要重新演示时，可恢复完整的 FROSTHAVEN 模拟案例。")
        if st.button("恢复 FROSTHAVEN 演示数据", width="stretch"):
            reset_demo()
            st.rerun()
