"""Browser media transport, directory indexes and file boundaries."""

import asyncio

from aiohttp.test_utils import TestClient, TestServer

from scripts.natural_omni.serve import create_app


def test_gallery_index_and_video_ranges(tmp_path):
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    (gallery / "index.html").write_text("<video controls></video>")
    data = bytes(range(256)) * 16
    (gallery / "sample.mp4").write_bytes(data)

    async def exercise():
        async with TestClient(TestServer(create_app(tmp_path))) as client:
            response = await client.get("/gallery")
            assert response.status == 200 and str(response.url).endswith("/gallery/")
            assert "<video" in await response.text()
            for byte_range, expected in [("bytes=0-1", data[:2]), ("bytes=-32", data[-32:])]:
                response = await client.get(
                    "/gallery/sample.mp4", headers={"Range": byte_range}
                )
                assert response.status == 206
                assert response.headers["Accept-Ranges"] == "bytes"
                assert response.headers["Content-Type"] == "video/mp4"
                assert "Content-Range" in response.headers
                assert await response.read() == expected
            response = await client.head("/gallery/sample.mp4")
            assert response.status == 200
            assert int(response.headers["Content-Length"]) == len(data)
            response = await client.get(
                "/gallery/sample.mp4", headers={"Range": "bytes=99999-"}
            )
            assert response.status == 416

    asyncio.run(exercise())


def test_server_does_not_follow_symlinks_outside_root(tmp_path):
    root = tmp_path / "served"
    root.mkdir()
    (tmp_path / "outside.txt").write_text("outside")
    (root / "alias.txt").symlink_to(tmp_path / "outside.txt")

    async def exercise():
        async with TestClient(TestServer(create_app(root))) as client:
            response = await client.get("/alias.txt")
            assert response.status == 404

    asyncio.run(exercise())
