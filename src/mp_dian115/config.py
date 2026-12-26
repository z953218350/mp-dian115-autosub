"""Configuration loader with YAML and environment variable overrides."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AppConfig:
    base_url: str = "https://m.dian115.com"
    api_key: str = ""
    sdk_module: str = "dian115_openapi_sdk"
    checkin_mode: str = "lucky"
    moviepilot_url: str = "http://127.0.0.1:3000"
    moviepilot_api_token: str = ""
    strm_root: str = "/strm"
    prefer_4k: bool = True
    prefer_chn_sub: bool = True
    skip_paid_if_unlocked: bool = True
    max_points_per_sub: int = 10
    max_points_per_run: int = 20


def load_config(path: str | Path) -> AppConfig:
    """Load configuration from a YAML file with optional env overrides."""
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError as exc:
        raise RuntimeError("请先安装 PyYAML：pip install PyYAML") from exc

    cfg_path = Path(path)
    raw: dict[str, Any] = {}
    if cfg_path.exists():
        loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded, dict):
            raw = loaded

    d115 = raw.get("dian115") or {}
    mp = raw.get("moviepilot") or {}
    lib = raw.get("library") or {}
    pol = raw.get("policy") or {}

    mode = str(d115.get("checkin_mode") or "lucky").strip().lower()
    if mode not in ("normal", "lucky"):
        raise ValueError(f"Unsupported checkin_mode: {mode!r} (expected 'normal' or 'lucky')")

    return AppConfig(
        base_url=str(d115.get("base_url") or "https://m.dian115.com").rstrip("/"),
        api_key=os.environ.get("DIAN115_API_KEY") or str(d115.get("api_key") or ""),
        sdk_module=str(d115.get("sdk_module") or "dian115_openapi_sdk"),
        checkin_mode=mode,
        moviepilot_url=str(mp.get("url") or "http://127.0.0.1:3000").rstrip("/"),
        moviepilot_api_token=os.environ.get("MOVIEPILOT_API_TOKEN") or str(mp.get("api_token") or ""),
        strm_root=str(lib.get("strm_root") or "/strm"),
        prefer_4k=bool(pol.get("prefer_4k", True)),
        prefer_chn_sub=bool(pol.get("prefer_chn_sub", True)),
        skip_paid_if_unlocked=bool(pol.get("skip_paid_if_unlocked", True)),
        max_points_per_sub=int(pol.get("max_points_per_sub", 10)),
        max_points_per_run=int(pol.get("max_points_per_run", 20)),
    )
