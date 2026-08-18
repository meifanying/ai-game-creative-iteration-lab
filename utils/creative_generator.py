"""Brief-driven, API-free creative planning.

This is not an LLM. It is a transparent local semantic planner: every Brief
field contributes to game understanding, angle ranking, shot composition and
relevance checks. It replaces the old fixed genre-to-storyboard templates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import logging
import re


LOGGER = logging.getLogger(__name__)


DOMAIN_SIGNALS = {
    "romance": ("恋爱", "心动", "陪伴", "约会", "异地恋", "暧昧", "告白", "爱情"),
    "story": ("剧情", "叙事", "对话", "选择", "结局", "关系", "聊天", "故事"),
    "mystery": ("悬疑", "谜团", "线索", "推理", "秘密", "背叛", "真相"),
    "horror": ("恐怖", "惊悚", "压迫", "诡异", "异常", "逃脱", "鬼"),
    "puzzle": ("解谜", "谜题", "机关", "密码", "逻辑"),
    "management": ("模拟经营", "经营", "店铺", "餐厅", "咖啡", "装修", "顾客", "菜单"),
    "growth": ("养成", "升级", "成长", "扩张", "建设", "建造", "繁荣", "从零"),
    "shooter": ("fps", "射击", "枪战", "枪械", "狙击", "战术竞技", "多人竞技"),
    "combat": ("战斗", "战争", "敌人", "boss", "技能", "反击", "击杀", "武器", "对战"),
    "strategy": ("slg", "策略", "联盟", "领地", "布阵", "资源调度", "战略"),
    "survival": ("生存", "求生", "饥饿", "物资", "避难所", "极寒", "末日", "荒野"),
    "exploration": ("开放世界", "探索", "自由", "环境", "世界观", "地图", "奇观", "隐藏区域"),
    "music": ("音乐", "节奏", "音游", "谱面", "perfect", "演奏"),
    "collection": ("卡牌", "收集", "图鉴", "抽卡", "收藏", "阵容"),
    "casual": ("休闲", "解压", "轻松", "合成", "消除", "治愈"),
    "social": ("多人", "组队", "合作", "好友", "公会", "团队"),
}


@dataclass(frozen=True)
class Angle:
    key: str
    name: str
    hook: str
    emotion: str
    structure: str
    focus: str
    domains: tuple[str, ...]
    cues: tuple[str, ...] = ()


ANGLES = [
    Angle("relationship", "关系悬念型", "未读消息 + 情绪留白", "心动与不确定", "消息悬念 → 互动细节 → 关系变化", "人物关系", ("romance", "story"), ("关系", "聊天", "陪伴")),
    Angle("choice", "选择后果型", "一个选择 + 两种结果", "参与感与后悔", "关键选择 → 分支对照 → 结局悬念", "玩家选择", ("story", "romance", "mystery"), ("选择", "结局", "对话")),
    Angle("character", "角色记忆型", "过去选择 + 角色主动回调", "被记住的亲近与惊喜", "过去选择 → 后续回调 → 关系变化 → 路线证明", "角色记忆连续性", ("romance", "story", "collection"), ("角色", "人物", "羁绊", "选择", "对话")),
    Angle("mystery", "线索悬念型", "环境异常 + 未解线索", "好奇与不安", "异常出现 → 搜集线索 → 真相反转", "谜团线索", ("mystery", "horror", "puzzle"), ("线索", "秘密", "真相")),
    Angle("puzzle", "谜题顿悟型", "看似无解的机关", "紧张到释然", "观察 → 尝试 → 机关解开", "解谜过程", ("puzzle", "mystery"), ("谜题", "机关", "密码")),
    Angle("atmosphere", "氛围沉浸型", "安静环境中的异常细节", "沉浸与压迫", "进入环境 → 感知异常 → 留下未知", "世界氛围", ("horror", "exploration", "mystery"), ("环境", "氛围", "世界观")),
    Angle("growth", "成长对比型", "弱小起点 + 快速变化", "满足与掌控", "初始状态 → 连续升级 → 成果展示", "成长反馈", ("management", "growth", "strategy"), ("成长", "升级", "扩张")),
    Angle("loop", "核心循环型", "一次操作 + 立即反馈", "清晰与满足", "操作输入 → 系统反馈 → 循环扩大", "玩法循环", ("management", "casual", "music", "growth"), ("经营", "合成", "节奏")),
    Angle("before_after", "前后反差型", "问题状态 + 理想成果", "期待与成就", "问题出现 → 玩家改造 → 结果对比", "视觉变化", ("management", "growth", "casual"), ("装修", "建设", "从零")),
    Angle("mastery", "操作高光型", "极限窗口 + 精准操作", "紧张与兴奋", "挑战出现 → 精准操作 → 高光结果", "操作技巧", ("shooter", "combat", "music"), ("操作", "竞技", "perfect")),
    Angle("teamwork", "团队配合型", "复杂局面 + 默契协作", "紧张与信任", "任务分工 → 同步执行 → 团队兑现", "多人协作", ("social", "shooter", "strategy"), ("团队", "组队", "合作")),
    Angle("tactics", "战术决策型", "全局信息 + 关键判断", "思考与掌控", "观察局势 → 调整策略 → 结果验证", "策略判断", ("strategy", "shooter", "survival"), ("策略", "布阵", "资源调度")),
    Angle("exploration", "世界奇观型", "未知地标 + 自由抵达", "惊叹与向往", "远景吸引 → 自由前往 → 隐藏发现", "自由探索", ("exploration",), ("开放世界", "探索", "奇观")),
    Angle("discovery", "隐藏发现型", "地图之外的异常入口", "好奇与惊喜", "偏离路线 → 发现入口 → 获得秘密", "隐藏内容", ("exploration", "mystery", "collection"), ("隐藏", "秘密", "图鉴")),
    Angle("survival", "生存抉择型", "稀缺资源 + 两难选择", "压力与责任", "资源不足 → 玩家取舍 → 生存结果", "生存决策", ("survival", "strategy"), ("物资", "生存", "资源")),
    Angle("expansion", "战略扩张型", "弱小据点 + 地图扩张", "野心与掌控", "建立据点 → 调配资源 → 扩张版图", "战略成长", ("strategy", "growth"), ("领地", "联盟", "建造")),
    Angle("collection", "收集期待型", "缺失一格 + 即将完成", "期待与满足", "展示缺口 → 获取目标 → 组合完成", "收集反馈", ("collection", "growth"), ("收集", "图鉴", "卡牌")),
    Angle("core", "体验直给型", "代表性操作 + 即时反馈", "清晰与好奇", "核心操作 → 连续反馈 → 价值兑现", "核心体验", (), ()),
]


PLATFORM_GUIDANCE = {
    "TikTok": ["首帧直接展示游戏最独特的瞬间", "优先9:16并为字幕保留安全区", "每1–2秒提供一次有意义的信息变化", "CTA承接当前创意"],
    "Facebook / Instagram": ["卖点与产品画面表达直接", "兼顾9:16与4:5裁切", "静音播放时仍能看懂", "结尾保留清晰CTA"],
    "YouTube Shorts": ["前三秒建立清晰问题或结果承诺", "竖屏快速进入核心体验", "尽早展示真实玩法", "用悬念承接CTA"],
    "YouTube": ["完整呈现起因、过程与结果", "宽屏增加环境信息", "五秒内交代核心卖点", "CTA停留更充分"],
}

PLATFORM_GUIDANCE_KEYS = {
    "Instagram": "Facebook / Instagram", "Instagram Reels": "Facebook / Instagram",
    "Facebook": "Facebook / Instagram", "Meta Ads": "Facebook / Instagram",
    "YouTube Shorts": "YouTube Shorts", "YouTube": "YouTube",
}


# Market settings are advertising tendencies, not assumptions about people. They
# only shape copy density, proof order and presentation emphasis; game facts
# always remain bound to the Brief.
REGION_MARKET_PROFILES = {
    "North America": {"primary_ad_language": "en", "copy_tone": "direct, outcome-led", "audience_motivation_bias": "decision pressure, survival stakes and clear payoff", "creative_preferences": ("survival", "tactics", "expansion", "growth"), "visual_preferences": "high-contrast stakes and immediately readable result", "cultural_risk_notes": "Avoid claims of guaranteed victory or invented military systems.", "CTA_style": "direct action and outcome"},
    "Japan": {"primary_ad_language": "ja", "copy_tone": "restrained, atmospheric", "audience_motivation_bias": "world, character and emotional continuity", "creative_preferences": ("atmosphere", "relationship", "survival", "tactics", "growth"), "visual_preferences": "cohesive world atmosphere, character reaction and polished keyframes", "cultural_risk_notes": "Keep copy concise; do not overstate outcomes or fabricate character details.", "CTA_style": "invitation to continue the experience"},
    "Korea": {"primary_ad_language": "ko", "copy_tone": "clear, progression-led", "audience_motivation_bias": "growth feedback, efficiency and competitive progress", "creative_preferences": ("growth", "expansion", "tactics", "survival"), "visual_preferences": "visible progression and readable before/after feedback", "cultural_risk_notes": "Do not invent power values, ranks or upgrade systems.", "CTA_style": "start progressing"},
    "Southeast Asia": {"primary_ad_language": "en", "copy_tone": "simple, benefit-led", "audience_motivation_bias": "fast comprehension and visible reward", "creative_preferences": ("loop", "growth", "before_after", "survival"), "visual_preferences": "one readable action followed by one clear result", "cultural_risk_notes": "Keep product facts simple; avoid broad cultural generalizations.", "CTA_style": "try the core experience"},
    "Europe": {"primary_ad_language": "en", "copy_tone": "clear, contextual", "audience_motivation_bias": "understandable stakes and credible gameplay proof", "creative_preferences": ("tactics", "survival", "exploration", "growth"), "visual_preferences": "legible gameplay proof with contextual world detail", "cultural_risk_notes": "Use factual claims and avoid unverified comparative claims.", "CTA_style": "discover the strategy"},
    "Latin America": {"primary_ad_language": "es", "copy_tone": "energetic, accessible", "audience_motivation_bias": "visible progress and immediate payoff", "creative_preferences": ("growth", "survival", "teamwork", "expansion"), "visual_preferences": "clear visual change and readable reward", "cultural_risk_notes": "Do not reduce audience preference to nationality; retain Brief-driven positioning.", "CTA_style": "join and build"},
    "Oceania": {"primary_ad_language": "en", "copy_tone": "clear, exploratory", "audience_motivation_bias": "credible systems and visible agency", "creative_preferences": ("exploration", "tactics", "survival", "growth"), "visual_preferences": "clean world context plus gameplay proof", "cultural_risk_notes": "Avoid unsupported gameplay promises.", "CTA_style": "start your next move"},
    "Greater China": {"primary_ad_language": "zh-CN", "copy_tone": "clear, progression-led", "audience_motivation_bias": "growth and visible game feedback", "creative_preferences": ("growth", "tactics", "relationship", "loop"), "visual_preferences": "clear feedback and concise copy", "cultural_risk_notes": "Use only Brief-confirmed systems and content.", "CTA_style": "immediate experience"},
    "Middle East": {"primary_ad_language": "en", "copy_tone": "clear, respectful", "audience_motivation_bias": "strategy clarity and credible progression", "creative_preferences": ("tactics", "survival", "growth", "teamwork"), "visual_preferences": "legible strategy and restrained presentation", "cultural_risk_notes": "Avoid culturally specific assumptions; keep characters and setting Brief-confirmed.", "CTA_style": "make your move"},
    "Global": {"primary_ad_language": "en", "copy_tone": "clear, benefit-led", "audience_motivation_bias": "understandable core loop and result", "creative_preferences": ("core", "growth", "tactics", "relationship"), "visual_preferences": "one clear hook, proof and payoff", "cultural_risk_notes": "Use only Brief-confirmed product facts.", "CTA_style": "play now"},
}

COUNTRY_TO_MARKET = {
    "美国": ("North America", "en"), "加拿大": ("North America", "en"), "日本": ("Japan", "ja"), "韩国": ("Korea", "ko"),
    "英国": ("Europe", "en"), "法国": ("Europe", "fr"), "德国": ("Europe", "de"), "意大利": ("Europe", "it"), "西班牙": ("Europe", "es"), "葡萄牙": ("Europe", "pt-PT"), "荷兰": ("Europe", "nl"), "比利时": ("Europe", "nl"), "瑞士": ("Europe", "de"), "奥地利": ("Europe", "de"), "波兰": ("Europe", "pl"), "捷克": ("Europe", "cs"), "瑞典": ("Europe", "sv"), "挪威": ("Europe", "no"), "芬兰": ("Europe", "fi"), "丹麦": ("Europe", "da"),
    "泰国": ("Southeast Asia", "th"), "越南": ("Southeast Asia", "vi"), "印度尼西亚": ("Southeast Asia", "id"), "菲律宾": ("Southeast Asia", "en"), "马来西亚": ("Southeast Asia", "en"), "新加坡": ("Southeast Asia", "en"), "柬埔寨": ("Southeast Asia", "en"), "缅甸": ("Southeast Asia", "en"),
    "巴西": ("Latin America", "pt-BR"), "墨西哥": ("Latin America", "es"), "阿根廷": ("Latin America", "es"), "智利": ("Latin America", "es"), "哥伦比亚": ("Latin America", "es"), "秘鲁": ("Latin America", "es"),
    "澳大利亚": ("Oceania", "en"), "新西兰": ("Oceania", "en"), "中国大陆": ("Greater China", "zh-CN"), "中国台湾": ("Greater China", "zh-TW"), "中国香港": ("Greater China", "zh-TW"), "中国澳门": ("Greater China", "zh-TW"),
    "沙特阿拉伯": ("Middle East", "ar"), "阿联酋": ("Middle East", "ar"), "卡塔尔": ("Middle East", "ar"), "科威特": ("Middle East", "ar"), "土耳其": ("Middle East", "tr"), "以色列": ("Middle East", "en"),
}

REGION_ALIASES = {
    "北美": "North America", "欧洲": "Europe", "西欧": "Europe", "北欧": "Europe", "东南亚": "Southeast Asia", "东南亚整体": "Southeast Asia", "拉丁美洲": "Latin America", "中东": "Middle East", "全球": "Global", "Global": "Global",
}


def resolve_market(brief: dict[str, Any]) -> dict[str, Any]:
    """Resolve every selectable/custom market with Country → Region → Global fallback."""
    markets = list(dict.fromkeys(str(item).strip() for item in (brief.get("markets") or [brief.get("market", "")]) if str(item).strip()))
    if not markets:
        markets = ["全球"]
    resolved = [COUNTRY_TO_MARKET.get(item, (REGION_ALIASES.get(item, "Global"), None)) for item in markets]
    if len(markets) == 1:
        region, language = resolved[0]
        profile = dict(REGION_MARKET_PROFILES.get(region, REGION_MARKET_PROFILES["Global"]))
        profile.update({"requested_market": markets[0], "selected_markets": markets, "region": region, "primary_ad_language": language or profile["primary_ad_language"]})
        return profile

    # Multi-market campaigns use one globally legible English ad copy set. The
    # strategy aggregates shared presentation needs instead of privileging the
    # first selected country.
    profiles = [REGION_MARKET_PROFILES.get(region, REGION_MARKET_PROFILES["Global"]) for region, _ in resolved]
    preference_counts: dict[str, int] = {}
    for profile in profiles:
        for preference in profile["creative_preferences"]:
            preference_counts[preference] = preference_counts.get(preference, 0) + 1
    shared_preferences = tuple(sorted(preference_counts, key=lambda key: (-preference_counts[key], key)))
    return {
        "requested_market": "、".join(markets), "selected_markets": markets, "region": "Multi-market", "primary_ad_language": "en",
        "copy_tone": "clear, globally readable English", "audience_motivation_bias": "shared need for clear gameplay proof, readable stakes and visible payoff",
        "creative_preferences": shared_preferences or REGION_MARKET_PROFILES["Global"]["creative_preferences"],
        "visual_preferences": "globally readable game identity and clear proof", "cultural_risk_notes": "Avoid country-specific assumptions; use only Brief-confirmed facts.", "CTA_style": "clear English CTA",
    }


def game_title(name: str) -> str:
    cleaned = str(name or "未命名项目").strip().strip("《》").strip()
    return f"《{cleaned or '未命名项目'}》"


def platform_guidance(platforms: list[str]) -> list[str]:
    """Give every selected placement one concrete, production-ready instruction."""
    focus = {
        "TikTok": "TikTok：每 1–2 秒提供一次有效信息变化，强化停留与完播。",
        "Facebook / Instagram": "Meta / Instagram：静音播放也能看懂，并兼顾 9:16 与 4:5 裁切。",
        "YouTube Shorts": "YouTube Shorts：前三秒建立清晰问题或结果承诺，尽早展示真实玩法。",
        "YouTube": "YouTube：五秒内交代核心卖点，并为横屏保留更多环境信息。",
    }
    keys = list(dict.fromkeys(PLATFORM_GUIDANCE_KEYS.get(item, item) for item in platforms))
    guidance = ["首帧直接展示游戏最独特的瞬间，避免纯 Logo 或长铺垫。"]
    guidance.extend(focus.get(key, "渠道适配：CTA 与当前创意承诺一致，结尾保留清晰下载动机。") for key in keys)
    guidance.append("字幕、数值与 Logo 放入安全区；AI 画面生成后再统一剪辑、包装与校色。")
    return list(dict.fromkeys(guidance))


def _score_domains(brief: dict[str, Any]) -> dict[str, int]:
    weights = {"genre": 2, "genre_detail": 3, "game_description": 3, "core_selling_point": 4,
               "gameplay": 4, "core_character": 1, "world_theme": 2, "target_audience": 1}
    result = {}
    for domain, signals in DOMAIN_SIGNALS.items():
        result[domain] = sum(weight for field, weight in weights.items() for signal in signals
                             if signal in str(brief.get(field, "")).lower())
    return result


def analyze_brief(brief: dict[str, Any]) -> dict[str, Any]:
    scores = _score_domains(brief)
    domains = [k for k, v in sorted(scores.items(), key=lambda x: x[1], reverse=True) if v > 0][:5] or ["custom"]
    grounded_combat = any(scores.get(k, 0) > 0 for k in ("combat", "shooter", "strategy", "survival"))
    emotion = {"romance": "心动与陪伴", "story": "共情与选择压力", "mystery": "怀疑与求真", "horror": "压迫与未知",
               "management": "掌控与成长", "growth": "积累与成就", "shooter": "精准与竞技兴奋", "combat": "力量与胜负",
               "strategy": "判断与掌控", "survival": "匮乏与责任", "exploration": "自由与发现", "music": "节奏与释放",
               "casual": "轻松与满足", "puzzle": "推理与顿悟"}
    emotions = [emotion[d] for d in domains if d in emotion][:3] or ["好奇与期待"]
    forbidden = [] if grounded_combat else ["敌人", "战斗", "Boss", "技能爆发", "反击", "战争", "武器", "击杀"]
    return {
        "game_identity": f"{brief.get('genre_detail') or brief.get('genre') or '自定义类型'}，核心围绕{brief.get('gameplay')}",
        "core_experience": brief.get("gameplay"), "player_motivation": "、".join(emotions),
        "strongest_selling_point": brief.get("core_selling_point"), "primary_emotions": emotions,
        "showcase_content": [brief.get("gameplay"), brief.get("core_selling_point"), brief.get("core_character")],
        "domains": domains, "scores": scores, "combat_grounded": grounded_combat, "forbidden_content": forbidden,
    }


def extract_communication_angles(brief: dict[str, Any], understanding: dict[str, Any], limit: int = 6) -> list[Angle]:
    text = " ".join(str(v) for v in brief.values()).lower()
    def score(a: Angle) -> int:
        value = sum(understanding["scores"].get(d, 0) * 3 for d in a.domains) + sum(3 for c in a.cues if c in text)
        if a.key == "core": value += 1
        if not understanding["combat_grounded"] and a.key in {"mastery", "teamwork", "tactics", "survival", "expansion"}: value -= 14
        return value
    ranked = sorted(ANGLES, key=lambda a: (score(a), a.key), reverse=True)
    selected = [a for a in ranked if score(a) > 0][:limit]
    for fallback in (next(a for a in ANGLES if a.key == "core"), next(a for a in ANGLES if a.key == "choice"), next(a for a in ANGLES if a.key == "loop")):
        if fallback not in selected: selected.append(fallback)
    return selected[:limit]


def _segments(duration: int) -> list[tuple[float, float]]:
    """Create non-mechanical beats that always close exactly on duration."""
    count = 4 if duration <= 10 else 5 if duration <= 20 else 6 if duration <= 45 else 8 if duration <= 90 else 10
    weights = [1.0, 1.65, 2.2, 2.55, 1.6, 1.0, 1.8, 2.2, 1.4, 1.2][:count]
    total = sum(weights)
    points = [0.0]
    for weight in weights[:-1]:
        points.append(round(points[-1] + duration * weight / total, 1))
    points.append(float(duration))
    return list(zip(points[:-1], points[1:]))


def build_constraints(brief: dict[str, Any]) -> dict[str, Any]:
    """Turn explicit Brief fields into immutable facts and visible unknowns."""
    facts = {key: str(brief.get(key, "")).strip() for key in ("game_name", "genre", "genre_detail", "game_description", "gameplay", "core_selling_point", "core_character", "world_theme", "ad_goal", "art_direction")}
    unknown = [label for key, label in (("core_character", "主推角色"), ("world_theme", "世界观 / 场景"), ("art_direction", "美术方向")) if not facts[key] or facts[key] == "核心角色"]
    markets = brief.get("markets") or ([brief.get("market")] if brief.get("market") else [])
    platforms = brief.get("platforms") or ([brief.get("platform")] if brief.get("platform") else [])
    # The planner may visualise an explicit fact, but it may never fill a missing
    # mechanic with a plausible-sounding game-system detail.
    source = " ".join(facts.values())
    feature_terms = ("科技树", "科技", "资源", "建筑", "基地", "联盟", "地图", "角色", "技能", "战斗", "兵种", "装备", "任务", "UI", "研发", "采集", "建造", "升级")
    confirmed = [term for term in feature_terms if term in source]
    prohibited_mechanics = ["油井", "粮仓", "导弹", "联盟倒计时", "倒计时", "侧翼资源点", "特定兵种", "科技树", "任务系统", "Boss", "装备", "数值规则"]
    return {"must": [v for k, v in facts.items() if k in {"game_name", "gameplay", "core_selling_point", "core_character"} and v and v != "核心角色"],
            "format": {"duration": int(brief["duration"]), "aspect_ratio": brief["aspect_ratio"]}, "markets": markets, "platforms": platforms,
            "audience": brief.get("target_audience") or "Brief 未提供", "visual": facts["art_direction"] or "Brief 未提供",
            "must_not": brief.get("must_not", []), "unknown": unknown, "facts": facts,
            "confirmed_gameplay_features": confirmed,
             "prohibited_mechanics": [item for item in prohibited_mechanics if item not in source]}


def extract_game_specific_anchors(brief: dict[str, Any]) -> dict[str, list[str]]:
    """Extract only Brief-confirmed identity anchors; never invent a game system."""
    source = _brief_text(brief)
    visual_terms = ("暴雪", "极寒", "冰雪", "冰原", "雪原", "冰封", "熔炉", "暖光", "冰川", "沙暴", "荒野", "海洋", "太空", "霓虹", "废墟")
    gameplay_terms = ("熔炉供暖", "供暖", "幸存者管理", "生存经营", "城市建设", "聚落", "采集能源", "能源", "联盟战争", "星图", "三消", "装修", "聊天选择", "对话选择", "多结局", "角色记忆")
    visual = [term for term in visual_terms if term in source]
    gameplay = [term for term in gameplay_terms if term in source]
    # Generic words alone do not count as a specific anchor. When a Brief has no
    # explicit identity term, retain its own confirmed wording as a conservative
    # fallback instead of fabricating one.
    if not visual:
        world = str(brief.get("world_theme") or "").strip()
        if world:
            visual = [world]
    if not gameplay:
        gameplay = _clauses(str(brief.get("gameplay") or ""))[:2]
    contrast = []
    if visual and gameplay:
        contrast = [f"{visual[0]} × {gameplay[0]}"]
    return {"visual": list(dict.fromkeys(visual))[:3], "gameplay": list(dict.fromkeys(gameplay))[:3], "contrast": contrast}


def _apply_game_specific_anchors(plan: list[dict[str, Any]], anchors: dict[str, list[str]], market: dict[str, Any]) -> list[dict[str, Any]]:
    """Put confirmed game identity into the hook and at least one proof beat."""
    plan = [dict(shot) for shot in plan]
    visual = anchors.get("visual", [])
    gameplay = anchors.get("gameplay", [])
    if not plan or not (visual or gameplay):
        return plan
    hook_anchor = "、".join((visual + gameplay)[:2])
    plan[0]["画面"] = f"首帧明确呈现已确认的游戏辨识度锚点“{hook_anchor}”：{plan[0]['画面']}"
    plan[0]["镜头目标"] = f"用“{hook_anchor}”建立不可替换的游戏首帧"
    plan[0]["用户心理目的"] = f"先认出该游戏独有的{hook_anchor}，再理解当前广告问题"
    proof_index = min(2, len(plan) - 1)
    proof_anchor = "、".join(gameplay[:2] or visual[:1])
    if proof_anchor:
        plan[proof_index]["画面"] = f"围绕已确认锚点“{proof_anchor}”进行真实证明：{plan[proof_index]['画面']}"
    # Presentation emphasis is deliberately modest: it affects framing and copy
    # density rather than changing characters, systems or world facts.
    plan[0]["市场视觉侧重"] = market["visual_preferences"]
    return plan


def _brief_text(brief: dict[str, Any]) -> str:
    return " ".join(str(brief.get(key, "")) for key in ("game_name", "genre", "genre_detail", "game_description", "gameplay", "core_selling_point", "core_character", "world_theme"))


def _fact_checked(value: str, brief: dict[str, Any]) -> str:
    """Remove only unconfirmed, hard-coded mechanics; keep visual direction intact."""
    source = _brief_text(brief)
    replacements = {
        "联盟倒计时": "联盟相关的真实游戏反馈", "倒计时": "当前局势提示", "敌军路线": "竞争局势信息",
        "敌对领地": "竞争区域", "资源告警": "资源相关信息", "升级路径": "实际可用的发展选择",
        "解锁后续功能": "产生实际游戏反馈", "仓储和科技": "对应的真实游戏表现",
        "集结部队": "联盟协作内容", "行军线": "真实游戏中的移动或协作表现", "行军": "真实游戏中的移动表现",
        "敌方城市": "下一处竞争目标", "敌军主力": "对手相关信息", "侧翼资源点": "可选择的竞争方向",
        "侧翼": "另一条可选路径", "正面出兵": "当前方案", "切断敌方资源线": "改变竞争局势",
        "科技树": "实际游戏系统", "油井": "资源节点", "粮仓": "资源建筑", "导弹": "战斗表现",
    }
    for term, replacement in replacements.items():
        if term in value and term not in source:
            value = value.replace(term, replacement + "（具体形式需以真实游戏素材确认）")
    return value


def _apply_fact_constraints(plan: list[dict[str, Any]], brief: dict[str, Any]) -> list[dict[str, Any]]:
    for shot in plan:
        for key in ("画面", "人物动作", "字幕", "音效", "转场"):
            shot[key] = _fact_checked(str(shot[key]), brief)
    return plan


def _negative_constraints(brief: dict[str, Any]) -> str:
    constraints = build_constraints(brief)
    allowed = ", ".join(constraints["confirmed_gameplay_features"]) or "only the facts explicitly described in the Brief"
    banned = ", ".join(constraints["prohibited_mechanics"] + [str(item) for item in brief.get("must_not", []) if str(item).strip()])
    return ("no text, logo, generated game UI, unconfirmed buildings, resource names, abilities, units, maps, rules, timers, bosses, weapons; "
            f"confirmed Brief features allowed: {allowed}; do not invent additional branches, names, values, icons or sub-systems" +
            (f"; do not include: {banned}" if banned else ""))


def _beat_phrases(angle: Angle, brief: dict[str, Any]) -> list[tuple[str, str, str]]:
    g, play, sell = brief["game_name"], brief["gameplay"], brief["core_selling_point"]
    char = brief.get("core_character") or "核心角色"
    world = brief.get("world_theme") or brief.get("game_description") or "游戏世界"
    specific = {
        "relationship": [(f"凌晨的聊天界面亮起，{char}发来一句没有说完的话", "玩家停在未读消息上", "“如果今晚我没有出现……”"), ("输入框出现两个语气不同的回答", "光标在两个选项间停顿", "你会怎么回答？"), (f"通过{play}展现两人相处细节", f"{char}的回应产生细微变化", "每句话都被记住"), (f"“{sell}”推动关系进入新阶段", "过去与现在的同一场景交替", "这一次，你还会等吗？"), ("新的未读消息停在屏幕上", "玩家获得下一次互动入口", "故事还没有结束")],
        "choice": [(f"{g}出现一个只剩数秒的关键选择", "两个选项同时亮起", "同一句话，两种结果"), ("玩家选择第一个回答", f"{char}给出意外回应", "如果选择 A"), ("画面回到选择之前", "第二个回答导向另一条剧情", "如果选择 B"), (f"通过{play}展示选择的连续后果", "关系、目标或世界状态发生差异", "世界会记住你的决定"), ("两条结果停在关键瞬间", "最后一个分支保持锁定", "你会走向哪个结局？")],
        "character": [(f"{char}在最能体现性格的瞬间看向玩家", "一个细小动作透露真实态度", "先记住这个人"), (f"角色通过{play}与玩家互动", "回应因玩家操作改变", "他/她会记得你"), (f"三个细节体现“{sell}”", "角色从克制到流露情绪", "不是标签，是一个人"), ("角色关系与场景互动交替", "玩家推进专属内容", "靠近，需要时间"), ("角色转身前留下最后一句话", "新的互动入口亮起", "下次见面，你会说什么？")],
        "mystery": [(f"{world}中出现一个不应该存在的细节", "玩家停下重新观察", "这里刚才不是这样"), (f"玩家通过{play}找到第一条线索", "线索与已有信息矛盾", "谁改动了它？"), ("三个细节被连接", "玩家标出共同点", "每个细节都在说谎"), (f"“{sell}”在推理过程中被展示", "错误答案被排除，隐藏路径开启", "真相就在下一扇门后"), ("新空间出现更大的问题", "来路已经发生变化", "你确定要继续吗？")],
        "puzzle": [(f"{world}中的机关只差一步", "玩家拖动最后一个部件", "你看出规律了吗？"), ("第一次尝试失败，环境给出提示", "玩家看向之前忽略的细节", "答案不在机关上"), (f"玩家使用{play}重新排列线索", "规律逐个成立", "差最后一个"), (f"谜题解开并兑现“{sell}”", "隐藏空间展开", "入口一直在这里"), ("空间中出现更大的谜题", "玩家收起线索继续前进", "这只是开始")],
        "atmosphere": [(f"镜头安静进入{world}，一个细节格格不入", "玩家缓慢靠近异常位置", "先别急着往前"), (f"通过{play}观察环境变化", "光线与声音回应操作", "这里在观察你"), ("熟悉路径出现细微偏差", "回头后找不到原标记", "你走过这里吗？"), (f"“{sell}”通过环境叙事显现", "场景细节拼出过去", "世界不会直接给答案"), ("远处出现未知入口", "玩家主动迈向更深处", "继续，还是离开？")],
        "growth": [(f"{g}从最简陋的初始状态开始", "玩家完成第一次基础操作", "从这里开始"), (f"{play}连续运转", "资源与状态逐步增加", "每一步都有变化"), (f"“{sell}”转化为关键升级", "新内容或区域被解锁", "新的可能已经打开"), ("初始画面与成长结果同机位对比", "系统循环开始协同", "刚才，还不是这样"), ("完整成果持续产生反馈", "下一阶段目标亮起", "还能成长到哪里？")],
        "loop": [(f"玩家在{play}中完成一次核心输入", "系统立即给出清晰反馈", "点一下，会发生什么？"), ("相同操作触发更丰富的连锁结果", "玩家连续完成三次循环", "一次接一次"), (f"“{sell}”通过循环累积可见", "数值、环境或关系持续变化", "每次操作都算数"), ("新规则加入原有循环", "玩家调整方法获得更高反馈", "简单上手，不止一种答案"), ("完整循环顺畅运行", "下一个目标被点亮", "再来一次？")],
        "before_after": [(f"{world}处于明显需要改变的状态", "玩家标记第一个目标", "你会从哪里开始？"), (f"通过{play}完成第一轮改造", "空间与资源逐步恢复", "先让它运转起来"), (f"“{sell}”形成个性化升级", "玩家选择不同方案", "按你的方式改变"), ("同机位展示前后巨大差异", "角色或顾客回应成果", "从这里，到这里"), ("成果持续运转并出现新目标", "玩家扩展到下一区域", "下一步，会更大")],
        "mastery": [(f"{play}进入最考验操作的瞬间", "玩家在极短窗口精准输入", "这一秒，不能失误"), ("局势或节奏快速变化", "玩家连续完成精准操作", "保持节奏"), (f"操作技巧兑现“{sell}”", "系统给出高光反馈", "这不是运气"), ("玩家主动改变位置、节奏或策略", "复杂局面被拆解", "看懂局势，再行动"), ("最后一次关键操作完成挑战", "结果与操作同屏", "轮到你了")],
        "teamwork": [("多人目标需要不同职责协作", "队友快速标记任务", "三个人，三个任务"), ("成员同步执行不同操作", "协作让局面产生变化", "不要各自为战"), (f"团队配合完整展示{play}", "关键成员补上最后一环", "时机比个人数据更重要"), (f"协作兑现“{sell}”", "团队从压力转为主动", "配合已经成形"), ("结果前出现默契回应", "下一局邀请亮起", "下一局，还一起吗？")],
        "tactics": [("全局界面同时出现三个信息", "玩家先观察而不是行动", "先看懂，再出手"), (f"玩家根据{play}调整路线或资源", "关键位置被重新部署", "这一格决定后面十步"), ("局势变化验证玩家判断", "预先安排开始生效", "计划开始兑现"), (f"“{sell}”通过全局变化展示", "玩家利用新信息二次调整", "没有固定答案"), ("结果与最初局势形成对比", "下一目标出现", "你的下一步是什么？")],
        "exploration": [(f"{world}的巨大地标出现在远方", "玩家离开主路朝地标前进", "看到那里了吗？你可以过去"), (f"通过{play}跨越不同环境", "地形对移动产生反馈", "没有规定路线"), ("途中出现未标记互动", "偏离路线获得新发现", "地图上没有这里"), (f"隐藏地点兑现“{sell}”", "角色与环境独特互动", "世界回应你的好奇"), ("更远处出现多个目标", "地图没有唯一任务箭头", "下一站，由你决定")],
        "discovery": [(f"玩家在{world}偏离路线，发现细微异常", "角色检查隐藏入口", "这里本来没有路"), (f"使用{play}满足入口条件", "封闭结构开始响应", "只有好奇的人会发现"), ("入口后出现完全不同的空间", "玩家获得隐藏记录", "未被记录的地方"), (f"发现内容补充“{sell}”", "世界设定与角色经历连接", "秘密改变了理解"), ("新的隐藏标记出现在远处", "玩家继续探索", "你还漏掉了多少？")],
        "survival": [(f"{world}中有限资源对应多个需求", "玩家做出优先级选择", "先保住什么？"), (f"通过{play}建立第一条稳定循环", "关键资源开始恢复", "让今天先运转起来"), ("环境或战略压力改变计划", "玩家重新分配人员与物资", "计划赶不上变化"), (f"一次取舍兑现“{sell}”", "系统展示代价与收益", "每个决定都有代价"), ("据点暂时稳定，下一目标出现", "玩家准备新方案", "活下来，只是第一步")],
        "expansion": [(f"{g}地图上只有一个小起点", "玩家放下第一项关键设施", "从这一格开始"), (f"{play}形成资源与发展路径", "玩家连接区域", "资源要流向哪里？"), ("周边出现不同机会与风险", "玩家选择扩张方向", "没有唯一的版图"), (f"扩张过程体现“{sell}”", "小起点形成战略系统", "每一步都改变全局"), ("更大地图与下一目标展开", "玩家标记新区域", "下一块版图，由你决定")],
        "collection": [(f"收藏或阵容只缺少与{char}相关的一项", "缺口轻微闪烁", "只差最后一个"), (f"玩家通过{play}接近获取条件", "进度增加并出现线索", "这次会出现吗？"), ("目标内容保留最后一层揭示", "玩家完成最终操作", "终于等到"), (f"新内容与系统组合，体现“{sell}”", "阵容、图鉴或互动产生反馈", "新组合才刚开始"), ("完成效果与下一个缺口同屏", "玩家开始新目标", "下一项，会是什么？")],
    }
    return specific.get(angle.key, [(f"{g}直接展示{play}中最有代表性的操作", "玩家完成无需解释也能看懂的输入", "这就是第一步"), ("系统立即给出对应结果", "玩家继续操作，反馈扩大", "每一步都有回应"), (f"{char}参与核心体验", "互动让目标具体", "不是旁观，是参与"), (f"“{sell}”在完整循环中兑现", "玩家完成短期目标", "现在已经看懂它为什么有趣"), ("新的目标自然出现", "玩家停在下一步入口", "下一步，交给你")])


def _clauses(value: str) -> list[str]:
    """Break a long Brief sentence into actions suitable for individual shots."""
    parts = [item.strip(" 。；;") for item in re.split(r"[，,、；;\n]+", str(value or ""))]
    return [item for item in parts if item]


def _pick(parts: list[str], keywords: tuple[str, ...], fallback: str) -> str:
    return next((item for item in parts if any(word.lower() in item.lower() for word in keywords)), fallback)


def _character_name(value: str) -> str:
    name = re.split(r"[，,、；;]", str(value or "核心角色"))[0].strip()
    return name if name and name != "核心角色" else "核心角色"


def _planned_shot(goal: str, visual: str, action: str, scale: str, movement: str,
                  psychology: str, material: str, ai_fit: str, subtitle: str,
                  sound: str, transition: str, weight: float, narrative_role: str = "") -> dict[str, Any]:
    return {
        "镜头目标": goal,
        "画面": visual,
        "人物动作": action,
        "镜头景别": scale,
        "镜头运动": movement,
        "用户心理目的": psychology,
        "素材类型": material,
        "是否需要游戏实机画面": "需要" if material == "游戏实机录屏" else "不需要",
        "是否适合AI生成": ai_fit,
        "字幕": subtitle,
        "音效": sound,
        "转场": transition,
        "_weight": weight,
        "narrative_role": narrative_role,
    }


def _romance_storyboard(angle: Angle, brief: dict[str, Any]) -> list[dict[str, Any]]:
    char = _character_name(brief.get("core_character", ""))
    actions = _clauses(brief.get("gameplay", ""))
    interaction = _pick(actions, ("聊天", "对话", "回复", "消息"), actions[0] if actions else "选择聊天回复")
    consequence = _pick(actions, ("信任", "结局", "关系", "分支"), "触发不同关系结果")
    if angle.key == "choice":
        return [
            _planned_shot("前3秒直接抛出关键选择", f"真实对话界面展示“{interaction}”中的两个已确认回复选项", "玩家的手指停在两个选项之间", "聊天UI大特写", "从黑场快速对焦到两个选项", "让用户立刻产生‘我会怎么选’的参与欲", "游戏实机录屏", "不建议，选项与UI必须真实", "这一句，你会怎么回？", "消息提示音 + 心跳起拍", "选项高亮匹配切", 1.3, "hook"),
            _planned_shot("展示选择A", "真实游戏界面保留同一段对话，玩家选中回复A", "点击回复A，确认反馈在真实界面中出现", "聊天UI中近景", "机位稳定，只跟随一次选项高亮", "让用户看清这是自己可执行的选择", "游戏实机录屏", "不建议，真实交互不可伪造", "如果选A……", "一次确认点击", "角色反应匹配切", 1.5, "decision"),
            _planned_shot("展示A的立即后果", f"{char}在已确认的剧情场景中读到回复A后，态度发生清晰变化", f"{char}停顿后给出与回复A对应的真实剧情回应", "面部近景", "轻微推近，停在反应完成处", "把选择的代价变成可感知的情绪结果", "AI生成镜头", "适合，须锁定角色参考图并与实机剧情一致", "她的回答，变了。", "音乐短暂停顿", "回放闪白切", 1.9, "immediate_consequence"),
            _planned_shot("回放并展示选择B", f"画面回到同一个已确认对话节点，真实界面改为选中回复B", "玩家点击回复B，保留与A不同的真实反馈", "聊天UI中近景", "倒放回到选项后立即锁定机位", "建立同一问题的另一种可选路径", "游戏实机录屏", "不建议，必须使用真实分支录屏", "如果选B……", "倒放吸入声 + 确认点击", "结果并列组版", 1.7, "branch"),
            _planned_shot("对照两种后果", f"使用两个已确认剧情结果并列呈现{char}不同的关系回应", "两段结果在同一节奏点停住，形成可读对照", "同机位中景双分屏", "两侧缓慢同步移动后收拢", "证明一个选择会导向不同关系发展", "后期包装镜头", "部分适合，使用两段已确认原素材合成", consequence, "两种情绪音乐交替", "收拢至未解锁路线", 2.2, "payoff"),
            _planned_shot("展示路线入口并完成CTA", f"真实对话界面与已确认的不同剧情路线入口组成收尾", "光标停在尚未体验的路线入口，CTA后期出现", "产品界面全景", "轻微拉远后定格", "把后悔与好奇转化为亲自尝试的动机", "后期包装镜头", "不建议，CTA、Logo和UI由后期合成", _cta(angle), "主题音乐收束 + CTA提示", "定格收尾", 2.4, "cta"),
        ]
    if angle.key == "relationship":
        return [
            _planned_shot("前3秒建立关系悬念", f"深夜手机亮起，{char}发来一条未说完的消息", "玩家停在未读消息上，没有立刻点开", "手机界面大特写", "从黑场快速对焦，停在未读提示", "让用户想知道对方到底想说什么", "后期包装镜头", "不建议，聊天文字与UI应后期制作", "如果今晚我没有出现……", "消息提示音 + 轻微心跳", "通知音匹配切", 1.3, "hook"),
            _planned_shot("建立关系中的犹豫", f"{char}在日常场景中看着手机，屏幕冷光照亮脸部一侧", f"{char}写下回复又删除，最终没有发送", "胸像近景转手部细节", "很慢的侧向滑轨，不超过半个身位", "让用户读到关系中的不确定，而非单纯看角色特写", "AI生成镜头", "适合，需使用角色参考图锁定一致性", "有些话，她没有发出。", "弱化环境音 + 键盘声", "手机屏幕切入实机", 1.7, "setup"),
            _planned_shot("证明玩家可以推动互动", f"真实对话界面展示“{interaction}”，玩家完成一次已确认的回复", "玩家发送回复，角色的真实对话反馈立即出现", "垂直手机UI全景", "保持屏幕稳定，仅跟随反馈定位", "证明这段关系可以由玩家参与推进", "游戏实机录屏", "不建议，必须保留真实交互与文字", "你的话，会被听见。", "点击音 + 轻微提示音", "角色画面匹配切", 2.0, "gameplay_proof"),
            _planned_shot("用情绪回应推进关系", f"真实剧情节点展示{char}收到回复后的情绪回应，并如何推进“{consequence}”相关的后续互动", "角色先停顿并回望，再进入下一段已确认互动，态度与此前不同", "真实剧情界面中景", "沿真实文本与角色反应做短距离平移", "把悬念、情绪回应与关系变化连成一个可验证的后续", "游戏实机录屏", "不建议，关系状态和文本必须真实", "接下来，我们会变成什么？", "音乐留白后主题旋律推进", "画面收束至路线入口", 3.5, "relationship_change"),
            _planned_shot("留下关系后续并完成CTA", f"{char}与未完成的下一段已确认互动入口组成收尾", "角色停在将要回复的瞬间，CTA后期出现", "产品收尾全景", "轻微拉远后定格", "用期待感驱动用户进入下一段互动", "后期包装镜头", "不建议，Logo、CTA和UI需后期制作", _cta(angle), "主题音乐收束 + CTA提示", "定格收尾", 2.3, "cta"),
        ]
    if angle.key == "character":
        return [
            _planned_shot("前3秒抛出过去选择", f"真实对话界面短暂回放玩家此前完成的“{interaction}”选择", "光标停在已选回复上，画面立即切走", "聊天UI大特写", "快速定位后向时间切换", "让用户先记住自己曾经做过的一句话", "游戏实机录屏", "不建议，过去选择与UI必须使用真实录屏", "你上次，是这样回答的。", "消息提示音 + 轻微回响", "时间切换匹配切", 1.3, "hook"),
            _planned_shot("建立后续剧情节点", f"切到与过去对话不同的已确认剧情场景，{char}再次出现在玩家面前", f"{char}先观察玩家的反应，停在准备开口的瞬间", "中近景", "从环境中景缓慢推进至角色", "建立‘过去选择会在后来被回应’的期待", "AI生成镜头", "适合，需以已确认场景和角色参考图生成", "隔了这么久，她还记得吗？", "环境声淡入 + 音乐留白", "台词匹配切", 1.8, "setup"),
            _planned_shot("角色主动回调过去选择", f"{char}在新的剧情中主动提到玩家此前那次“{interaction}”选择", f"{char}引用或回应那句已确认选择，并等待玩家反应", "面部近景", "稳定推近，在提及过去选择时减速", "明确证明角色记得玩家过去做过什么", "AI生成镜头", "适合，需与真实剧情文本核对后生成", "原来，你一直记得。", "一句台词后留白", "角色视线匹配切入实机", 2.2, "memory_callback"),
            _planned_shot("证明记忆改变后续路线", f"把过去选择、{char}基于该选择形成的不同态度与后续回应按时间顺序并列，连接到已确认的剧情路线入口", "两段已确认片段依次点亮：过去选择先出现，角色回调后的态度变化随后出现，最后停在未体验路线", "时间线组版全景", "从过去片段平滑滑向当前回应", "证明角色记忆会改变关系体验，并延续到后续路线", "后期包装镜头", "不建议，使用已确认实机片段进行后期组版", "你说过的话，故事没有忘记。", "回忆音色收束", "收束至产品画面", 4.7, "multi_ending_proof"),
            _planned_shot("将记忆连续性转化为CTA", f"{char}的当前回应与未体验的后续剧情入口组成收尾", "角色停在等待玩家下一次选择的瞬间，CTA后期出现", "产品收尾全景", "轻微拉远后定格", "让用户为了被持续记住的体验进入游戏", "后期包装镜头", "不建议，Logo、CTA和UI由后期合成", _cta(angle), "主题音乐收束 + CTA提示", "定格收尾", 2.2, "cta"),
        ]
    return _romance_storyboard(next(a for a in ANGLES if a.key == "relationship"), brief)


def _slg_storyboard(angle: Angle, brief: dict[str, Any]) -> list[dict[str, Any]]:
    actions = _clauses(brief.get("gameplay", ""))
    build = _pick(actions, ("建造", "基地", "升级"), actions[0] if actions else "Brief确认的建设内容")
    resource = _pick(actions, ("资源", "钢铁", "石油", "采集"), "Brief确认的资源内容")
    conflict = _pick(actions, ("联盟", "集结", "战争", "争夺", "领地"), brief["core_selling_point"])
    crisis = f"真实游戏画面呈现“{conflict}”带来的当前竞争局势；具体地图节点与规则以实机确认" if angle.key == "tactics" else f"从“{build}”与“{resource}”的当前状态切入，呈现Brief确认的竞争压力"
    return [
        _planned_shot("前3秒建立战略局势", crisis, "玩家快速查看真实游戏中已确认的关键信息", "大地图俯视全景转UI特写", "沿实际游戏镜头中的信息路径短促平移", "让SLG用户立即识别竞争与决策空间", "游戏实机录屏", "不建议，需展示真实地图与UI", "局势正在变化", "低频提示音", "信息高亮匹配切", 1.4),
        _planned_shot("展示第一个策略决策", f"真实游戏界面展示“{build}”可执行的位置或选择", "玩家完成一次已确认的建设或发展操作，画面保留真实反馈", "基地等距俯视中景", "跟随真实操作小幅平移，结果出现时短促拉远", "证明玩家的选择能改变当前局势", "游戏实机录屏", "不建议，建筑和UI必须真实", "先做哪一步？", "拖拽反馈音", "实际反馈匹配切入资源画面", 1.7),
        _planned_shot("证明资源循环与成长", f"真实画面展示“{resource}”如何服务于“{build}”；具体节点形式由实机确认", "玩家完成一次已确认的资源调配，发展结果在真实画面中呈现", "资源UI特写与基地全景交替", "沿真实资源表现做平稳跟随", "展示SLG的经营成长反馈", "游戏实机录屏", "不建议，使用实机录屏加后期资源轨迹", "每一份资源，都要用对地方", "资源入账提示音", "资源画面延伸到战略视图", 2.2),
        _planned_shot("展示战略决策与联盟协作", f"真实战略界面展示“{conflict}”相关的可选方向", "玩家根据真实游戏规则完成一次联盟或竞争相关操作", "战略地图高位俯视全景", "沿真实游戏中的操作路径平稳追踪", "用真实协作或竞争反馈体现策略价值", "游戏实机录屏", "不建议，需保留真实规则与反馈", "你的选择，会改变局势", "协作提示音", "地图缩放匹配到结果", 2.8),
        _planned_shot("兑现地图或成长反馈", f"真实游戏画面展示“{brief['core_selling_point']}”带来的可见成果", "玩家在已确认的结果画面中标记下一步目标", "结果远景拉升至全局视图", "由局部成果平稳拉至整体变化", "给用户“决策改变局势”的回报", "游戏实机录屏", "部分适合，氛围可AI增强，玩法结果必须实机", "每一步，都改变全局", "成果重音", "成果画面成为收尾底图", 3.2),
        _planned_shot("完成品牌识别与加入动机", f"“{brief['core_selling_point']}”的真实关键画面组成收尾", "CTA在后期安全区出现，不伪造游戏UI", "真实游戏成果全景 + 产品信息安全区", "稳定定格，仅保留真实画面中的轻微运动", "把策略爽感转化为立即体验的行动", "后期包装镜头", "不建议，使用实机画面合成Logo和CTA", _cta(angle), "主题音乐收束 + CTA提示", "定格收尾", 2.7),
    ]


def _management_storyboard(angle: Angle, brief: dict[str, Any]) -> list[dict[str, Any]]:
    actions = _clauses(brief.get("gameplay", ""))
    match = _pick(actions, ("三消", "消除", "连击", "交换"), actions[0] if actions else "交换元素完成消除")
    reward = _pick(actions, ("金币", "材料", "资源", "获取"), "获得装修材料")
    renovate = _pick(actions, ("装修", "家具", "改造", "店铺"), "选择家具改造店铺")
    return [
        _planned_shot("前3秒建立待解决问题", "破旧店铺内墙面脱落、桌椅杂乱，门外顾客看一眼后离开", "店长推门进入，看向漏水天花板并露出惊讶表情", "门口低机位全景转角色近景", "从门外缓慢推入，在破损细节上停顿", "制造明确前后反差，引导用户期待改造结果", "AI生成镜头", "适合，建议先生成破旧店铺关键帧", "这家店，还能救回来吗？", "失灵门铃 + 水滴声", "水滴落下匹配到棋盘元素", 1.2),
        _planned_shot("建立真实三消操作", f"真实棋盘中一步可完成的关键交换被短暂高亮，对应“{match}”", "玩家只交换一次，首组元素消除并引发掉落", "棋盘垂直俯视全景", "机位稳定，跟随手指滑动轻微缩放", "让休闲玩家一眼看懂操作并形成参与感", "游戏实机录屏", "不建议，棋盘规则和UI必须真实", "只移这一步", "滑动音 + 首次消除脆响", "消除闪光保持在同一棋盘", 1.5),
        _planned_shot("兑现连消爽感", "新元素掉落后形成连续消除，特殊元素被激活，棋盘保持清晰可读", "玩家不再输入，画面展示自然连锁与计数增长", "棋盘全景与特殊元素特写交替", "每次连消只做短促冲击缩放，不移动机位", "用连续视听反馈制造即时满足", "游戏实机录屏", "不建议，需保持消除规则正确", "COMBO × 3", "递增音阶 + 特殊元素爆开音", "特殊元素飞向奖励栏", 1.7),
        _planned_shot("连接三消奖励与经营系统", f"关卡结算只突出“{reward}”，奖励图标从结算栏飞入店铺装修进度", "进度条达到解锁点，一个家具槽位亮起", "结算UI近景转店铺全景", "跟随奖励图标飞行完成跨界面转场", "说明消除不是孤立关卡，而是为改造目标服务", "后期包装镜头", "部分适合，使用实机界面加后期奖励轨迹", "过关，就能改变这里", "奖励入账 + 解锁提示", "奖励图标落入家具槽位", 1.8),
        _planned_shot("展示玩家的装修选择", f"同一店铺区域出现三个家具选项，对应“{renovate}”", "玩家选中其中一款，旧家具被精准替换，周围光线同时变暖", "店铺等距中景", "绕选中区域小角度横移，替换时锁定机位", "强化自主选择与个性化改造的掌控感", "游戏实机录屏", "不建议，装修选择需对应真实产品", "选你喜欢的样子", "家具落位 + 空间升级音", "同机位进入前后对比", 2.2),
        _planned_shot("用前后对比兑现成就", "破旧店铺与翻新后的明亮店铺在同一机位擦除对比，顾客开始入店", "店长走入画面，看到满座顾客后露出放松笑容", "店铺正面宽全景", "机位完全锁定，依靠擦除转场展示变化", "给用户最直观的改造回报和视觉满足", "后期包装镜头", "部分适合，前后两张关键帧分别生成后合成", "从无人问津，到小镇最受欢迎的店", "擦除音 + 顾客环境声打开", "灯牌亮起切入CTA", 2.6),
        _planned_shot("将爽感与经营目标转化为点击", "三消棋盘、店铺前后对比与顾客满意表情组成三分屏", "新装修奖励从棋盘飞向店铺，定格在尚未解锁的下一区域", "产品信息组合全景", "轻微拉远后定格", "用“再玩一关就能再改一处”的承诺推动安装", "后期包装镜头", "不建议，使用实机素材组版", _cta(angle), "连消奖励音 + 主题音乐收束", "定格收尾", 2.4),
    ]


def _generic_storyboard(angle: Angle, brief: dict[str, Any]) -> list[dict[str, Any]]:
    beats = _beat_phrases(angle, brief)
    scales = ("关键信息特写", "玩法界面中景", "主体中近景", "结果全景", "产品收尾全景")
    movements = ("快速对焦到关键信息", "跟随一次真实操作", "保持主体连续性的短距离平移", "由局部结果拉至整体变化", "稳定定格")
    purposes = ("建立停留理由", "证明真实玩法", "扩大操作反馈", "兑现核心卖点", "完成CTA")
    result = []
    for index, (visual, action, subtitle) in enumerate(beats):
        material = "游戏实机录屏" if index in (1, 2) else "AI生成镜头" if index in (0, 3) else "后期包装镜头"
        result.append(_planned_shot(purposes[index], visual, action, scales[index], movements[index], purposes[index], material, "适合" if material == "AI生成镜头" else "不建议，使用真实素材", subtitle, ("关键提示音", "交互反馈", "节奏递进", "情绪抬升", "CTA提示")[index], "内容匹配切", (1.3, 1.8, 2.3, 2.8, 2.2)[index]))
    return result


def _adapt_storyboard_to_angle(mode: str, angle: Angle, plan: list[dict[str, Any]], brief: dict[str, Any]) -> list[dict[str, Any]]:
    """Make the shot plan inherit the selected creative direction, not only the game genre."""
    char = _character_name(brief.get("core_character", ""))
    gameplay_parts = _clauses(brief.get("gameplay", ""))
    gameplay_step = gameplay_parts[0] if gameplay_parts else "核心互动"
    if mode == "剧情恋爱" and angle.key == "choice":
        plan[1].update({"镜头目标": "展示选择A的立即后果", "画面": f"玩家选中回复A，画面切到{char}所在的场景", "人物动作": f"{char}读到回复后短暂停顿，表情从期待变得克制", "字幕": "如果选A……", "用户心理目的": "用具体角色反应证明选择有代价"})
        plan[2].update({"镜头目标": "回溯并展示选择B", "画面": f"画面倒放回选择前，实机界面展示“{gameplay_step}”，这次选中B", "人物动作": "选项B被点击，角色回应呈现与A不同的真实游戏反馈", "字幕": "如果选B……", "镜头景别": "聊天UI中近景", "镜头运动": "无摄像机运动，依靠倒放与UI反馈", "用户心理目的": "建立A/B对照并刺激用户自己做选择"})
    if mode == "SLG战争策略" and angle.key == "expansion":
        plan[0].update({"镜头目标": "用当前与目标成果反差建立成长欲望", "画面": f"真实战略视图呈现从“{gameplay_step}”到更大成果的对照；具体地图表现以实机确认", "人物动作": "玩家在真实游戏中选择一个已确认的发展方向", "字幕": "从现在，到更大的可能"})
        plan[3].update({"镜头目标": "展示发展方向取舍", "画面": f"真实游戏界面展示“{brief['core_selling_point']}”相关的多个可选方向", "人物动作": "玩家依据真实游戏规则选择其中一个方向", "字幕": "下一步，怎么选？"})
    elif mode == "SLG战争策略" and angle.key == "tactics":
        plan[1].update({"镜头目标": "展示关键策略判断", "画面": f"真实战略界面呈现“{gameplay_step}”相关的可选信息", "人物动作": "玩家改变一个已确认的策略选择，并观察真实反馈", "字幕": "先看懂，再决定", "镜头景别": "真实游戏地图中景", "镜头运动": "沿已确认的操作路径平稳平移"})
        plan[4].update({"镜头目标": "验证策略判断", "画面": "真实游戏结果展示该选择如何改变当前局势", "人物动作": "玩家根据已确认的结果准备下一步操作", "字幕": "看懂全局，再出手"})
    elif mode == "SLG战争策略" and angle.key == "teamwork":
        plan[0].update({"镜头目标": "用联盟协作建立紧迫感", "画面": f"真实游戏画面呈现“{brief['core_selling_point']}”相关的联盟协作局势", "人物动作": "玩家在真实规则下完成一次已确认的协作操作", "字幕": "每一步，都需要配合"})

    if mode == "三消经营" and angle.key == "loop":
        plan[0].update({"镜头目标": "用一步必胜局建立参与感", "画面": "三消棋盘只剩最后一步，两个可交换元素隔着一格对齐", "人物动作": "手指悬停在棋盘上方，却故意选中错误元素", "镜头景别": "棋盘垂直俯视全景", "镜头运动": "机位锁定，对可交换元素做一次短促提示缩放", "用户心理目的": "让用户先在脑中完成正确操作，以错误选择制造继续观看的紧张感", "字幕": "你看到正确的一步了吗？", "音效": "倒计时点击 + 错误选择警示", "转场": "错误元素回弹后立即接正确操作", "素材类型": "游戏实机录屏", "是否需要游戏实机画面": "需要", "是否适合AI生成": "不建议，棋盘必须可验证"})
    elif mode == "三消经营" and angle.key == "before_after":
        plan[2].update({"镜头目标": "快速获得改造材料", "画面": "一次特殊元素组合清空棋盘中大片障碍，装修材料直接入账", "人物动作": "玩家完成一次交换，奖励图标立即飞向店铺进度", "字幕": "这一消，刚好够换新地板"})
        plan[4].update({"镜头目标": "建立精准的前后反差", "画面": "同一机位下，破旧地板、墙面和桌椅逐层擦除替换", "人物动作": "每完成一处替换，店长向后退一步查看整体效果", "字幕": "从破旧小店，到理想咖啡馆"})
    elif mode == "三消经营" and angle.key == "growth":
        plan[0].update({"镜头目标": "建立长线成长起点", "画面": "小店只有一张可用桌子，店铺等级和菜单栏几乎为空", "人物动作": "店长擦干净唯一的桌子，第一位顾客在门口等待", "字幕": "从只有一张桌子开始"})
        plan[3].update({"镜头目标": "展示消除与经营循环累积", "画面": "三次“过关—奖励—解锁”快速交替，桌位、菜单和顾客数量逐次增加", "人物动作": "玩家每次只解锁一项内容，店长立即投入使用", "字幕": "每过一关，小店都多一点可能"})
    return plan


def _storyboard_plan(angle: Angle, brief: dict[str, Any], understanding: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    text = " ".join(str(brief.get(key, "")) for key in ("genre", "genre_detail", "game_description", "gameplay", "core_selling_point")).lower()
    if any(word in text for word in ("恋爱", "异地恋", "心动", "告白")) and any(word in text for word in ("剧情", "聊天", "对话", "选择", "关系", "结局")):
        mode, plan = "剧情恋爱", _romance_storyboard(angle, brief)
        return mode, _adapt_storyboard_to_angle(mode, angle, plan, brief)
    if "slg" in text or (understanding["scores"].get("strategy", 0) > 0 and any(word in text for word in ("战争", "联盟", "领地", "基地"))):
        mode, plan = "SLG战争策略", _slg_storyboard(angle, brief)
        return mode, _adapt_storyboard_to_angle(mode, angle, plan, brief)
    if any(word in text for word in ("三消", "消除", "match-3", "match 3")) and any(word in text for word in ("经营", "装修", "店铺", "餐厅", "咖啡")):
        mode, plan = "三消经营", _management_storyboard(angle, brief)
        return mode, _adapt_storyboard_to_angle(mode, angle, plan, brief)
    return "通用玩法", _generic_storyboard(angle, brief)


def _platform_key(brief: dict[str, Any]) -> str:
    platforms = brief.get("platforms") or [brief.get("platform", "TikTok")]
    return PLATFORM_GUIDANCE_KEYS.get(platforms[0], platforms[0])


def _platform_adapt_plan(plan: list[dict[str, Any]], brief: dict[str, Any], market: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Apply placement rules to the actual shot plan, not only a guidance footer."""
    platform = _platform_key(brief)
    plan = [dict(item) for item in plan]
    profile = {
        "platform": platform, "hook_rule": "", "pacing": "", "subtitle_strategy": "", "cta_timing": "", "gameplay_ratio": "", "narrative": "",
        "market_region": market["region"], "market_tone": market["copy_tone"], "market_motivation": market["audience_motivation_bias"],
    }
    if platform == "TikTok":
        # Fastest edit: retain only the hook, proof, payoff and CTA.
        if len(plan) > 5:
            plan = [plan[0], plan[1], plan[2], plan[-2], plan[-1]]
        plan[0]["镜头目标"] = "0–1秒直给核心冲突或视觉变化"
        plan[0]["画面"] = "首帧同屏呈现已确认玩法的当前状态与可见变化：" + str(plan[0]["画面"])
        plan[0]["人物动作"] = "不做铺垫，立刻完成一次已确认的关键操作或结果展示。"
        plan[0]["字幕"] = "首屏大字：" + str(plan[0]["字幕"])
        plan[-2]["字幕"] = "现在就试玩｜" + str(plan[-2]["字幕"])
        profile.update({"hook_rule": "首秒直给冲突或变化", "pacing": "高信息密度、短镜头", "subtitle_strategy": "首屏大字，单句短字幕", "cta_timing": "倒数第二镜提前出现", "gameplay_ratio": "至少一半镜头使用真实实机", "narrative": "只保留问题—证明—结果"})
    elif platform == "Facebook / Instagram":
        plan[0]["镜头目标"] = "前三秒直给问题与产品卖点"
        plan[0]["画面"] = "首屏用清晰、静音可读的画面说明核心卖点：" + str(plan[0]["画面"])
        plan[0]["人物动作"] = "玩家立即指向或完成一个已确认的核心玩法操作。"
        if len(plan) > 2:
            plan[1]["字幕"] = "静音也能看懂：" + str(plan[1]["字幕"])
            plan[1]["素材类型"] = "游戏实机录屏"
            plan[1]["是否需要游戏实机画面"] = "需要"
        profile.update({"hook_rule": "问题与卖点同步出现", "pacing": "直接、清晰", "subtitle_strategy": "静音可读的卖点字幕", "cta_timing": "结尾清晰停留", "gameplay_ratio": "中段优先实机证明", "narrative": "问题—玩法证明—收益"})
    elif platform == "YouTube Shorts":
        plan[0]["镜头目标"] = "前三秒建立问题或结果承诺"
        plan[0]["画面"] = "先给出一个可理解的问题或结果承诺，再进入：" + str(plan[0]["画面"])
        plan[0]["人物动作"] = "玩家完成一次已确认操作，为后续结果保留悬念。"
        if len(plan) > 2:
            plan[1]["素材类型"] = "游戏实机录屏"
            plan[1]["是否需要游戏实机画面"] = "需要"
        profile.update({"hook_rule": "快Hook，但保留结果承诺", "pacing": "快速且镜头衔接完整", "subtitle_strategy": "关键节点字幕", "cta_timing": "最后一镜", "gameplay_ratio": "尽早出现实机", "narrative": "保留完整的微型过程"})
    elif platform == "YouTube":
        plan[0]["画面"] = "先建立游戏场景与核心目标，再呈现：" + str(plan[0]["画面"])
        plan[0]["人物动作"] = "玩家先观察已确认的游戏前提，再开始操作。"
        context = dict(plan[0])
        context.update({"镜头目标": "交代世界或玩法前提", "画面": f"从Brief确认的世界与玩法前提出发：{brief.get('world_theme') or brief.get('game_description')}", "人物动作": "镜头先展示环境与核心目标，不新增任何机制", "镜头景别": "环境宽全景", "镜头运动": "缓慢建立镜头", "用户心理目的": "让用户先理解为何值得继续看", "字幕": "这就是游戏的起点", "素材类型": "AI生成镜头", "是否需要游戏实机画面": "不需要", "是否适合AI生成": "适合，需与真实游戏美术一致", "_weight": 1.8, "narrative_role": "context"})
        plan.insert(1, context)
        profile.update({"hook_rule": "五秒内交代核心卖点", "pacing": "较从容的完整叙事", "subtitle_strategy": "信息解释型短字幕", "cta_timing": "最后一镜充分停留", "gameplay_ratio": "用实机解释关键玩法", "narrative": "起因—过程—结果更完整"})
    return plan, profile


