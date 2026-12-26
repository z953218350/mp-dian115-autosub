"""CLI entry point for MoviePilot-Dian115 auto check-in and 4K sync."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .config import load_config
from .matcher import rank_and_filter_shares, scan_local_strm_episodes
from .moviepilot import MoviePilotClient
from .sdk_adapter import Dian115SDKAdapter


def _build_sdk(cfg: Any) -> Dian115SDKAdapter:
    return Dian115SDKAdapter(
        base_url=cfg.base_url,
        api_key=cfg.api_key,
        sdk_module=cfg.sdk_module,
    )


def _find_strm_dir(strm_root: Path, tmdb_id: int) -> Path | None:
    if not strm_root.exists():
        return None
    token = str(tmdb_id)
    for child in strm_root.rglob(f"*{token}*"):
        if child.is_dir() and f"tmdb" in child.name.lower() and token in child.name:
            return child
    return None


def cmd_me(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    sdk = _build_sdk(cfg)
    print(json.dumps(sdk.me(), ensure_ascii=False, indent=2))
    return 0


def cmd_checkin(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    sdk = _build_sdk(cfg)
    mode = args.mode or cfg.checkin_mode
    print(json.dumps(sdk.signin(mode=mode), ensure_ascii=False, indent=2))
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    mp = MoviePilotClient(cfg.moviepilot_url, cfg.moviepilot_api_token)
    sdk = _build_sdk(cfg)
    subscribes = mp.list_subscribes()
    strm_root = Path(cfg.strm_root)
    spent_total = 0

    for sub in subscribes:
        state = str(sub.get("state") or "")
        if state not in ("N", "R"):
            continue
        if str(sub.get("media_source") or "") not in ("themoviedb", ""):
            continue
        raw_mid = str(sub.get("media_id") or sub.get("tmdbid") or "").strip()
        if not raw_mid.isdigit():
            continue
        tmdb_id = int(raw_mid)
        season = int(sub.get("season") or 1)
        total_ep = int(sub.get("total_episode") or 0)
        media_type = "movie" if str(sub.get("type") or "") == "电影" else "tv"

        missing: set[int] = set()
        if media_type == "tv" and total_ep > 0:
            show_dir = _find_strm_dir(strm_root, tmdb_id)
            local_eps = scan_local_strm_episodes(show_dir, season=season) if show_dir else set()
            missing = set(range(1, total_ep + 1)) - local_eps
            if not missing:
                print(f"[SKIP] {sub.get('name')} S{season:02d}: 本地 .strm 已齐全")
                continue

        res = sdk.list_shares(
            tmdb_id=tmdb_id,
            media_type=media_type,
            season=season if media_type == "tv" else None,
            share_kind="115",
            res="4K" if cfg.prefer_4k else None,
        )
        items = (res.get("items") or res.get("data", {}).get("items") or []) if isinstance(res, dict) else []
        remaining = min(cfg.max_points_per_sub, max(0, cfg.max_points_per_run - spent_total))
        ranked = rank_and_filter_shares(
            items,
            missing,
            prefer_4k=cfg.prefer_4k,
            prefer_chn_sub=cfg.prefer_chn_sub,
            max_points_remaining=remaining,
            skip_paid_if_unlocked=cfg.skip_paid_if_unlocked,
        )
        if not ranked:
            print(f"[NONE] {sub.get('name')} (tmdb={tmdb_id}): 无符合预算与画质条件的候选分享")
            continue

        top = ranked[0]
        cost = 0 if top.get("is_unlocked") else max(0, int(top.get("unlock_cost") or 0))
        if args.dry_run:
            print(
                f"[DRY-RUN] {sub.get('name')} (tmdb={tmdb_id}) -> "
                f"share_id={top.get('share_id')} unlocked={bool(top.get('is_unlocked'))} cost={cost} "
                f"episodes={top.get('episodes_csv')}"
            )
            continue

        unlocked_resp = sdk.unlock(
            share_id=int(top["share_id"]),
            resource_id=int(top["resource_id"]) if top.get("resource_id") else None,
        )
        spent_total += cost
        print(
            f"[UNLOCKED] {sub.get('name')} (tmdb={tmdb_id}) share_id={top.get('share_id')} "
            f"cost={cost} resp_code={unlocked_resp.get('code')}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mp-dian115", description="MoviePilot + Dian115 自动签到与 4K 追剧助手")
    sub = parser.add_subparsers(dest="command", required=True)

    p_me = sub.add_parser("me", help="查询当前积分、VIP 状态和剩余额度")
    p_me.add_argument("--config", default="config.yaml")
    p_me.set_defaults(func=cmd_me)

    p_in = sub.add_parser("checkin", help="执行每日签到")
    p_in.add_argument("--config", default="config.yaml")
    p_in.add_argument("--mode", choices=("normal", "lucky"), default=None)
    p_in.set_defaults(func=cmd_checkin)

    p_sync = sub.add_parser("sync", help="比对 MoviePilot 订阅与本地 .strm 并按预算筛选/解锁 4K 资源")
    p_sync.add_argument("--config", default="config.yaml")
    p_sync.add_argument("--dry-run", action="store_true", help="仅演练筛选结果，不调用 unlock")
    p_sync.set_defaults(func=cmd_sync)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
