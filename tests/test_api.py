import os
import tempfile
from unittest.mock import patch, AsyncMock, MagicMock
import pytest
from pydantic import ValidationError
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.downloader import DownloadResult, download_audio, cleanup_task_files
from app.schemas import (
    AudioFormat,
    ConvertAcceptedResponse,
    ConvertRequest,
    TaskStatus,
    TaskStatusResponse,
)

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.mark.anyio
async def test_get_root_serves_html():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")
        assert "Baixa YouTube" in response.text

ADS_TXT_LINE = "google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0"
ADS_SCRIPT_CLIENT = "adsbygoogle.js?client=ca-pub-2371359565933407"
# SHA-256 do trecho <body>...</html> de app/static/index.html no estado pré-feature.
PRE_FEATURE_BODY_SHA256 = "e65edb0388aca2e450d2b0186d0adcca7de509754d3198e666c13e46ad6c884f"


def _extract_body(html: str) -> str:
    start = html.index("<body")
    return html[start:]


@pytest.mark.anyio
async def test_ads_txt_endpoint_returns_exact_line():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/ads.txt")
        assert response.status_code == 200
        assert "text/plain" in response.headers.get("content-type", "")
        assert response.text.strip() == ADS_TXT_LINE
    import os
    from app.main import STATIC_DIR
    ads_path = os.path.join(STATIC_DIR, "ads.txt")
    assert os.path.exists(ads_path)
    with open(ads_path, "r", encoding="utf-8") as f:
        assert f.read().strip() == ADS_TXT_LINE


@pytest.mark.anyio
async def test_ads_script_present_once_in_head():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        html = response.text
    assert html.count(ADS_SCRIPT_CLIENT) == 1
    head_start = html.index("<head>")
    head_end = html.index("</head>")
    head = html[head_start:head_end]
    assert ADS_SCRIPT_CLIENT in head
    script_tag = (
        '<script async src="https://pagead2.googlesyndication.com/pagead/js/'
        'adsbygoogle.js?client=ca-pub-2371359565933407" crossorigin="anonymous"></script>'
    )
    assert script_tag in head
    assert "async" in script_tag
    assert 'crossorigin="anonymous"' in script_tag


@pytest.mark.anyio
async def test_no_visible_ad_blocks():
    import re
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        html = response.text
    for match in re.finditer(r"<ins\b[^>]*>", html, flags=re.IGNORECASE):
        assert "adsbygoogle" not in match.group(0)


@pytest.mark.anyio
async def test_body_unchanged_by_ads_verification():
    import hashlib
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        html = response.text
    body = _extract_body(html)
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == PRE_FEATURE_BODY_SHA256


@pytest.mark.anyio
async def test_convert_invalid_payload():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Invalid format
        response = await client.post("/api/convert", json={"url": "https://youtube.com/watch?v=123", "format": "exe"})
        assert response.status_code in (400, 422)

        # Missing URL
        response = await client.post("/api/convert", json={"format": "mp3"})
        assert response.status_code == 422

        # Invalid URL schema
        response = await client.post("/api/convert", json={"url": "not-a-valid-url", "format": "mp3"})
        assert response.status_code in (400, 422)

async def _wait_for_terminal_status(client, status_url, timeout=5.0):
    import asyncio
    import time
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = await client.get(status_url)
        assert response.status_code == 200
        last = response.json()
        if last["status"] in ("completed", "failed"):
            return last
        await asyncio.sleep(0.01)
    raise AssertionError(f"Status não finalizou a tempo: {last}")


async def _wait_for_task_store(task_id, timeout=5.0):
    import asyncio
    import time
    from app.main import active_downloads
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = active_downloads.get(task_id)
        if data and data.get("status") in (TaskStatus.completed, TaskStatus.failed):
            return data
        await asyncio.sleep(0.01)
    raise AssertionError(f"Tarefa não finalizou a tempo: {active_downloads.get(task_id)}")


