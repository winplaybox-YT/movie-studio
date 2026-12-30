"""Tokenless Creator API client for GitHub Actions OIDC runners."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

CREATOR_API_URL = os.getenv("CREATOR_API_URL", "https://creator-api.winplaybox.in").rstrip("/")
AUDIENCE = "creator-api"
CHUNK_SIZE = 8 * 1024 * 1024


class CreatorClient:
    def __init__(self, api_url: str = CREATOR_API_URL):
        self.api_url = api_url.rstrip("/")
        self.http = httpx.AsyncClient(timeout=120)
        self.token: str | None = None

    async def close(self) -> None:
        await self.http.aclose()

    async def authenticate(self) -> str:
        endpoint = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL")
        request_token = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
        if not endpoint or not request_token:
            raise RuntimeError("GitHub Actions OIDC environment is unavailable")
        parts = urlsplit(endpoint)
        query = urlencode([*parse_qsl(parts.query, keep_blank_values=True), ("audience", AUDIENCE)])
        endpoint = urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))
        response = await self.http.get(endpoint,
            headers={"Authorization": f"Bearer {request_token}", "Accept": "application/json"})
        response.raise_for_status()
        value = response.json().get("value")
        if not isinstance(value, str) or not value:
            raise RuntimeError("GitHub did not issue an OIDC token")
        self.token = value
        return value

    def _headers(self) -> dict[str, str]:
        if not self.token:
            raise RuntimeError("Authenticate before calling Creator")
        return {"Authorization": f"Bearer {self.token}"}

    async def call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        headers = {**self._headers(), **kwargs.pop("headers", {})}
        response = await self.http.request(method, self.api_url + path, headers=headers, **kwargs)
        response.raise_for_status()
        return response

    async def claim(self) -> dict[str, Any] | None:
        response = await self.call("POST", "/v1/movies-runner/claim")
        return None if response.status_code == 204 else response.json()

    async def request(self, request_id: str) -> dict[str, Any]:
        return (await self.call("GET", f"/v1/movies-runner/requests/{request_id}")).json()

    async def progress(self, request_id: str, phase: str, pct: int | None = None, detail: str | None = None) -> None:
        body: dict[str, Any] = {"phase": phase}
        if pct is not None:
            body["pct"] = pct
        if detail:
            body["detail"] = detail[:160]
        await self.call("POST", f"/v1/movies-runner/requests/{request_id}/progress", json=body)

    async def ai(self, request_id: str, system: str, prompt: str) -> str:
        response = await self.call("POST", f"/v1/movies-runner/requests/{request_id}/ai",
            json={"system": system, "prompt": prompt})
        content = response.json().get("content")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Creator AI returned no content")
        return content

    async def upload_video(self, request_id: str, path: Path) -> None:
        offset = 0
        with path.open("rb") as source:
            while chunk := source.read(CHUNK_SIZE):
                response = await self.call("PUT", f"/v1/movies-runner/requests/{request_id}/video",
                    params={"offset": offset}, content=chunk, headers={**self._headers(), "Content-Type": "application/octet-stream"})
                offset = int(response.json()["size"])

    async def result(self, request_id: str, video: Path, thumbnail: Path, captions: Path,
                     script: Path, metadata: dict[str, Any]) -> dict[str, Any]:
        await self.upload_video(request_id, video)
        with thumbnail.open("rb") as thumb, captions.open("rb") as srt, script.open("rb") as screenplay:
            response = await self.call("POST", f"/v1/movies-runner/requests/{request_id}/result",
                data={"status": "done", "metadata": __import__("json").dumps(metadata, ensure_ascii=False),
                      "video_size": str(video.stat().st_size)},
                files={"thumbnail": ("thumbnail.jpg", thumb, "image/jpeg"),
                       "captions": ("captions.srt", srt, "application/x-subrip"),
                       "script": ("script.json", screenplay, "application/json")})
        return response.json()

    async def fail(self, request_id: str, error: str) -> None:
        await self.call("POST", f"/v1/movies-runner/requests/{request_id}/result",
            data={"status": "failed", "error": error[:2000]})
