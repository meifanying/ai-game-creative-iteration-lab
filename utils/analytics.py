"""Performance metric calculations for creative tests."""

from __future__ import annotations

import math

import pandas as pd


REQUIRED_COLUMNS = ["creative_id", "impressions", "clicks", "installs", "spend"]


def validate_performance(df: pd.DataFrame) -> list[str]:
    """Return human-readable validation errors without mutating the data."""
    errors: list[str] = []
    for row in df.to_dict("records"):
        creative_id = row["creative_id"]
        values = {name: float(row[name]) for name in REQUIRED_COLUMNS[1:]}
        if any(value < 0 for value in values.values()):
            errors.append(f"{creative_id}：数据不能为负数。")
        if values["clicks"] > values["impressions"]:
            errors.append(f"{creative_id}：Clicks 不能大于 Impressions。")
        if values["installs"] > values["clicks"]:
            errors.append(f"{creative_id}：Installs 不能大于 Clicks。")
    return errors


def calculate_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate CTR, CVR and CPI safely; CPI is NaN when installs are zero."""
    result = df[REQUIRED_COLUMNS].copy()
    for column in ["impressions", "clicks", "installs", "spend"]:
        result[column] = pd.to_numeric(result[column], errors="coerce").fillna(0)

    result["ctr"] = result.apply(
        lambda row: row["clicks"] / row["impressions"] if row["impressions"] > 0 else 0.0,
        axis=1,
    )
    result["cvr"] = result.apply(
        lambda row: row["installs"] / row["clicks"] if row["clicks"] > 0 else 0.0,
        axis=1,
    )
    result["cpi"] = result.apply(
        lambda row: row["spend"] / row["installs"] if row["installs"] > 0 else math.nan,
        axis=1,
    )
    return result


def empty_performance(creative_ids: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"creative_id": creative_id, "impressions": 0, "clicks": 0, "installs": 0, "spend": 0.0}
            for creative_id in creative_ids
        ]
    )


def demo_performance() -> pd.DataFrame:
    """Clearly fictional values designed to demonstrate contrasting outcomes."""
    return pd.DataFrame(
        [
            {"creative_id": "Creative A", "impressions": 62000, "clicks": 1984, "installs": 258, "spend": 3612.0},
            {"creative_id": "Creative B", "impressions": 60000, "clicks": 2520, "installs": 252, "spend": 3780.0},
            {"creative_id": "Creative C", "impressions": 64000, "clicks": 2176, "installs": 326, "spend": 3912.0},
        ]
    )


def analyze_performance(metrics: pd.DataFrame, creatives: list[dict]) -> dict | None:
    """Turn metrics into cautious creative hypotheses and a next iteration."""
    if metrics.empty or (metrics["impressions"] <= 0).any():
        return None

    creative_map = {item["creative_id"]: item for item in creatives}
    ctr_row = metrics.loc[metrics["ctr"].idxmax()]
    cvr_row = metrics.loc[metrics["cvr"].idxmax()]
    valid_cpi = metrics.dropna(subset=["cpi"])
    cpi_row = valid_cpi.loc[valid_cpi["cpi"].idxmin()] if not valid_cpi.empty else None

    ctr_creative = creative_map[ctr_row["creative_id"]]
    cvr_creative = creative_map[cvr_row["creative_id"]]
    cpi_creative = creative_map[cpi_row["creative_id"]] if cpi_row is not None else None

    score = metrics.copy()
    score["ctr_rank"] = score["ctr"].rank(ascending=False, method="min")
    score["cvr_rank"] = score["cvr"].rank(ascending=False, method="min")
    score["cpi_rank"] = score["cpi"].rank(ascending=True, method="min", na_option="bottom")
    score["total_rank"] = score[["ctr_rank", "cvr_rank", "cpi_rank"]].sum(axis=1)
    overall_id = score.loc[score["total_rank"].idxmin(), "creative_id"]

    same_winner = ctr_row["creative_id"] == cvr_row["creative_id"]
    if same_winner:
        summary = (
            f"{ctr_row['creative_id']} 同时取得最高 CTR 与 CVR。下一轮优先保留其完整叙事结构，"
            "只对字幕、节奏与 CTA 做单变量测试。"
        )
        change = ["减少同时修改多个核心元素，避免无法判断提升来源", "为中后段补充更明确的产品画面与品牌识别"]
    else:
        summary = (
            f"{ctr_row['creative_id']} 的点击吸引力最强，但 {cvr_row['creative_id']} 的安装转化更好。"
            f"下一轮组合前者的“{ctr_creative['hook_type']}”与后者的“{cvr_creative['creative_type']}”中段。"
        )
        change = [
            f"把 {ctr_row['creative_id']} 中段替换为 {cvr_row['creative_id']} 的核心玩法证明",
            "让广告承诺与真实玩法更一致，降低点击后预期落差",
        ]

    return {
        "best_ctr": {
            "creative_id": ctr_row["creative_id"],
            "value": float(ctr_row["ctr"]),
            "explanation": (
                f"“{ctr_creative['hook_type']}”可能更容易在前三秒获得注意。"
                "这是基于当前模拟样本的创意假设，需要下一轮单变量测试验证。"
            ),
        },
        "best_cvr": {
            "creative_id": cvr_row["creative_id"],
            "value": float(cvr_row["cvr"]),
            "explanation": (
                f"“{cvr_creative['creative_type']}”对玩法回报的展示可能更能推动下载。"
                "高 CVR 不等于因果结论，仍需结合受众和落地页继续验证。"
            ),
        },
        "best_cpi": {
            "creative_id": cpi_row["creative_id"] if cpi_row is not None else "暂无",
            "value": float(cpi_row["cpi"]) if cpi_row is not None else None,
            "explanation": (
                f"{cpi_row['creative_id']} 在当前模拟预算下获得最低安装成本。"
                if cpi_row is not None else "当前没有安装，暂时无法计算 CPI。"
            ),
        },
        "overall_id": overall_id,
        "summary": summary,
        "creative_d": {
            "name": "Creative D｜Hybrid Iteration",
            "structure": (
                f"{ctr_row['creative_id']} 角色/冲突 Hook → "
                f"{cvr_row['creative_id']} 玩法证明 → 核心卖点强化 → CTA"
            ),
            "keep": [
                f"保留 {ctr_row['creative_id']} 前 3 秒 Hook：{ctr_creative['hook_type']}",
                f"保留 {cvr_row['creative_id']} 中段的 {cvr_creative['creative_type']} 玩法反馈",
                f"延续 {cvr_creative['cta']} 的行动导向，但在结尾更早出现",
            ],
            "change": change,
            "test": ["Hook 主角", "Hook 字幕", "前 3 秒剪辑节奏", "核心玩法镜头", "CTA 出现时间", "角色特写景别"],
        },
    }
