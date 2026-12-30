import asyncio
from urllib.parse import parse_qs

import httpx

import studio.creator as creator_module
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


def test_client_refreshes_old_token_and_retries_401_including_fail(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.test/oidc?existing=keep")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-token")
    clock = [0.0]
    monkeypatch.setattr(creator_module, "monotonic", lambda: clock[0])
    issued_tokens = []
    api_auth = []
    fail_rejections = [0]

    def handle(request):
        if request.url.host == "token.test":
            token = f"token-{len(issued_tokens) + 1}"
            issued_tokens.append(token)
            return httpx.Response(200, json={"value": token})
        authorization = request.headers["authorization"]
        api_auth.append(authorization)
        if request.url.path == "/data" and authorization == "Bearer token-1":
            return httpx.Response(401)
        if request.url.path.endswith("/result") and fail_rejections[0] == 0:
            fail_rejections[0] += 1
            return httpx.Response(401)
        return httpx.Response(200, json={})

    async def run():
        client = CreatorClient("https://creator.test")
        await client.close()
        client.http = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        try:
            await client.call("GET", "/data")
            clock[0] = 241
            await client.fail("request-id", "render failed")
        finally:
            await client.close()

    asyncio.run(run())
    assert issued_tokens == ["token-1", "token-2", "token-3", "token-4"]
    assert api_auth == ["Bearer token-1", "Bearer token-2", "Bearer token-3", "Bearer token-4"]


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
        client.token_minted_at = creator_module.monotonic()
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
