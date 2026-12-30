import asyncio

import httpx

from studio.creator import CreatorClient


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