@pytest.mark.anyio
async def test_convert_success():
    fake_temp_dir = tempfile.mkdtemp()
    fake_file = os.path.join(fake_temp_dir, "test_audio.mp3")
    with open(fake_file, "wb") as f:
        f.write(b"ID3fakeaudiodata")

    mock_result = DownloadResult(
        task_id="test-task-123",
        title="Test Song",
        file_path=fake_file,
        format="mp3",
        temp_dir=fake_temp_dir
    )

    with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
        mock_download.return_value = mock_result
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "format": "mp3"
            })
            assert response.status_code == 202
            data = response.json()
            task_id = data["task_id"]
            assert task_id
            assert data["status_url"] == f"/api/status/{task_id}"
            assert "download_url" not in data

            task_data = await _wait_for_task_store(task_id)
            assert task_data["status"] == TaskStatus.completed
            assert task_data["file_path"] == fake_file

            dl = await client.get(f"/api/download/{task_id}")
            assert dl.status_code == 200
            assert dl.content == b"ID3fakeaudiodata"


@pytest.mark.anyio
async def test_convert_returns_202_immediately_with_slow_download():
    import asyncio
    import time
    from app.main import active_downloads

    release = asyncio.Event()
    observed_statuses = []

    async def slow_download(url, audio_format, task_id):
        observed_statuses.append(active_downloads[task_id]["status"])
        await release.wait()
        return DownloadResult(
            task_id=task_id,
            title="Slow Song",
            file_path=os.path.join(tempfile.gettempdir(), "slow.mp3"),
            format=audio_format,
            temp_dir=tempfile.mkdtemp(),
        )

    with patch("app.main.download_audio", side_effect=slow_download):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            started = time.monotonic()
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=slow",
                "format": "mp3",
            })
            elapsed = time.monotonic() - started
            assert response.status_code == 202
            assert elapsed < 2.0
            data = response.json()
            task_id = data["task_id"]
            status_url = data["status_url"]

            # A resposta voltou enquanto o download ainda está bloqueado.
            await asyncio.sleep(0)
            assert active_downloads[task_id]["status"] == TaskStatus.processing
            assert observed_statuses == [TaskStatus.processing]

            release.set()
            task_data = await _wait_for_task_store(task_id)
            assert task_data["status"] == TaskStatus.completed
            assert status_url == f"/api/status/{task_id}"


@pytest.mark.anyio
async def test_convert_registers_task_as_pending():
    from unittest.mock import patch as _patch
    from app.main import active_downloads

    created = []

    def fake_create_task(coro):
        created.append(coro)
        coro.close()
        return MagicMock()

    with _patch("app.main.asyncio.create_task", side_effect=fake_create_task):
        with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/api/convert", json={
                    "url": "https://www.youtube.com/watch?v=pending",
                    "format": "mp3",
                })
                assert response.status_code == 202
                task_id = response.json()["task_id"]
                assert active_downloads[task_id]["status"] == TaskStatus.pending
                mock_download.assert_not_awaited()
    active_downloads.pop(task_id, None)

def test_convert_request_and_format_unchanged():
    req = ConvertRequest(url="https://www.youtube.com/watch?v=abc", format="m4a")
    assert req.format == AudioFormat.m4a
    with pytest.raises(ValidationError):
        ConvertRequest(url="ftp://example.com/video", format="mp3")
    with pytest.raises(ValidationError):
        ConvertRequest(url="https://example.com/video", format="exe")


def test_convert_accepted_response_schema():
    resp = ConvertAcceptedResponse(task_id="abc", status_url="/api/status/abc")
    assert resp.task_id == "abc"
    assert resp.status_url == "/api/status/abc"
    with pytest.raises(ValidationError):
        ConvertAcceptedResponse(task_id="abc")


def test_task_status_schema_accepts_all_four_states():
    for status in ("pending", "processing", "completed", "failed"):
        resp = TaskStatusResponse(task_id="t1", status=status)
        assert resp.status == TaskStatus(status)
    assert {s.value for s in TaskStatus} == {"pending", "processing", "completed", "failed"}
    with pytest.raises(ValidationError):
        TaskStatusResponse(task_id="t1", status="unknown")