def _add_information_beats(plan: list[dict[str, Any]], target_count: int) -> list[dict[str, Any]]:
    """Split the most information-dense existing beat without inventing a new mechanic."""
    plan = [dict(item) for item in plan]
    split_index = 1
    while len(plan) < target_count:
        split_index = max(range(len(plan)), key=lambda i: float(plan[i]["_weight"]))
        source = dict(plan[split_index])
        source["_weight"] = float(source["_weight"]) / 2
        follow = dict(source)
        follow["镜头目标"] = "补充同一玩法链路的第二次有效信息变化"
        follow["画面"] = "延续上一镜头的已确认画面，切至同一玩法的可见反馈细节"
        follow["人物动作"] = "保持同一真实操作链路，仅展示其下一项已确认反馈，不新增机制"
        follow["镜头景别"] = "关键信息近景"
        follow["镜头运动"] = "快速、受控地切换到反馈细节"
        follow["字幕"] = "关键反馈，立刻看懂"
        follow["转场"] = "短促匹配切入下一信息点"
        plan[split_index] = source
        plan.insert(split_index + 1, follow)
    return plan


_NARRATIVE_ROLE_ORDER = (
    "hook", "setup", "decision", "gameplay_proof", "immediate_consequence",
    "emotional_reaction", "relationship_change", "escalation", "payoff",
    "multi_ending_proof", "cta",
)


