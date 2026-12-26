"""Local .strm episode scanner, share matcher, and point-budget guardrails."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_SE_RE = re.compile(r"\bS(\d{1,2})\s*E(\d{1,3})\b", re.IGNORECASE)
_EP_ONLY_RE = re.compile(r"(?:^|[\s._\-\[\(（])(?:EP?|第)\s*(\d{1,3})(?:集|话)?(?:$|[\s._\-\]\)）])", re.IGNORECASE)
_RANGE_RE = re.compile(r"^(\d{1,4})\s*[-~～]\s*(\d{1,4})$")
_4K_RE = re.compile(r"(?:^|\|)(?:4k|2160p?|uhd|remux)(?:\||$)", re.IGNORECASE)
_HDR_RE = re.compile(r"(?:^|\|)(?:dv|dovi|dolby\s*vision|hdr10\+?|hdr)(?:\||$)", re.IGNORECASE)


def parse_episodes_csv(csv_text: str | None) -> set[int]:
    """Parse Dian115 `episodes_csv` strings such as '1,2,3' or '1-24'."""
    episodes: set[int] = set()
    if not csv_text:
        return episodes
    for raw_part in str(csv_text).split(","):
        part = raw_part.strip()
        if not part:
            continue
        m_range = _RANGE_RE.match(part)
        if m_range:
            start, end = int(m_range.group(1)), int(m_range.group(2))
            lo, hi = (start, end) if start <= end else (end, start)
            episodes.update(range(lo, hi + 1))
        elif part.isdigit():
            episodes.add(int(part))
    return episodes


def scan_local_strm_episodes(strm_dir: Path, season: int = 1) -> set[int]:
    """Scan local .strm filenames for existing episode numbers (0 115 API calls)."""
    found: set[int] = set()
    if not strm_dir.exists():
        return found
    for path in strm_dir.rglob("*.strm"):
        name = path.stem
        m_se = _SE_RE.search(name)
        if m_se:
            if int(m_se.group(1)) == season:
                found.add(int(m_se.group(2)))
            continue
        if season == 1:
            m_ep = _EP_ONLY_RE.search(name)
            if m_ep:
                found.add(int(m_ep.group(1)))
    return found


def is_4k_or_hdr(item: dict[str, Any]) -> bool:
    """Return True if a Dian115 share advertises 4K/2160p/UHD/REMUX or DV/HDR tags."""
    tag = str(item.get("tag") or "")
    decoded = item.get("tag_decoded") or {}
    res = str(decoded.get("resolution") or "")
    hdr = str(decoded.get("hdr") or "")
    if _4K_RE.search(res) or _4K_RE.search(tag):
        return True
    if _HDR_RE.search(hdr) and ("4k" in tag.lower() or "2160" in tag.lower()):
        return True
    return False


def has_chinese_sub(item: dict[str, Any]) -> bool:
    if item.get("has_chinese_subtitle"):
        return True
    kind = str(item.get("subtitle_kind") or "").lower()
    return kind in ("hardcoded_chs", "embedded_chs", "external_chs")


def rank_and_filter_shares(
    items: list[dict[str, Any]],
    missing_episodes: set[int],
    *,
    prefer_4k: bool = True,
    prefer_chn_sub: bool = True,
    max_points_remaining: int = 10,
    skip_paid_if_unlocked: bool = True,
) -> list[dict[str, Any]]:
    """Filter and rank Dian115 share items without spending unnecessary points.

    Rules:
    1. Keep only items covering at least one missing episode (when `missing_episodes`
       is non-empty and the item declares episode metadata).
    2. If `skip_paid_if_unlocked` is True and ANY unlocked item exists among
       candidates, drop all locked paid items (`unlock_cost > 0`).
    3. Block any locked paid item whose `unlock_cost` exceeds `max_points_remaining`.
    4. Rank by: unlocked > free > 4K/HDR (if `prefer_4k`) > missing-episode coverage
       > Chinese subtitle (if `prefer_chn_sub`) > lower cost > larger size.
    """
    candidates: list[tuple[dict[str, Any], int]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        eps = parse_episodes_csv(item.get("episodes_csv"))
        if missing_episodes and eps:
            coverage = len(eps & missing_episodes)
            if coverage == 0:
                continue
        else:
            coverage = int(item.get("episode_count") or 0)
        candidates.append((item, coverage))

    has_unlocked = any(bool(item.get("is_unlocked")) for item, _ in candidates)

    filtered: list[tuple[dict[str, Any], int]] = []
    for item, coverage in candidates:
        unlocked = bool(item.get("is_unlocked"))
        try:
            cost = max(0, int(item.get("unlock_cost") or 0))
        except (TypeError, ValueError):
            cost = 0
        if not unlocked and cost > 0:
            if skip_paid_if_unlocked and has_unlocked:
                continue
            if cost > max_points_remaining:
                continue
        filtered.append((item, coverage))

    def sort_key(entry: tuple[dict[str, Any], int]) -> tuple[Any, ...]:
        item, coverage = entry
        unlocked = bool(item.get("is_unlocked"))
        try:
            cost = 0 if unlocked else max(0, int(item.get("unlock_cost") or 0))
        except (TypeError, ValueError):
            cost = 0
        k4 = is_4k_or_hdr(item) if prefer_4k else False
        chs = has_chinese_sub(item) if prefer_chn_sub else False
        size_bytes = int(item.get("total_size_bytes") or 0)
        return (
            not unlocked,
            cost > 0,
            not k4,
            -coverage,
            not chs,
            cost,
            -size_bytes,
        )

    filtered.sort(key=sort_key)
    return [item for item, _ in filtered]
