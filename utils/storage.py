"""Simple JSON and CSV persistence; no database is needed for the demo."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
PROJECT_FILE = DATA_DIR / "project.json"
PERFORMANCE_FILE = DATA_DIR / "performance.csv"
NEXT_AB_TEST_FILE = DATA_DIR / "next_ab_test.json"


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def save_project(brief: dict[str, Any], creatives: list[dict[str, Any]]) -> None:
    _ensure_data_dir()
    payload = {"brief": brief, "creatives": creatives}
    temporary = PROJECT_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(PROJECT_FILE)


def load_project() -> dict[str, Any] | None:
    if not PROJECT_FILE.exists():
        return None
    try:
        payload = json.loads(PROJECT_FILE.read_text(encoding="utf-8"))
        # One-way compatibility migration for projects saved before `shots`
        # became the canonical storyboard collection.
        for creative in payload.get("creatives", []):
            if "shots" not in creative and creative.get("storyboard"):
                creative["shots"] = creative.pop("storyboard")
                for legacy in creative["shots"]:
                    legacy.setdefault("id", legacy.get("镜头", ""))
                    legacy.setdefault("duration", legacy.get("时间", ""))
                    legacy.setdefault("title", legacy.get("字幕", ""))
                    legacy.setdefault("camera", f"{legacy.get('镜头景别', '')} · {legacy.get('镜头运动', '')}")
                    legacy.setdefault("scene", legacy.get("画面", ""))
                    legacy.setdefault("action", legacy.get("人物动作", ""))
                    legacy.setdefault("material_type", legacy.get("素材类型", ""))
        return payload
    except (json.JSONDecodeError, OSError, TypeError):
        return None


def save_performance(df: pd.DataFrame) -> None:
    _ensure_data_dir()
    temporary = PERFORMANCE_FILE.with_suffix(".tmp")
    df.to_csv(temporary, index=False, encoding="utf-8-sig")
    temporary.replace(PERFORMANCE_FILE)


def load_performance() -> pd.DataFrame | None:
    if not PERFORMANCE_FILE.exists():
        return None
    try:
        data = pd.read_csv(PERFORMANCE_FILE, encoding="utf-8-sig")
        expected = {"creative_id", "impressions", "clicks", "installs", "spend"}
        return data if expected.issubset(data.columns) else None
    except (OSError, pd.errors.ParserError):
        return None


def save_next_ab_test(test_state: dict[str, Any] | None) -> None:
    """Persist only the controlled B-vs-variant test relationship and inputs."""
    _ensure_data_dir()
    if test_state is None:
        if NEXT_AB_TEST_FILE.exists():
            NEXT_AB_TEST_FILE.unlink()
        return
    temporary = NEXT_AB_TEST_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(test_state, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(NEXT_AB_TEST_FILE)


def load_next_ab_test() -> dict[str, Any] | None:
    if not NEXT_AB_TEST_FILE.exists():
        return None
    try:
        payload = json.loads(NEXT_AB_TEST_FILE.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else None
    except (json.JSONDecodeError, OSError, TypeError):
        return None