def test_task_status_schema_conditional_fields():
    # download_url só em completed
    ok = TaskStatusResponse(
        task_id="t1",
        status=TaskStatus.completed,
        download_url="/api/download/t1",
    )
    assert ok.download_url == "/api/download/t1"
    for status in (TaskStatus.pending, TaskStatus.processing, TaskStatus.failed):
        with pytest.raises(ValidationError):
            TaskStatusResponse(
                task_id="t1",
                status=status,
                download_url="/api/download/t1",
            )

    # error_message só em failed
    ok_failed = TaskStatusResponse(
        task_id="t1",
        status=TaskStatus.failed,
        error_message="Não foi possível baixar este vídeo agora. Tente outro link.",
    )
    assert ok_failed.error_message.startswith("Não foi possível")
    for status in (TaskStatus.pending, TaskStatus.processing, TaskStatus.completed):
        with pytest.raises(ValidationError):
            TaskStatusResponse(
                task_id="t1",
                status=status,
                error_message="erro",
            )


@pytest.mark.anyio
async def test_download_file_and_cleanup():
    fake_temp_dir = tempfile.mkdtemp()
    fake_file = os.path.join(fake_temp_dir, "test_audio.mp3")
    with open(fake_file, "wb") as f:
        f.write(b"ID3fakeaudiodata")

    # Register task directly in app storage for the test
    from app.main import active_downloads
    task_id = "download-test-task"
    active_downloads[task_id] = {
        "file_path": fake_file,
        "filename": "Test Song.mp3",
        "format": "mp3",
        "temp_dir": fake_temp_dir
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(f"/api/download/{task_id}")
        assert response.status_code == 200
        assert response.content == b"ID3fakeaudiodata"
        cd_header = response.headers.get("content-disposition", "")
        assert cd_header.startswith("attachment;")
        assert "Test" in cd_header and "mp3" in cd_header

    # Check cleanup occurred (File and temp_dir removed)
    assert not os.path.exists(fake_file)
    assert not os.path.exists(fake_temp_dir)
    assert task_id not in active_downloads

@pytest.mark.anyio
async def test_convert_yt_dlp_failure():
    from app.downloader import DownloaderError
    with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
        mock_download.side_effect = DownloaderError("Video unavailable: Incomplete YouTube ID")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=invalid",
                "format": "mp3"
            })
            assert response.status_code == 202
            data = response.json()
            task_data = await _wait_for_task_store(data["task_id"])
            assert task_data["status"] == TaskStatus.failed
            assert task_data["error_message"] == (
                "Não foi possível baixar este vídeo agora. Tente outro link."
            )
            assert "Video unavailable" not in task_data["error_message"]

@pytest.mark.anyio
async def test_status_endpoint_all_states():
    from app.main import active_downloads
    ids = {
        "status-pending": {
            "status": TaskStatus.pending,
        },
        "status-processing": {
            "status": TaskStatus.processing,
        },
        "status-completed": {
            "status": TaskStatus.completed,
            "file_path": "/tmp/x.mp3",
        },
        "status-failed": {
            "status": TaskStatus.failed,
            "error_message": "Não foi possível baixar este vídeo agora. Tente outro link.",
        },
    }
    active_downloads.update(ids)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            pending = await client.get("/api/status/status-pending")
            assert pending.status_code == 200
            assert pending.json() == {"task_id": "status-pending", "status": "pending"}

            processing = await client.get("/api/status/status-processing")
            assert processing.status_code == 200
            assert processing.json() == {"task_id": "status-processing", "status": "processing"}

            completed = await client.get("/api/status/status-completed")
            assert completed.status_code == 200
            assert completed.json() == {
                "task_id": "status-completed",
                "status": "completed",
                "download_url": "/api/download/status-completed",
            }

            failed = await client.get("/api/status/status-failed")
            assert failed.status_code == 200
            assert failed.json() == {
                "task_id": "status-failed",
                "status": "failed",
                "error_message": "Não foi possível baixar este vídeo agora. Tente outro link.",
            }
    finally:
        for task_id in ids:
            active_downloads.pop(task_id, None)


