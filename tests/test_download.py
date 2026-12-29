"""Exercise the downloader on an owned, loopback-only media fixture."""

import functools
import http.server
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from media import download, probe


@pytest.mark.skipif(not shutil.which("yt-dlp"), reason="requires yt-dlp")
def test_local_transfer(tmp_path, monkeypatch):
    server_dir = tmp_path / "server"
    server_dir.mkdir()
    source = Path(__file__).parent.resolve() / "fixtures" / "Thử nghiệm.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(source), "-c", "copy", "-f", "hls", "video.m3u8"],
        cwd=server_dir,
        check=True,
    )
    (server_dir / "master.m3u8").write_text(
        "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=500000,RESOLUTION=640x360\nvideo.m3u8\n"
    )
    monkeypatch.chdir(tmp_path)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=server_dir)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            stats = []
            target = download(
                f"http://127.0.0.1:{server.server_port}/master.m3u8",
                1080,
                lambda v, **details: stats.append((v, details)),
            )
            assert (
                probe(target)["height"] == 360
                and abs(probe(target)["duration"] - probe(source)["duration"]) < 0.2
            )
            assert stats and stats[-1][0] > 0.9
        finally:
            server.shutdown()
            thread.join()
