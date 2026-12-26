"""Minimal MoviePilot HTTP client for reading active TV/movie subscriptions."""

from __future__ import annotations

from typing import Any


class MoviePilotClient:
    def __init__(self, base_url: str, api_token: str, timeout: float = 20.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self.timeout = timeout

    def list_subscribes(self) -> list[dict[str, Any]]:
        import httpx

        url = f"{self.base_url}/api/v1/subscribe/"
        headers = {"X-API-KEY": self.api_token} if self.api_token else {}
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("data"), list):
            return data["data"]
        return []