@pytest.mark.anyio
async def test_task_status_transitions_pending_processing_completed():
    import asyncio
    from app.main import active_downloads

    release = asyncio.Event()
    seen_during_download = {}

    async def slow_download(url, audio_format, task_id):
        seen_during_download["status"] = active_downloads[task_id]["status"]
        await release.wait()
        fake_temp_dir = tempfile.mkdtemp()
        fake_file = os.path.join(fake_temp_dir, "transition.mp3")
        with open(fake_file, "wb") as f:
            f.write(b"data")
        return DownloadResult(
            task_id=task_id,
            title="Transition",
            file_path=fake_file,
            format=audio_format,
            temp_dir=fake_temp_dir,
        )

    with patch("app.main.download_audio", side_effect=slow_download):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=transition",
                "format": "mp3",
            })
            assert response.status_code == 202
            data = response.json()
            task_id = data["task_id"]

            # Logo após o 202 a tarefa ainda não concluiu (pending ou já
            # agendada como processing).
            assert active_downloads[task_id]["status"] in (
                TaskStatus.pending,
                TaskStatus.processing,
            )

            await asyncio.sleep(0)
            # Worker iniciou: processing, e o status endpoint reflete isso.
            assert active_downloads[task_id]["status"] == TaskStatus.processing
            processing = await client.get(data["status_url"])
            assert processing.status_code == 200
            assert processing.json() == {"task_id": task_id, "status": "processing"}
            assert seen_during_download["status"] == TaskStatus.processing

            release.set()
            final = await _wait_for_terminal_status(client, data["status_url"])
            assert final == {
                "task_id": task_id,
                "status": "completed",
                "download_url": f"/api/download/{task_id}",
            }


@pytest.mark.anyio
async def test_task_status_transitions_pending_processing_failed():
    import asyncio
    from app.main import active_downloads
    from app.downloader import DownloaderError

    release = asyncio.Event()
    seen_during_download = {}

    async def slow_failing_download(url, audio_format, task_id):
        seen_during_download["status"] = active_downloads[task_id]["status"]
        await release.wait()
        raise DownloaderError("erro tecnico", stderr="ERROR: full stderr detail")

    with patch("app.main.download_audio", side_effect=slow_failing_download):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=transition-fail",
                "format": "mp3",
            })
            assert response.status_code == 202
            data = response.json()
            task_id = data["task_id"]

            assert active_downloads[task_id]["status"] in (
                TaskStatus.pending,
                TaskStatus.processing,
            )

            await asyncio.sleep(0)
            assert active_downloads[task_id]["status"] == TaskStatus.processing
            assert seen_during_download["status"] == TaskStatus.processing

            release.set()
            final = await _wait_for_terminal_status(client, data["status_url"])
            assert final["status"] == "failed"
            assert final["error_message"] == (
                "Não foi possível baixar este vídeo agora. Tente outro link."
            )
            assert "full stderr detail" not in str(final)


@pytest.mark.anyio
async def test_status_endpoint_unknown_task_returns_404():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/status/nao-existe")
        assert response.status_code == 404


@pytest.mark.anyio
async def test_status_endpoint_failure_hides_stderr():
    from app.main import active_downloads
    task_id = "status-failed-hidden-log"
    active_downloads[task_id] = {
        "status": TaskStatus.failed,
        "error_message": "Não foi possível baixar este vídeo agora. Tente outro link.",
    }
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(f"/api/status/{task_id}")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "failed"
            assert data["error_message"] == (
                "Não foi possível baixar este vídeo agora. Tente outro link."
            )
            assert "Traceback" not in response.text
            assert "stderr" not in response.text.lower()
            assert "ERROR:" not in response.text
    finally:
        active_downloads.pop(task_id, None)


