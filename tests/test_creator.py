import asyncio
from urllib.parse import parse_qs

import httpx

from studio.creator import CreatorClient


def test_authenticate_appends_audience_without_dropping_oidc_query(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.test/oidc?existing=keep&scope=runner")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-token")
    received = []

    def handle(request):
        received.append(request)
        return httpx.Response(200, json={"value": "oidc-token"})

    async def run():
        client = CreatorClient("https://creator.test")
        await client.close()
        client.http = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        try:
            assert await client.authenticate() == "oidc-token"
        finally:
            await client.close()

    asyncio.run(run())
    assert parse_qs(received[0].url.query.decode()) == {
        "existing": ["keep"], "scope": ["runner"], "audience": ["creator-api"]}


def test_chunk_upload_merges_auth_and_content_type_headers(tmp_path):
    async def run():
        received = []

        def handle(request):
            received.append(request)
            return httpx.Response(200, json={"size": len(request.content)})

        client = CreatorClient("https://creator.test")
        await client.close()
        client.http = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        client.token = "runner-token"
        video = tmp_path / "movie.mp4"
        video.write_bytes(b"movie")
        try:
            await client.upload_video("request-id", video)
        finally:
            await client.close()

        assert len(received) == 1
        assert received[0].headers["authorization"] == "Bearer runner-token"
        assert received[0].headers["content-type"] == "application/octet-stream"
        assert received[0].url.params["offset"] == "0"
        assert received[0].content == b"movie"

    asyncio.run(run())