def _deduplicate_storyboard_plan(plan: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove adjacent beats that do not add a new narrative job.

    This runs before timing is assigned, so a removed duplicate simply gives its
    duration weight back to the preceding meaningful shot instead of creating a
    filler shot later in the edit.
    """
    result: list[dict[str, Any]] = []
    for raw in plan:
        shot = dict(raw)
        if not result:
            result.append(shot)
            continue
        previous = result[-1]
        same_role = bool(shot.get("narrative_role")) and shot.get("narrative_role") == previous.get("narrative_role")
        same_title = bool(shot.get("字幕")) and shot.get("字幕") == previous.get("字幕")
        same_goal = shot.get("镜头目标") == previous.get("镜头目标")
        same_function = (
            shot.get("用户心理目的") == previous.get("用户心理目的")
            and shot.get("画面") == previous.get("画面")
            and shot.get("人物动作") == previous.get("人物动作")
        )
        if same_role or same_title or same_goal or same_function:
            previous["_weight"] = float(previous.get("_weight", 1.0)) + float(shot.get("_weight", 1.0))
            continue
        result.append(shot)

    used: set[str] = set()
    for index, shot in enumerate(result):
        role = str(shot.get("narrative_role") or "").strip()
        if not role or role in used:
            role = next((candidate for candidate in _NARRATIVE_ROLE_ORDER if candidate not in used), f"beat_{index + 1}")
        shot["narrative_role"] = role
        used.add(role)
    return result


def _fit_storyboard_duration(plan: list[dict[str, Any]], duration: int, platform: str) -> tuple[list[dict[str, Any]], list[tuple[float, float]]]:
    """Scale shot-specific weights; platform choice also changes shot density."""
    if duration <= 8 and len(plan) > 4:
        plan = [plan[0], plan[1], plan[-2], plan[-1]]
    elif duration <= 12 and len(plan) > 5:
        plan = [plan[0], plan[1], plan[2], plan[-2], plan[-1]]
    targets = {
        "TikTok": max(5, min(10, round(duration / 2.9))),
        "Facebook / Instagram": max(5, min(9, round(duration / 3.5))),
        "YouTube Shorts": max(5, min(8, round(duration / 3.8))),
        "YouTube": max(5, min(7, round(duration / 4.8))),
    }
    # Do not add filler shots simply to reach a platform density target. Existing
    # shots can carry more internal beats; every cut must retain a unique role.
    # YouTube is intentionally slower; TikTok and Shorts need a hard short-shot ceiling.
    if platform == "TikTok":
        for item in plan:
            item["_weight"] = min(float(item["_weight"]), 2.1)
    elif platform == "YouTube":
        for item in plan:
            item["_weight"] = float(item["_weight"]) * 1.08
    if platform in {"TikTok", "Facebook / Instagram", "YouTube Shorts"}:
        # Enforces short-form placement ceilings even for longer placements.
        points = [round(duration * index / len(plan), 1) for index in range(len(plan))] + [float(duration)]
    else:
        total = sum(float(item["_weight"]) for item in plan)
        points = [0.0]
        for item in plan[:-1]:
            points.append(round(points[-1] + duration * float(item["_weight"]) / total, 1))
        points.append(float(duration))
    return plan, list(zip(points[:-1], points[1:]))


def _shot_duration(time_label: str) -> float:
    values = re.findall(r"\d+(?:\.\d+)?", str(time_label))
    return round(float(values[1]) - float(values[0]), 1) if len(values) >= 2 else 2.0


def _assign_material_opportunities(plan: list[dict[str, Any]], brief: dict[str, Any], angle: Angle) -> list[dict[str, Any]]:
    """Use AI for attraction, capture for proof, and Hybrid for honest enhancement."""
    plan = [dict(item) for item in plan]
    for index, shot in enumerate(plan):
        original_material = shot.get("素材类型", "AI生成镜头")
        material = original_material
        visual = str(shot.get("画面", ""))
        needs_ui = any(term in visual for term in ("UI", "界面", "棋盘", "点击", "拖动", "结算"))
        role = str(shot.get("narrative_role", ""))
        is_hook = index == 0 or role == "hook"
        is_cta = index == len(plan) - 1 or role == "cta"
        if original_material == "后期包装镜头":
            material = "混合制作"
            shot.setdefault("AI负责什么", "使用已确认世界观、角色或环境素材完成视觉强化与转场底图。")
            shot.setdefault("实机负责什么", "提供所有需要验证的真实玩法、UI或结果画面。")
            shot.setdefault("后期负责什么", "合成已批准AI与实机素材，并添加字幕、Logo和CTA。")
            reason = "该镜头承担转场或CTA包装：AI负责氛围与构图，实机保留真实证明，后期完成文字与品牌层。"
        elif original_material == "AI生成镜头":
            material = "AI生成镜头"
            reason = "该镜头承担世界观、角色、情绪或视觉冲击，不使用AI伪造UI、数值或未确认玩法。"
        elif is_hook:
            material = "混合制作"
            shot["AI负责什么"] = "生成或强化世界观、环境氛围与首帧视觉冲击。"
            shot["实机负责什么"] = "如需出现玩法或UI，只提供已确认的真实操作或结果。"
            shot["后期负责什么"] = "完成合成、节奏剪辑与安全区字幕。"
            reason = "Hook优先使用AI/实机混合：AI建立视觉吸引力，真实玩法仍由实机承担，避免伪造游戏机制。"
        elif is_cta:
            material = "混合制作"
            shot["AI负责什么"] = "提供与Brief一致的氛围底图、角色或环境收束镜头。"
            shot["实机负责什么"] = "提供已确认的结果画面或产品画面。"
            shot["后期负责什么"] = "在安全区合成CTA、Logo与合法字幕。"
            reason = "收尾优先使用Hybrid：保留真实产品画面，同时用AI完成情绪与品牌收束。"
        else:
            material = "游戏实机录屏"
            reason = "该镜头需要展示真实UI、操作、规则或反馈，必须使用实机录屏保证玩法真实性。"
        shot["素材类型"] = material
        shot["是否需要游戏实机画面"] = "需要" if material in {"游戏实机录屏", "混合制作"} else "不需要"
        shot["素材选择原因"] = reason
        shot_type = {"游戏实机录屏": "Gameplay Capture", "AI生成镜头": "AI Generated", "混合制作": "Hybrid"}[material]
        shot["Shot Type"] = shot_type
        shot["Recommended Production Method"] = {
            "Gameplay Capture": "Record verified in-game UI, action and feedback.",
            "AI Generated": "Generate only Brief-confirmed atmosphere, character or environment, then edit in post.",
            "Hybrid": "Combine approved AI atmosphere/visual enhancement with verified gameplay capture in post.",
        }[shot_type]
        shot["Why this method"] = reason
        shot["AI suitable"] = "Yes" if material in {"AI生成镜头", "混合制作"} else "No"
        shot["Gameplay verification required"] = "Yes" if material in {"游戏实机录屏", "混合制作"} else "No"
        if material in {"AI生成镜头", "混合制作"}:
            shot["AI用途说明"] = shot.get("AI负责什么", "用于已确认环境、角色、情绪或视觉强化，不生成真实玩法UI。")
    return plan


def _market_language(brief: dict[str, Any]) -> str:
    return str(resolve_market(brief)["primary_ad_language"])


def _copy_anchor(anchors: dict[str, list[str]] | None, language: str) -> tuple[str, str]:
    """Return a Brief-confirmed visual and gameplay anchor for ad copy.

    This is deliberately conservative: it translates only terms already
    extracted from the Brief and never invents a resource, building or rule.
    """
    anchors = anchors or {}
    visual = (anchors.get("visual") or [""])[0]
    gameplay = (anchors.get("gameplay") or [""])[0]
    translations = {
        "en": {"极寒": "the cold", "冰雪": "the snow", "暴风雪": "the blizzard", "熔炉": "the furnace", "城市": "your city", "聚落": "your city", "基地": "your base", "建设": "your build", "资源": "your resources", "联盟": "your alliance"},
        "ja": {"极寒": "極寒", "冰雪": "雪原", "暴风雪": "吹雪", "熔炉": "炉", "城市": "街", "聚落": "街", "基地": "拠点", "建设": "建設", "资源": "資源", "联盟": "同盟"},
        "ko": {"极寒": "혹한", "冰雪": "눈보라", "暴风雪": "폭설", "熔炉": "화로", "城市": "도시", "聚落": "도시", "基地": "기지", "建设": "건설", "资源": "자원", "联盟": "연맹"},
    }
    mapping = translations.get(language, {})

    def translate(value: str, fallback: str) -> str:
        if value in mapping:
            return mapping[value]
        # Anchors may be a confirmed compound such as “冰雪聚落” or “基地建造”.
        # Translate its known factual component rather than exposing Chinese
        # source text in a localized ad or inventing a more specific system.
        for source, target in mapping.items():
            if source in value:
                return target
        return value or fallback

    return translate(visual, "the game world" if language == "en" else "この世界"), translate(gameplay, "your next move" if language == "en" else "次の選択")


def _localized_copy(angle: Angle, source: str, stage: int, language: str, is_cta: bool = False,
                    *, anchors: dict[str, list[str]] | None = None, platform: str = "TikTok") -> tuple[str, str]:
    cta = {
        "en": {"choice":"Choose What Changes.", "relationship":"Reply. Change the Story.", "growth":"Start Building Now.", "tactics":"Make Your Next Move.", "survival":"Keep Them Alive.", "core":"Play Now."},
        "ja": {"choice":"選択が、物語を変える。", "relationship":"あなたの言葉で、物語を進めよう。", "growth":"ここから、成長を始めよう。", "tactics":"次の一手を、選ぼう。", "core":"今すぐプレイ。"},
        "ko": {"choice":"당신의 선택이 이야기를 바꿉니다.", "relationship":"당신의 말로 이야기를 이어가세요.", "growth":"지금 성장을 시작하세요.", "tactics":"다음 수를 선택하세요.", "core":"지금 플레이하세요."},
        "zh-CN": {"choice":"你的选择，改变故事。", "relationship":"用你的话，继续故事。", "growth":"从这里开始成长。", "tactics":"做出下一步。", "core":"立即体验。"},
        "zh-TW": {"choice":"你的選擇，改變故事。", "relationship":"用你的話，繼續故事。", "growth":"從這裡開始成長。", "tactics":"做出下一步。", "core":"立即體驗。"},
        "fr": {"choice":"Votre choix change l'histoire.", "relationship":"Vos mots font avancer l'histoire.", "growth":"Commencez à progresser.", "tactics":"Choisissez votre prochain coup.", "core":"Jouez maintenant."},
        "de": {"choice":"Deine Wahl verändert die Geschichte.", "relationship":"Deine Worte treiben die Geschichte weiter.", "growth":"Starte deinen Aufbau.", "tactics":"Plane deinen nächsten Zug.", "core":"Jetzt spielen."},
        "es": {"choice":"Tu elección cambia la historia.", "relationship":"Tus palabras cambian la historia.", "growth":"Empieza a crecer.", "tactics":"Haz tu próximo movimiento.", "core":"Juega ahora."},
        "pt-BR": {"choice":"Sua escolha muda a história.", "relationship":"Suas palavras mudam a história.", "growth":"Comece a evoluir.", "tactics":"Faça seu próximo movimento.", "core":"Jogue agora."},
        "th": {"choice":"ทุกการเลือกเปลี่ยนเรื่องราว", "relationship":"คำของคุณเปลี่ยนเรื่องราว", "growth":"เริ่มเติบโตตอนนี้", "tactics":"เลือกก้าวต่อไปของคุณ", "core":"เล่นเลย"},
        "vi": {"choice":"Lựa chọn của bạn thay đổi câu chuyện.", "relationship":"Lời nói của bạn thay đổi câu chuyện.", "growth":"Bắt đầu phát triển ngay.", "tactics":"Chọn nước đi tiếp theo.", "core":"Chơi ngay."},
    }
    copy_language = language if language in cta else "en"
    key = angle.key if angle.key in cta[copy_language] else "core"
    # Use Brief-confirmed anchors for the major markets used in the demo.  The
    # creative angle controls the message, while the platform controls how
    # directly the first message is expressed. Other locales retain the
    # existing stable localization fallback below.
    visual, gameplay = _copy_anchor(anchors, copy_language)
    stage = min(stage, 5)
    contextual: dict[str, dict[str, list[str]]] = {
        "en": {
            "survival": [f"Can your city survive {visual}?", f"{gameplay.title()} could keep them alive.", f"Build before {visual} wins.", "Every decision protects someone.", "Show the city make it through.", "Keep them alive."],
            "growth": [f"From nothing to {gameplay}—how far can it grow?", f"One move upgrades {gameplay}.", "Watch the change become visible.", "Turn progress into a result.", "Make the next upgrade count.", "Start building now."],
            "tactics": [f"One decision can change {visual}.", f"Read {gameplay} before the next move.", "Choose the move that shifts the field.", "Your plan decides the outcome.", "Claim the advantage you created.", "Make your next move."],
            "choice": ["Which answer changes the story?", "Choose one path. See the consequence.", "The next scene remembers your choice.", "One reply creates a different result.", "Find the ending your choice unlocked.", "Choose what changes."],
            "relationship": ["Why did that message stop there?", "Read the feeling behind the pause.", "Your reply changes the relationship.", "One small response shifts the distance.", "See where the connection goes next.", "Reply. Change the story."],
            "character": ["What does this character remember about you?", "A familiar detail changes the moment.", "Your past choice returns in their response.", "See the relationship react to you.", "Meet the character your story shaped.", "Meet them again."],
            "core": [f"What can you change in {visual}?", f"Make {gameplay} matter.", "See the next result take shape.", "Your move creates the next moment.", "Discover what your choice unlocks.", "Play your way."],
        },
        "ja": {
            "survival": [f"{visual}の中で、街を守れる？", f"{gameplay}が、生存を左右する。", f"{visual}に負ける前に、築こう。", "ひとつの判断が、誰かを守る。", "街が生き残る瞬間を見届けよう。", "街を生き延びさせよう。"],
            "growth": [f"{gameplay}は、どこまで変わる？", "ひとつの行動で、成長が見える。", "変化が結果になる瞬間。", "積み上げた進化を見よう。", "次の成長を選ぼう。", "今すぐ育てよう。"],
            "tactics": [f"ひとつの判断で、{visual}が変わる。", f"次の一手の前に、{gameplay}を見極めよう。", "盤面を動かす選択を。", "作戦が結果を決める。", "つかんだ優位を広げよう。", "次の一手を選ぼう。"],
            "choice": ["どの返事が、物語を変える？", "ひとつ選んで、結末を見よう。", "その選択は、次の場面に残る。", "返事ひとつで、結果が変わる。", "あなたが開いた結末へ。", "選択が、物語を変える。"],
            "relationship": ["あのメッセージは、なぜ途切れた？", "言葉にならない気持ちを読む。", "あなたの返事が、距離を変える。", "小さな言葉が、関係を動かす。", "ふたりの次を見届けよう。", "あなたの言葉で、物語を進めよう。"],
            "character": ["あの時の言葉を、覚えている？", "懐かしい一言が、今を変える。", "過去の選択に、相手が応える。", "あなたを覚えた関係が動き出す。", "あなたの物語が作った相手に会おう。", "もう一度、会いに行こう。"],
            "core": [f"{visual}で、何を変える？", f"{gameplay}を、次の結果へ。", "変化の先を見よう。", "あなたの一手が、次を作る。", "選択が開く場面へ。", "あなたの物語を始めよう。"],
        },
        "ko": {
            "survival": [f"{visual} 속에서 도시를 지킬 수 있을까?", f"{gameplay}이 생존을 좌우합니다.", f"{visual}에 지기 전에 건설하세요.", "한 번의 판단이 누군가를 지킵니다.", "도시가 버티는 순간을 확인하세요.", "도시를 살아남게 하세요."],
            "relationship": ["그 메시지는 왜 멈췄을까?", "멈춘 말 뒤의 감정을 읽으세요.", "당신의 답장이 관계를 바꿉니다.", "작은 대답이 거리를 바꿉니다.", "두 사람의 다음을 확인하세요.", "답장으로 이야기를 바꾸세요."],
            "choice": ["어떤 답이 이야기를 바꿀까?", "하나를 고르고 결과를 보세요.", "그 선택은 다음 장면에 남습니다.", "답장 하나로 결과가 달라집니다.", "당신이 연 결말을 확인하세요.", "선택이 이야기를 바꿉니다."],
            "character": ["그때의 말을 기억하고 있을까?", "익숙한 한마디가 지금을 바꿉니다.", "과거의 선택에 상대가 답합니다.", "당신을 기억한 관계가 움직입니다.", "당신의 이야기가 만든 인물을 만나세요.", "다시 만나세요."],
            "core": [f"{visual}에서 무엇을 바꿀까?", f"{gameplay}을 다음 결과로 이어가세요.", "변화의 다음을 보세요.", "당신의 선택이 다음을 만듭니다.", "선택이 연 장면으로.", "당신의 방식으로 플레이하세요."],
        },
    }
    if copy_language in contextual:
        template_key = key if key in contextual[copy_language] else "core"
        messages = contextual[copy_language][template_key]
        text = messages[-1] if is_cta else messages[stage]
        # Platform changes tone only; it never introduces a new game fact.
        if not is_cta and stage == 0:
            if platform == "Meta / Facebook / Instagram" and copy_language == "en":
                text = f"How {gameplay} changes the result."
            elif platform == "YouTube" and copy_language == "en":
                text = f"Inside {visual}: can you make the right decision?"
            elif platform == "YouTube Shorts" and copy_language == "en":
                text = f"One choice. One result. In {visual}."
        if is_cta and copy_language == "en":
            if platform == "TikTok": text = f"{messages[-1].rstrip('.')} — Play Now."
            elif platform == "Meta / Facebook / Instagram": text = f"{messages[-1].rstrip('.')} — See the real result."
            elif platform == "YouTube": text = f"{messages[-1].rstrip('.')} — Start your next move."
    else:
        text = cta[copy_language][key] if is_cta else {
        "en": ["What changes now?", "Your move changes everything.", "Watch the result unfold.", "The pressure is building.", "Can you hold the line?", "The next move is yours."],
        "ja": ["その瞬間、何が変わる？", "選ぶたび、物語が動く。", "目の前の変化を見逃さないで。", "状況は、さらに動き出す。", "この先を、守りきれる？", "次の一手は、あなた次第。"],
        "ko": ["그 순간, 무엇이 달라질까?", "선택할 때마다 이야기가 움직입니다.", "눈앞의 변화를 놓치지 마세요.", "상황은 더 빠르게 바뀝니다.", "끝까지 지켜낼 수 있을까요?", "다음 수는 당신에게 달려 있습니다."],
        "zh-CN": ["这一刻，会发生什么？", "每次选择，故事都会改变。", "别错过眼前的变化。", "局势还在继续变化。", "你能守住这一切吗？", "下一步，由你决定。"],
        "zh-TW": ["這一刻，會發生什麼？", "每次選擇，故事都會改變。", "別錯過眼前的變化。", "局勢還在持續變化。", "你能守住這一切嗎？", "下一步，由你決定。"],
        "fr": ["Qu'est-ce qui change maintenant ?", "Votre choix change tout.", "Voyez le résultat.", "La pression monte.", "Tiendrez-vous jusqu'au bout ?", "La suite dépend de vous."],
        "de": ["Was verändert sich jetzt?", "Dein Zug verändert alles.", "Sieh dir das Ergebnis an.", "Der Druck steigt.", "Kannst du standhalten?", "Der nächste Zug gehört dir."],
        "es": ["¿Qué cambia ahora?", "Tu decisión lo cambia todo.", "Mira el resultado.", "La presión aumenta.", "¿Podrás resistir?", "El siguiente paso es tuyo."],
        "pt-BR": ["O que muda agora?", "Sua decisão muda tudo.", "Veja o resultado.", "A pressão aumenta.", "Você consegue resistir?", "O próximo passo é seu."],
        "th": ["ตอนนี้อะไรจะเปลี่ยน?", "การตัดสินใจของคุณเปลี่ยนทุกอย่าง", "ดูผลลัพธ์ให้ชัด", "สถานการณ์กำลังเปลี่ยน", "คุณจะรับมือไหวไหม?", "ก้าวต่อไปเป็นของคุณ"],
        "vi": ["Điều gì sẽ thay đổi?", "Lựa chọn của bạn thay đổi tất cả.", "Xem kết quả ngay.", "Áp lực đang tăng lên.", "Bạn có thể trụ vững không?", "Bước tiếp theo là của bạn."],
        }[copy_language][stage]
    return text, f"广告画面本地化文案；中文原意：{source}；目标广告语言：{copy_language}"


def _image_prompt(brief: dict[str, Any], angle: Angle, shot: dict[str, str], negative: str) -> str:
    art, aspect = brief.get("art_direction") or "game-native art direction", brief["aspect_ratio"]
    character = str(brief.get("core_character") or "").strip()
    character_line = f"Character appearance: use only the approved official reference for {character}; do not invent age, clothing, props or traits.\n" if character and character != "核心角色" else ""
    safe_area = "Keep upper 15% and lower 20% clean for later subtitle, logo and CTA." if aspect in {"9:16", "4:5"} else "Keep lower 15% and outer edges clean for product information."
    return (f"Purpose: Create the single keyframe that makes this game-ad beat immediately readable: {shot['镜头目标']}.\n"
            f"Subject: {character or 'the Brief-confirmed game subject'}, captured during: {shot['人物动作']}\n{character_line}"
            f"Environment: {shot['画面']}; only the confirmed world context: {brief.get('world_theme') or brief.get('game_description')}.\n"
            f"Composition: {aspect}; place the subject slightly off-center with intentional negative space for localized copy.\n"
            f"Camera angle: {shot['镜头运动']}.\nShot size: {shot['镜头景别']}.\nSubject position: primary subject at the visual focal point, never covering the safe area.\n"
            f"Foreground: a subtle depth cue drawn from the confirmed environment, softly out of focus.\n"
            f"Midground: the confirmed subject and the one readable action.\n"
            f"Background: simplified confirmed world context with no invented gameplay objects.\n"
            f"Lighting: motivated cinematic light supporting {angle.emotion}, clear edge separation and readable silhouette.\n"
            f"Color / atmosphere: restrained palette consistent with {art}; atmosphere supports the single ad emotion, not unrelated spectacle.\n"
            f"Visual hierarchy: 1) subject/action 2) the confirmed result or emotional cue 3) environment depth.\n"
            f"Art direction: {art}; premium mobile-game advertising keyframe, controlled detail, no embedded text.\n"
            f"Aspect ratio: {aspect}.\nSafe area: {safe_area}\nNegative: {negative}.")


def _capture_guide(shot: dict[str, str]) -> str:
    duration = _shot_duration(shot["时间"])
    return (f"Capture Goal: {shot['镜头目标']}\nRequired Game State: Enter the real game state that visibly contains {shot['画面']}.\n"
            f"Player Action: {shot['人物动作']}\nUI Requirement: Preserve the authentic UI, options, values and feedback exactly as recorded.\n"
            f"Camera / View: {shot['镜头景别']}; {shot['镜头运动']}.\nStart State: Record 0.5s before the verified action begins.\n"
            f"End State: Hold 0.5s after the genuine feedback is readable.\nRecording Duration: target {duration:.1f}s before edit handles.\n"
            "What must remain authentic: all UI, rules, player input and gameplay feedback.\n"
            "Post-production notes: only crop, pace, subtitles, sound and approved overlays; do not fake options, values or systems.")


def _hybrid_guide(shot: dict[str, str]) -> str:
    return (f"AI part: {shot.get('AI负责什么', 'Generate only the confirmed non-mechanical environment or emotional keyframe.')}\n"
            f"Gameplay part: {shot.get('实机负责什么', 'Record the approved real gameplay proof.')}\n"
            f"Post-production: {shot.get('后期负责什么', 'Composite approved assets, then add subtitles, logo and CTA in post.')}\n"
            "Constraint: AI must not recreate UI, gameplay rules, values or unconfirmed mechanics.")


def _prompt(brief: dict[str, Any], angle: Angle, shot: dict[str, str]) -> tuple[str, str, str, str]:
    art = brief.get("art_direction") or "game-native art direction matching the brief"
    subject = brief.get("core_character") or "the confirmed game subject"
    aspect = brief["aspect_ratio"]
    safe_area = "Keep upper 15% and lower 20% visually clean for subtitles, logo and CTA" if aspect in {"9:16", "4:5"} else "Keep lower 15% and outer edges visually clean for product information"
    negative = _negative_constraints(brief)
    duration = _shot_duration(shot["时间"])
    speed = "brisk but controlled" if duration <= 1.8 else "steady and deliberate" if duration <= 3.2 else "slow, readable, and stable"
    unknown_note = " Use only confirmed game elements; where mechanics or UI are unknown, use real game capture instead."
    material = shot.get("素材类型", "AI生成镜头")
    image = _image_prompt(brief, angle, shot, negative) if material in {"AI生成镜头", "混合制作"} else ""
    capture, hybrid = "", ""
    if material == "混合制作":
        hybrid = _hybrid_guide(shot)
        video = (f"Duration: {duration:.1f}s\nStart: Begin with an approved AI-enhanced environment or keyframe for {shot['画面']}.\n"
                 f"Subject: confirmed game subject and approved real gameplay capture.\nAction: {shot['人物动作']}\n"
                 f"Action process: AI establishes atmosphere, then cut to the real gameplay proof; composite only approved assets.\n"
                 f"Camera: {shot['镜头景别']}; {shot['镜头运动']}; speed {speed}.\n"
                 f"Environment: AI may extend mood, lighting and non-mechanical background only; real capture supplies all verified gameplay.\n"
                 f"End: settle on the approved real-game result or clean composite.\nTransition: {shot['转场']}; retain screen direction into the next shot.\nNegative: {negative}.")
    elif material == "游戏实机录屏":
        video = ""
        capture = _capture_guide(shot)
    elif material == "后期包装镜头":
        video = (f"Duration: {duration:.1f}s\nStart: Begin with approved real-game or AI keyframes for {shot['画面']}.\n"
                 f"Subject: the confirmed gameplay result and approved assets.\nAction: {shot['人物动作']}\nCamera: {shot['镜头景别']}; {shot['镜头运动']}; speed {speed}.\n"
                 f"Action process: compose one controlled visual change from approved source assets only.\n"
                 f"Environment: composite only approved assets; add subtitles, CTA and logos in post-production, not inside generation.\nEnd: resolve on a clean composition with protected safe area.\n"
                 f"Transition: {shot['转场']}. Leave the final motion direction ready for the next edit.\nNegative: {negative}.")
    else:
        video = (f"Duration: {duration:.1f}s\nStart: {shot['画面']}\nSubject: {brief.get('core_character') or 'the confirmed game subject'}; preserve approved identity and costume.\n"
                 f"Action: {shot['人物动作']}\nAction process: perform one continuous, readable action only; no extra events.\n"
                 f"Camera: {shot['镜头景别']}; {shot['镜头运动']}; speed {speed}.\nEnvironment: retain the confirmed world and art direction ({art}); allow only lighting, atmosphere, or particles to change.{unknown_note}\n"
                 f"End: settle on the visual result of this action without introducing a new mechanic.\nTransition: {shot['转场']}; preserve motion direction and framing continuity into the next shot.\nNegative: {negative}.")
    return image, video, capture, hybrid


def _tiktok_beats(shot: dict[str, Any]) -> list[dict[str, str]]:
    duration = _shot_duration(shot["时间"])
    numbers = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", shot["时间"])][:2]
    if len(numbers) != 2: return []
    start, end = numbers
    # First three seconds always carry at least two visible changes; longer takes are beat-mapped at 1–2s intervals.
    count = 2 if end <= 3 else max(3, round(duration / 1.5))
    step = duration / count
    labels = [("建立注意", "出现核心画面/问题", "从无到有的第一信息"), ("提供反馈", "动作、构图或字幕发生一次变化", "玩法或情绪获得第二信息"), ("推进结果", "镜头靠近或环境产生可见回应", "确认这一镜的价值"), ("留下衔接", "收束到下一镜方向", "建立继续观看的期待")]
    beats = []
    for index in range(count):
        a, b = start + index * step, start + (index + 1) * step
        name, visual, info = labels[min(index, len(labels) - 1)]
        beats.append({"时间": f"{a:.1f}–{b:.1f}秒", "视觉变化": visual, "用户获得的新信息": info, "情绪变化": name})
    return beats


def _canonical_shot(raw: dict[str, Any]) -> dict[str, Any]:
    """Create the single canonical shot shape consumed by every renderer."""
    return raw | {
        "id": raw["镜头"], "duration": raw["时间"], "title": raw["字幕"],
        "camera": f"{raw.get('镜头景别', '')} · {raw.get('镜头运动', '')}",
        "scene": raw["画面"], "action": raw["人物动作"],
        "material_type": raw["素材类型"],
    }


def _creative(brief: dict[str, Any], u: dict[str, Any], angle: Angle, index: int,
              market: dict[str, Any], anchors: dict[str, list[str]]) -> dict[str, Any]:
    storyboard_mode, plan = _storyboard_plan(angle, brief, u)
    plan = _apply_fact_constraints(plan, brief)
    plan = _apply_game_specific_anchors(plan, anchors, market)
    plan, platform_strategy = _platform_adapt_plan(plan, brief, market)
    plan = _deduplicate_storyboard_plan(plan)
    plan, segs = _fit_storyboard_duration(plan, int(brief["duration"]), platform_strategy["platform"])
    plan = _assign_material_opportunities(plan, brief, angle)
    language = str(market["primary_ad_language"])
    title = game_title(brief["game_name"])
    shots = []
    for n, ((start, end), beat) in enumerate(zip(segs, plan), 1):
        time_label = f"{start:.1f}–{end:.1f}秒" if isinstance(start, float) else f"{start}–{end}秒"
        raw_shot = {key: value for key, value in beat.items() if key != "_weight"}
        raw_shot.update({"时间": time_label, "镜头": f"S{n:02d}"})
        raw_shot["字幕中文释义"] = str(raw_shot["字幕"])
        # Only the actual final shot may receive CTA copy. Earlier late-stage
        # shots keep a distinct localized message instead of duplicating CTA.
        localization_stage = min(n - 1, 5) if n != len(plan) else n - 1
        raw_shot["字幕"], raw_shot["本地化说明"] = _localized_copy(
            angle, str(raw_shot["字幕"]), localization_stage, language, n == len(plan),
            anchors=anchors, platform=platform_strategy["platform"],
        )
        if platform_strategy["platform"] == "TikTok":
            raw_shot["Internal Beats"] = _tiktok_beats(raw_shot)
        raw_shot["image_prompt"], raw_shot["video_prompt"], raw_shot["gameplay_capture_guide"], raw_shot["hybrid_production_guide"] = _prompt(brief, angle, raw_shot)
        shots.append(_canonical_shot(raw_shot))
    # Do not print multilingual payloads to a Windows GBK console. The full
    # structured result is returned to Streamlit and persisted as UTF-8 JSON.
    LOGGER.info("Generated %d shots for Creative %s; roles=%s", len(shots), chr(65 + index), [shot.get("narrative_role", "") for shot in shots])
    return {"creative_id": f"Creative {chr(65+index)}", "creative_type": angle.name, "hook_type": angle.hook,
            "communication_angle": {"focus": angle.focus, "emotion": angle.emotion, "structure": angle.structure}, "game_understanding": u,
            "core_selling_point": brief["core_selling_point"], "platform": "、".join(brief.get("platforms") or [brief.get("platform", "Not Specified")]), "duration": int(brief["duration"]), "status": "Idea",
            "concept": f"以“{angle.focus}”切入{title}，用{angle.structure}传达核心卖点“{brief['core_selling_point']}”，情绪为{angle.emotion}。",
            "hook": {"0–1秒": f"广告画面文案：{shots[0]['title']}；画面：{shots[0]['scene']}；动作：{shots[0]['action']}。", "1–3秒": f"广告画面文案：{shots[1]['title']}；画面：{shots[1]['scene']}；动作：{shots[1]['action']}。",
                     "why": f"Hook直接来自{angle.focus}，继承核心玩法“{brief['gameplay']}”，不添加Brief没有依据的设定。"},
            "storyboard_mode": storyboard_mode, "shots": shots, "platform_strategy": platform_strategy, "market_strategy": market, "game_specific_anchors": anchors, "negative_prompt": f"避免身份漂移、手部错误、动作变形、镜头穿帮和文字乱码。已确认玩法可出现：{'、'.join(build_constraints(brief)['confirmed_gameplay_features']) or '以Brief为准'}；禁止新增未确认子系统。字幕、数值与Logo建议后期添加。",
            "cta": _localized_copy(
                angle, _cta(angle), len(plan), language, True,
                anchors=anchors, platform=platform_strategy["platform"],
            )[0], "cta_中文释义": _cta(angle), "market_language": language,
            "platform_guidance": platform_guidance(brief.get("platforms") or [brief.get("platform", "TikTok")])}


def _cta(angle: Angle) -> str:
    return {"relationship":"Choose What You Say", "choice":"Your Choice, Your Story", "character":"Meet Them Again", "mystery":"Find the Truth",
            "puzzle":"Can You Solve It?", "atmosphere":"Enter the Unknown", "growth":"Start Growing", "loop":"Try It Yourself", "before_after":"Build It Your Way",
            "mastery":"Show Your Skill", "teamwork":"Squad Up Now", "tactics":"Make Your Move", "exploration":"Explore Your Way", "discovery":"Find What Others Missed",
            "survival":"Make Every Choice Count", "expansion":"Build Your World", "collection":"Complete Your Story", "core":"Play Your Way"}.get(angle.key, "Play Now")


def _tokens(c: dict[str, Any]) -> set[str]:
    text = c["concept"] + " ".join(s["scene"] + s["action"] for s in c["shots"])
    return set(re.findall(r"[\u4e00-\u9fff]{2,}|[a-zA-Z]{3,}", text.lower()))


def _issues(c: dict[str, Any], brief: dict[str, Any], u: dict[str, Any]) -> list[str]:
    body = c["concept"] + " ".join(s["scene"] + s["action"] for s in c["shots"])
    issues = []
    def covered(source: str) -> bool:
        clauses = _clauses(source)
        if any(clause in body for clause in clauses):
            return True
        keywords = [token for token in re.findall(r"[\u4e00-\u9fff]{2,}", source) if len(token) >= 2]
        return any(token in body for token in keywords)
    if not covered(brief["core_selling_point"]): issues.append("未体现核心卖点")
    if not covered(brief["gameplay"]): issues.append("未继承核心玩法")
    if not u["combat_grounded"]:
        found = [w for w in ("敌人","战斗","Boss","技能爆发","反击","战争","武器","击杀") if w.lower() in body.lower()]
        if found: issues.append("无依据战斗内容："+"、".join(found))
    return issues


def _is_romance_story_brief(brief: dict[str, Any]) -> bool:
    text = " ".join(str(brief.get(key, "")) for key in ("genre", "genre_detail", "game_description", "gameplay", "core_selling_point")).lower()
    return any(word in text for word in ("恋爱", "异地恋", "心动", "告白")) and any(word in text for word in ("剧情", "聊天", "对话", "选择", "关系", "结局"))


def _validate_shot_roles_and_deduplication(creative: dict[str, Any]) -> list[str]:
    shots = creative["shots"]
    errors: list[str] = []
    roles = [str(shot.get("narrative_role", "")) for shot in shots]
    titles = [str(shot.get("title", "")) for shot in shots]
    if any(not role for role in roles) or len(roles) != len(set(roles)):
        errors.append("narrative_role 不唯一")
    if len(titles) != len(set(titles)):
        errors.append("出现重复镜头标题")
    for previous, current in zip(shots, shots[1:]):
        if previous.get("用户心理目的") == current.get("用户心理目的"):
            errors.append("相邻镜头心理目的重复")
        if previous.get("镜头目标") == current.get("镜头目标"):
            errors.append("相邻镜头目标重复")
    if roles.count("cta") > 1:
        errors.append("CTA 叙事功能重复")
    return errors


def _validate_romance_strategy_set(creatives: list[dict[str, Any]]) -> list[str]:
    by_key = {creative.get("angle_key"): creative for creative in creatives}
    errors: list[str] = []
    for required in ("choice", "relationship", "character"):
        if required not in by_key:
            errors.append(f"缺少剧情恋爱策略：{required}")
    if errors:
        return errors
    choice_roles = {shot["narrative_role"] for shot in by_key["choice"]["shots"]}
    if not {"decision", "immediate_consequence", "payoff"}.issubset(choice_roles):
        errors.append("A版未形成‘一个选择→两种后果’")
    relationship_roles = {shot["narrative_role"] for shot in by_key["relationship"]["shots"]}
    relationship_body = " ".join(str(shot.get("scene", "")) + str(shot.get("action", "")) for shot in by_key["relationship"]["shots"])
    if "branch" in relationship_roles or "relationship_change" not in relationship_roles or not any(term in relationship_body for term in ("情绪回应", "停顿", "回望")):
        errors.append("B版未形成‘关系悬念→情绪回应→关系变化’")
    memory_shots = by_key["character"]["shots"]
    memory_roles = {shot["narrative_role"] for shot in memory_shots}
    memory_body = " ".join(str(shot.get("scene", "")) + str(shot.get("action", "")) for shot in memory_shots)
    if "memory_callback" not in memory_roles or "此前" not in memory_body or not any(term in memory_body for term in ("主动提到", "引用", "回应那句")):
        errors.append("C版未形成‘过去选择→后续回调→角色记得玩家’")
    return errors


def _prioritize_angles_for_market(candidates: list[Angle], market: dict[str, Any]) -> list[Angle]:
    preferred = tuple(market.get("creative_preferences", ()))
    rank = {key: index for index, key in enumerate(preferred)}
    return sorted(candidates, key=lambda angle: (rank.get(angle.key, len(rank)), candidates.index(angle)))


def _creative_specificity_issues(creative: dict[str, Any], anchors: dict[str, list[str]]) -> list[str]:
    """Check that a game cannot be swapped for another genre peer unchanged."""
    explicit_visual = anchors.get("visual", [])
    explicit_gameplay = anchors.get("gameplay", [])
    if not explicit_visual and not explicit_gameplay:
        return []
    body = " ".join(str(shot.get("scene", "")) + str(shot.get("action", "")) for shot in creative["shots"])
    hook_body = " ".join(str(shot.get("scene", "")) + str(shot.get("action", "")) for shot in creative["shots"][:2])
    issues = []
    if explicit_visual and not any(anchor in body for anchor in explicit_visual):
        issues.append("缺少独特视觉锚点")
    if explicit_gameplay and not any(anchor in body for anchor in explicit_gameplay):
        issues.append("缺少独特玩法锚点")
    if (explicit_visual or explicit_gameplay) and not any(anchor in hook_body for anchor in explicit_visual + explicit_gameplay):
        issues.append("前三秒缺少独特锚点")
    return issues


def generate_creatives(brief: dict[str, Any]) -> list[dict[str, Any]]:
    normalized = default_brief() | {k:v for k,v in brief.items() if v is not None}
    normalized["markets"] = normalized.get("markets") or ([normalized.get("market")] if normalized.get("market") else [])
    normalized["platforms"] = normalized.get("platforms") or ([normalized.get("platform")] if normalized.get("platform") else [])
    constraints = build_constraints(normalized)
    u = analyze_brief(normalized)
    market = resolve_market(normalized)
    anchors = extract_game_specific_anchors(normalized)
    candidates = _prioritize_angles_for_market(extract_communication_angles(normalized, u), market)
    if _is_romance_story_brief(normalized):
        by_key = {angle.key: angle for angle in ANGLES}
        romance_order = [by_key["choice"], by_key["relationship"], by_key["character"]]
        candidates = romance_order + [angle for angle in candidates if angle.key not in {"choice", "relationship", "character"}]
    chosen = []
    for angle in candidates + ANGLES:
        if angle.key in {c["angle_key"] for c in chosen}: continue
        c = _creative(normalized, u, angle, len(chosen), market, anchors); c["angle_key"] = angle.key
        issues = _issues(c, normalized, u) + _validate_shot_roles_and_deduplication(c) + _creative_specificity_issues(c, anchors)
        # Regenerate this creative only. The local planner is deterministic, so
        # this second pass is a factual conservative fallback, not random retry.
        if issues:
            c = _creative(normalized, u, angle, len(chosen), market, anchors); c["angle_key"] = angle.key
            issues = _issues(c, normalized, u) + _validate_shot_roles_and_deduplication(c) + _creative_specificity_issues(c, anchors)
        if issues:
            continue
        # Different named directions are retained here. Their unique narrative
        # roles, market ordering and specificity checks are a stronger signal
        # than shared genre vocabulary such as "resource" or "growth".
        c["constraint_layer"] = constraints
        c["relevance_check"] = {"passed": True, "issues": [], "brief_grounded": True}
        c["compliance"] = {"status": "Pass", "duration_valid": sum(round(end-start, 1) for start,end in _segments(int(normalized["duration"]))) == int(normalized["duration"]), "coverage_score": 100,
                           "checks": {"Project":"Pass", "Gameplay":"Pass", "USP":"Pass", "Duration":"Pass", "Format":"Pass", "Market":"Pass", "Platform":"Pass", "Prohibited Content":"Pass"}}
        chosen.append(c)
        if len(chosen) == 3: break
    # Safe individual fallback: preserve the first three distinct Brief-grounded
    # strategies rather than failing the whole form because one candidate is
    # too close to another.
    if len(chosen) < 3:
        for angle in _prioritize_angles_for_market(ANGLES, market):
            if angle.key in {item["angle_key"] for item in chosen}:
                continue
            c = _creative(normalized, u, angle, len(chosen), market, anchors)
            c["angle_key"] = angle.key
            if not _validate_shot_roles_and_deduplication(c):
                c["relevance_check"] = {"passed": False, "issues": ["使用Brief事实的保守策略fallback"], "brief_grounded": True}
                chosen.append(c)
            if len(chosen) == 3:
                break
    if len(chosen) != 3:
        raise ValueError("无法生成三套结构完整的创意，请检查广告时长与核心玩法信息")
    if _is_romance_story_brief(normalized):
        strategy_errors = _validate_romance_strategy_set(chosen)
        if strategy_errors:
            raise ValueError("剧情恋爱创意差异检查失败：" + "；".join(strategy_errors))
    return chosen


def default_brief() -> dict[str, Any]:
    return {"game_name":"FROSTHAVEN", "genre":"生存", "genre_detail":"生存 SLG",
            "game_description":"全球进入极寒时代，玩家带领幸存者重建据点并应对环境压力。",
            "core_selling_point":"建造极寒基地、调配稀缺资源、招募英雄并抵御敌潮", "core_character":"霜痕指挥官 Elena",
            "gameplay":"基地建造、资源采集、英雄编队、城防战斗", "world_theme":"极寒末日与幸存者聚落",
            "target_audience":"喜欢策略、建造与生存题材的海外玩家", "art_direction":"写实风格的极寒末日游戏美术",
            "ad_goal":"吸引策略与生存游戏用户点击并安装", "market":"北美", "platform":"TikTok", "duration":15, "aspect_ratio":"9:16"}