@pytest.mark.anyio
async def test_status_endpoint_completed_after_convert():
    fake_temp_dir = tempfile.mkdtemp()
    fake_file = os.path.join(fake_temp_dir, "song.mp3")
    with open(fake_file, "wb") as f:
        f.write(b"data")
    mock_result = DownloadResult(
        task_id="ignored",
        title="Song",
        file_path=fake_file,
        format="mp3",
        temp_dir=fake_temp_dir,
    )
    with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
        mock_download.return_value = mock_result
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=done",
                "format": "mp3",
            })
            assert response.status_code == 202
            data = response.json()
            status_data = await _wait_for_terminal_status(client, data["status_url"])
            assert status_data == {
                "task_id": data["task_id"],
                "status": "completed",
                "download_url": f"/api/download/{data['task_id']}",
            }


@pytest.mark.anyio
async def test_status_endpoint_failed_after_convert():
    from app.downloader import DownloaderError
    with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
        mock_download.side_effect = DownloaderError("ERROR: Video unavailable")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=fail",
                "format": "mp3",
            })
            assert response.status_code == 202
            data = response.json()
            status_data = await _wait_for_terminal_status(client, data["status_url"])
            assert status_data["status"] == "failed"
            assert status_data["error_message"] == (
                "Não foi possível baixar este vídeo agora. Tente outro link."
            )
            assert "Video unavailable" not in status_data["error_message"]
            assert "Video unavailable" not in str(status_data)


@pytest.mark.anyio
async def test_failure_response_hides_stderr_and_logs_full_stderr_with_task_id(caplog):
    import logging
    from app.downloader import DownloaderError

    full_stderr = (
        "ERROR: [youtube] abc: Video unavailable\n"
        "WARNING: [youtube] abc: some warning detail\n"
        "line3 technical detail"
    )
    caplog.set_level(logging.ERROR)
    with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
        mock_download.side_effect = DownloaderError(
            "Erro ao processar áudio: video indisponível",
            stderr=full_stderr,
        )
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=logfail",
                "format": "mp3",
            })
            assert response.status_code == 202
            data = response.json()
            task_id = data["task_id"]
            status_data = await _wait_for_terminal_status(client, data["status_url"])
            assert status_data["status"] == "failed"
            assert status_data["error_message"] == (
                "Não foi possível baixar este vídeo agora. Tente outro link."
            )
            assert "Video unavailable" not in response.text
            assert "Video unavailable" not in str(status_data)
            assert "line3 technical detail" not in str(status_data)

    error_records = [
        r for r in caplog.records
        if r.levelno == logging.ERROR and getattr(r, "task_id", None) == task_id
    ]
    assert error_records, "Nenhum log ERROR com task_id encontrado"
    assert any(full_stderr in r.getMessage() for r in error_records)


@pytest.mark.anyio
async def test_cookies_path_and_content_never_logged_or_returned(caplog, monkeypatch, tmp_path):
    import logging
    from app.downloader import DownloaderError

    cookies = tmp_path / "cookies.txt"
    cookies.write_text(
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t9999999999\tSID\tSUPERSECRET123\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("BAIXA_COOKIES_FILE", str(cookies))
    caplog.set_level(logging.DEBUG)

    stderr_with_cookie = (
        f"ERROR: failed loading cookies from {cookies}\n"
        "SUPERSECRET123"
    )
    with patch("app.main.download_audio", new_callable=AsyncMock) as mock_download:
        mock_download.side_effect = DownloaderError(
            "erro interno",
            stderr=stderr_with_cookie,
        )
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/convert", json={
                "url": "https://www.youtube.com/watch?v=cookie",
                "format": "mp3",
            })
            data = response.json()
            status_data = await _wait_for_terminal_status(client, data["status_url"])
            assert status_data["status"] == "failed"

    assert str(cookies) not in caplog.text
    assert str(cookies) not in response.text
    assert str(cookies) not in str(status_data)
    assert "SUPERSECRET123" not in caplog.text
    assert "SUPERSECRET123" not in response.text
    assert "SUPERSECRET123" not in str(status_data)


@pytest.mark.anyio
async def test_download_not_found():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/download/non-existent-id")
        assert response.status_code == 404

