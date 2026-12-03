"""Loads config/*.yaml and .env once. Everything else reads settings from here."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
SNAPSHOTS = DATA / "snapshots"
PROOF = DATA / "proof"
OUTPUT = ROOT / "output"
MODELS = ROOT / "models"
for _d in (DATA, SNAPSHOTS, PROOF, OUTPUT, MODELS):
    _d.mkdir(parents=True, exist_ok=True)


def _load(name: str) -> dict[str, Any]:
    with open(ROOT / "config" / name, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache
def settings() -> dict[str, Any]:
    return _load("settings.yaml")


@lru_cache
def zones_cfg() -> dict[str, Any]:
    return _load("zones.yaml")


@lru_cache
def cameras_cfg() -> list[dict[str, Any]]:
    return _load("cameras.yaml").get("cameras", [])


def S(path: str, default: Any = None) -> Any:
    """Dotted lookup into settings.yaml, e.g. S('thresholds.auto_confirm')."""
    cur: Any = settings()
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def db_path() -> Path:
    p = os.getenv("AMBER_DB")
    return Path(p) if p else DATA / "app.db"


def site_secret() -> bytes:
    return os.getenv("SITE_SECRET", "amber-demo-site-secret").encode()
