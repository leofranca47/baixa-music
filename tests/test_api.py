import os
import tempfile
from unittest.mock import patch, AsyncMock, MagicMock
import pytest
from pydantic import ValidationError
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.downloader import DownloadResult
from app.schemas import (
    AudioFormat,
    ConvertAcceptedResponse,
    ConvertRequest,
    SearchResponse,
    SearchResult,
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

@pytest.mark.anyio
async def test_get_root_frontend_has_search_and_no_embedded_player():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        html = response.text

    # Campo de busca com botão e chamada à API de busca (UI-01, RF-07)
    assert 'id="search-form"' in html
    assert 'id="search-input"' in html
    assert 'id="search-btn"' in html
    assert "Buscar" in html
    assert "/api/search?q=" in html

    # Cards com miniatura e botão Baixar; form de URL colada permanece (UI-02, UI-04, RF-12)
    assert "thumbnail_url" in html
    assert "Baixar" in html
    assert 'id="convert-form"' in html
    assert 'id="url"' in html

    # Sem player embutido nem login Google/YouTube (RF-14, UI-05)
    lower = html.lower()
    assert "<iframe" not in lower
    assert "<video" not in lower
    assert "<audio" not in lower
    assert "youtube.com/embed" not in lower
    assert "accounts.google" not in lower
    assert "google.com" not in lower
    assert "youtube.com/accounts" not in lower
    assert "sign in" not in lower
    assert "login" not in lower

    # Sem UI de cookies voltada ao usuário (UI-01)
    assert "cookies-form" not in html
    assert "cookies-file" not in html
    assert "cookies-status" not in html


@pytest.mark.anyio
async def test_get_root_has_cookies_info_text_and_no_cookie_input_or_upload():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        html = response.text

    # Texto informativo pt-BR sobre cookies como último recurso opcional de servidor (UI-01, RF-10)
    normalized = " ".join(html.split())
    assert "último recurso opcional" in normalized
    assert "servidor" in normalized
    assert "conta Google separada" in normalized
    assert "nunca a sua conta principal" in normalized

    # Apenas texto: sem formulário, input, upload ou endpoint de cookies na SPA
    import re
    lower = html.lower()
    assert "/api/cookies" not in lower
    assert 'id="cookies-form"' not in lower
    assert 'id="cookies-file"' not in lower
    assert 'id="cookies-status"' not in lower
    assert 'type="file"' not in lower
    assert 'enctype="multipart/form-data"' not in lower
    assert not re.search(
        r"<input[^>]*(cookie|file)[^>]*>",
        lower,
    )
    # Nenhum input/textarea/button associado a cookies fora do bloco apenas textual
    info_block = html.split('id="cookies-info"', 1)[1].split("</div>", 1)[0]
    assert "<form" not in info_block.lower()
    assert "<input" not in info_block.lower()
    assert "<button" not in info_block.lower()
    assert "<textarea" not in info_block.lower()
    assert "<select" not in info_block.lower()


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


def test_search_response_schema():
    item = {
        "video_id": "jNQXAC9IVRw",
        "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        "titulo": "Me at the zoo",
        "canal": "jawed",
        "duracao_segundos": 19,
        "thumbnail_url": "https://i.ytimg.com/vi/jNQXAC9IVRw/hqdefault.jpg",
    }
    result = SearchResult(**item)
    assert result.video_id == "jNQXAC9IVRw"
    assert result.visualizacoes is None

    resp = SearchResponse(resultados=[result])
    assert len(resp.resultados) == 1
    assert resp.resultados[0].titulo == "Me at the zoo"

    with pytest.raises(ValidationError):
        SearchResult(video_id="abc", url="https://y", titulo="t", canal="c")

    with pytest.raises(ValidationError):
        SearchResponse(resultados=[result] * 11)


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
async def test_upload_cookies_route_removed_returns_404(monkeypatch, tmp_path):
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
        assert response.status_code == 404
    assert not destino.exists()
    assert not os.path.exists(str(destino) + ".tmp")
    assert not os.path.exists(str(destino) + ".valido")


def _search_item(indice: int, com_views: bool = True) -> dict:
    item = {
        "video_id": f"vid{indice}",
        "url": f"https://www.youtube.com/watch?v=vid{indice}",
        "titulo": f"Vídeo {indice}",
        "canal": f"Canal {indice}",
        "duracao_segundos": 60 + indice,
        "thumbnail_url": f"https://i.ytimg.com/vi/vid{indice}/hqdefault.jpg",
    }
    if com_views:
        item["visualizacoes"] = 1000 * indice
    else:
        item["visualizacoes"] = None
    return item


@pytest.mark.anyio
async def test_search_success_returns_200_with_results():
    resultados = [_search_item(1), _search_item(2, com_views=False)]
    with patch("app.main.search_videos", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = resultados
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/search", params={"q": "me at the zoo"})

    assert response.status_code == 200
    mock_search.assert_awaited_once_with("me at the zoo")
    data = response.json()
    assert set(data.keys()) == {"resultados"}
    assert len(data["resultados"]) == 2
    assert len(data["resultados"]) <= 10
    for item in data["resultados"]:
        for campo in ("video_id", "url", "titulo", "canal", "thumbnail_url"):
            assert isinstance(item[campo], str) and item[campo]
        assert isinstance(item["duracao_segundos"], int) and item["duracao_segundos"] > 0
    assert data["resultados"][0]["visualizacoes"] == 1000
    assert data["resultados"][1]["visualizacoes"] is None


@pytest.mark.anyio
async def test_search_empty_results_returns_200_with_empty_list():
    with patch("app.main.search_videos", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = []
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/search", params={"q": "termo sem correspondencia"})

    assert response.status_code == 200
    assert response.json() == {"resultados": []}


@pytest.mark.anyio
async def test_search_empty_or_whitespace_term_returns_friendly_422():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for termo in ("", "   ", "\t  "):
            response = await client.get("/api/search", params={"q": termo})
            assert response.status_code == 422
            detail = response.json()["detail"]
            assert isinstance(detail, str)
            assert detail == "Digite um termo para buscar."


@pytest.mark.anyio
async def test_search_term_over_200_chars_returns_friendly_422():
    with patch("app.main.search_videos", new_callable=AsyncMock) as mock_search:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/search", params={"q": "a" * 201})

    assert response.status_code == 422
    assert "200" in response.json()["detail"]
    mock_search.assert_not_called()


@pytest.mark.anyio
async def test_search_yt_dlp_failure_returns_friendly_502_and_logs_sanitized_stderr(caplog):
    import logging
    from app.downloader import DownloaderError

    full_stderr = (
        "ERROR: [youtube:search] falha técnica interna\n"
        "line2 detalhe técnico secreto"
    )
    caplog.set_level(logging.ERROR)
    with patch("app.main.search_videos", new_callable=AsyncMock) as mock_search:
        mock_search.side_effect = DownloaderError("erro interno", stderr=full_stderr)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/search", params={"q": "termo"})

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Não foi possível buscar agora. Tente novamente em instantes."
    }
    assert "falha técnica interna" not in response.text
    assert "detalhe técnico secreto" not in response.text
    assert any(full_stderr in r.getMessage() for r in caplog.records)


@pytest.mark.anyio
async def test_search_timeout_returns_friendly_504(caplog):
    import logging
    import time
    from app.downloader import DownloaderError

    caplog.set_level(logging.ERROR)
    with patch("app.main.search_videos", new_callable=AsyncMock) as mock_search:
        mock_search.side_effect = DownloaderError(
            "A busca excedeu o tempo limite.",
            stderr="timeout ao executar yt-dlp na busca após 30s",
        )
        inicio = time.monotonic()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/search", params={"q": "termo lento"})
        decorrido = time.monotonic() - inicio

    assert response.status_code == 504
    assert response.json() == {
        "detail": "A busca demorou demais. Tente um termo mais específico."
    }
    assert decorrido < 32
    assert "timeout" not in response.text
    assert any("timeout ao executar yt-dlp" in r.getMessage() for r in caplog.records)


@pytest.mark.anyio
async def test_search_cookies_path_and_content_never_returned_or_logged(
    caplog, monkeypatch, tmp_path
):
    import logging
    from app.downloader import DownloaderError

    cookies = tmp_path / "cookies.txt"
    cookies.write_text(
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t9999999999\tSID\tSEARCHSECRET123\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("BAIXA_COOKIES_FILE", str(cookies))
    caplog.set_level(logging.ERROR)
    stderr_with_cookie = (
        f"ERROR: failed loading cookies from {cookies}\n"
        "SEARCHSECRET123"
    )
    with patch("app.main.search_videos", new_callable=AsyncMock) as mock_search:
        mock_search.side_effect = DownloaderError("erro interno", stderr=stderr_with_cookie)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/search", params={"q": "termo"})

    assert response.status_code == 502
    assert str(cookies) not in response.text
    assert "SEARCHSECRET123" not in response.text
    assert str(cookies) not in caplog.text
    assert "SEARCHSECRET123" not in caplog.text