@pytest.mark.anyio
async def test_upload_cookies_valid_saves_file(monkeypatch, tmp_path):
    destino = tmp_path / "cookies.txt"
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(destino))
    conteudo = (
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t9999999999\tSID\tabc123\n"
        ".youtube.com\tTRUE\t/\tTRUE\t9999999999\tLOGIN_INFO\txyz\n"
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/cookies",
            files={"file": ("cookies.txt", conteudo.encode("utf-8"), "text/plain")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["cookies"] == 2
        assert "Sessão logada" in data["mensagem"]
    assert destino.read_text(encoding="utf-8") == conteudo
    assert not os.path.exists(str(destino) + ".tmp")

@pytest.mark.anyio
async def test_upload_cookies_without_login_is_rejected(monkeypatch, tmp_path):
    destino = tmp_path / "cookies.txt"
    destino.write_text("ORIGINAL\n", encoding="utf-8")
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(destino))
    conteudo = ".youtube.com\tTRUE\t/\tTRUE\t9999999999\tPREF\tvisitor\n"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/cookies",
            files={"file": ("cookies.txt", conteudo.encode("utf-8"), "text/plain")},
        )
        assert response.status_code == 422
        assert "NENHUM de sessão logada" in response.json()["detail"]
    # Export sem login não pode sobrescrever o arquivo atual
    assert destino.read_text(encoding="utf-8") == "ORIGINAL\n"

@pytest.mark.anyio
async def test_upload_cookies_invalid_format(monkeypatch, tmp_path):
    destino = tmp_path / "cookies.txt"
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(destino))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/cookies",
            files={"file": ("cookies.txt", b"qualquer coisa aleatoria", "text/plain")},
        )
        assert response.status_code == 422
    assert not destino.exists()

@pytest.mark.anyio
async def test_download_audio_restores_backup_when_overwritten(tmp_path, monkeypatch):
    # Um canal externo sobrescreve o cookies.txt com export sem login:
    # a conversão deve restaurar o último upload validado automaticamente.
    destino = tmp_path / "cookies.txt"
    validos = (
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t9999999999\tSID\tabc123\n"
    )
    destino.write_text(".youtube.com\tTRUE\t/\tTRUE\t9999999999\tPREF\tvisitor\n", encoding="utf-8")
    (tmp_path / "cookies.txt.valido").write_text(validos, encoding="utf-8")
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(destino))

    fake_proc = MagicMock()
    fake_proc.returncode = 0
    fake_proc.communicate = AsyncMock(return_value=(b"", b""))

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        async def side_effect(*cmd, **kwargs):
            for i, arg in enumerate(cmd):
                if arg == "-o":
                    out_dir = os.path.dirname(cmd[i + 1])
                    with open(os.path.join(out_dir, "My Song.mp3"), "wb") as f:
                        f.write(b"data")
                    break
            return fake_proc

        mock_exec.side_effect = side_effect

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-restore")

        # O arquivo atual foi restaurado com o conteúdo validado
        assert destino.read_text(encoding="utf-8") == validos
        # E a flag --cookies continua sendo passada
        cmd = list(mock_exec.call_args[0])
        assert "--cookies" in cmd
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_keeps_broken_file_without_backup(tmp_path, monkeypatch):
    # Sem backup válido o arquivo quebrado permanece (nada para restaurar).
    destino = tmp_path / "cookies.txt"
    destino.write_text(".youtube.com\tTRUE\t/\tTRUE\t9999999999\tPREF\tvisitor\n", encoding="utf-8")
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(destino))

    fake_proc = MagicMock()
    fake_proc.returncode = 0
    fake_proc.communicate = AsyncMock(return_value=(b"", b""))

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        async def side_effect(*cmd, **kwargs):
            for i, arg in enumerate(cmd):
                if arg == "-o":
                    out_dir = os.path.dirname(cmd[i + 1])
                    with open(os.path.join(out_dir, "My Song.mp3"), "wb") as f:
                        f.write(b"data")
                    break
            return fake_proc

        mock_exec.side_effect = side_effect

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-keep")
        assert "PREF" in destino.read_text(encoding="utf-8")
        cleanup_task_files(result.temp_dir)
