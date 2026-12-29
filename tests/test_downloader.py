import asyncio
import json
import os
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from app.downloader import download_audio, cleanup_task_files, DownloaderError, search_videos

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.mark.anyio
async def test_download_audio_success(tmp_path):
    # Mock subprocess communicate returning exit code 0 and creating a fake file in temp_dir
    fake_proc = MagicMock()
    fake_proc.returncode = 0

    async def fake_communicate():
        # Find the temp dir created inside /tmp
        # We can simulate file creation in any dir
        return b"", b""

    fake_proc.communicate = fake_communicate

    # When create_subprocess_exec is called, we populate the temp dir created
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc

        async def side_effect(*cmd, **kwargs):
            # Find the -o path in cmd
            for i, arg in enumerate(cmd):
                if arg == "-o":
                    out_pattern = cmd[i + 1]
                    out_dir = os.path.dirname(out_pattern)
                    # create audio file
                    with open(os.path.join(out_dir, "My Song.mp3"), "wb") as f:
                        f.write(b"data")
                    break
            return fake_proc

        mock_exec.side_effect = side_effect

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-999")
        assert result.task_id == "task-999"
        assert result.title == "My Song"
        assert result.format == "mp3"
        assert os.path.exists(result.file_path)

        # Cleanup
        cleanup_task_files(result.temp_dir)
        assert not os.path.exists(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_process_failure():
    fake_proc = MagicMock()
    fake_proc.returncode = 1
    fake_proc.communicate = AsyncMock(return_value=(b"", b"ERROR: Private video"))

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc

        with pytest.raises(DownloaderError) as exc_info:
            await download_audio("https://www.youtube.com/watch?v=private", "mp3", "task-err")

        assert "ERROR: Private video" in str(exc_info.value)

def test_cleanup_task_files_non_existent():
    # Should not raise exception
    cleanup_task_files("/path/that/does/not/exist")

@pytest.mark.anyio
async def test_bot_check_error_includes_hint_when_cookies_have_no_login(tmp_path, monkeypatch):
    # Bot-check com cookies.txt sem sessão logada deve anexar a dica de reexport.
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tPREF\tx\n")
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(cookies))

    fake_proc = MagicMock()
    fake_proc.returncode = 1
    fake_proc.communicate = AsyncMock(return_value=(b"", b"ERROR: [youtube] abc: Sign in to confirm you're not a bot"))

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc

        with pytest.raises(DownloaderError) as exc_info:
            await download_audio("https://www.youtube.com/watch?v=abc", "mp3", "task-hint")

        assert "Sign in to confirm" in str(exc_info.value)
        assert "NÃO contém sessão logada" in str(exc_info.value)
        assert "SID/LOGIN_INFO" in str(exc_info.value)

@pytest.mark.anyio
async def test_bot_check_error_without_cookies_file_includes_hint(monkeypatch):
    # Bot-check sem nenhum cookies.txt deve indicar como configurar.
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

    fake_proc = MagicMock()
    fake_proc.returncode = 1
    fake_proc.communicate = AsyncMock(return_value=(b"", b"ERROR: [youtube] abc: Sign in to confirm you're not a bot"))

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc

        with pytest.raises(DownloaderError) as exc_info:
            await download_audio("https://www.youtube.com/watch?v=abc", "mp3", "task-hint2")

        assert "não há cookies.txt" in str(exc_info.value)

@pytest.mark.anyio
async def test_process_error_without_bot_check_has_no_hint(tmp_path, monkeypatch):
    # Erros comuns (privado, indisponível) não devem ganhar a dica de cookies.
    fake_proc = MagicMock()
    fake_proc.returncode = 1
    fake_proc.communicate = AsyncMock(return_value=(b"", b"ERROR: Private video"))

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc

        with pytest.raises(DownloaderError) as exc_info:
            await download_audio("https://www.youtube.com/watch?v=priv", "mp3", "task-plain")

        assert "Aviso" not in str(exc_info.value)

@pytest.mark.anyio
async def test_download_audio_passes_cookies_and_js_runtime(tmp_path, monkeypatch):
    # O comando enviado ao yt-dlp deve carregar os cookies quando o arquivo
    # existe e habilitar um runtime JS para os desafios do YouTube.
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n")
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", str(cookies))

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-ck")
        cmd = list(mock_exec.call_args[0])

        assert "--js-runtimes" in cmd
        assert cmd[cmd.index("--js-runtimes") + 1] == "node"
        assert "--cookies" in cmd
        assert cmd[cmd.index("--cookies") + 1] == str(cookies)
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_without_cookies_file(monkeypatch):
    # Sem arquivo de cookies a flag não deve ser passada ao yt-dlp.
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-no-ck")
        cmd = list(mock_exec.call_args[0])

        assert "--cookies" not in cmd
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_passes_baixa_cookies_file_env(tmp_path, monkeypatch):
    # BAIXA_COOKIES_FILE definida com arquivo existente deve gerar --cookies <caminho>.
    cookies = tmp_path / "youtube.cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n")
    monkeypatch.setenv("BAIXA_COOKIES_FILE", str(cookies))
    # Garante que o fallback legado não interfira.
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-env-ck")
        cmd = list(mock_exec.call_args[0])

        assert "--cookies" in cmd
        assert cmd[cmd.index("--cookies") + 1] == str(cookies)
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_baixa_cookies_file_absent_no_flag(monkeypatch):
    # Sem BAIXA_COOKIES_FILE (e sem arquivo legado) a flag não deve aparecer.
    monkeypatch.delenv("BAIXA_COOKIES_FILE", raising=False)
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-env-nock")
        cmd = list(mock_exec.call_args[0])

        assert "--cookies" not in cmd
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_passes_baixa_proxy_url_env(monkeypatch):
    # BAIXA_PROXY_URL definida deve gerar --proxy <url> no subprocesso.
    monkeypatch.setenv("BAIXA_PROXY_URL", "http://127.0.0.1:8080")
    monkeypatch.delenv("BAIXA_COOKIES_FILE", raising=False)
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-proxy")
        cmd = list(mock_exec.call_args[0])

        assert "--proxy" in cmd
        assert cmd[cmd.index("--proxy") + 1] == "http://127.0.0.1:8080"
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_baixa_proxy_url_absent_no_flag(monkeypatch):
    # Sem BAIXA_PROXY_URL nenhuma flag de proxy deve ser passada ao yt-dlp.
    monkeypatch.delenv("BAIXA_PROXY_URL", raising=False)
    monkeypatch.delenv("BAIXA_COOKIES_FILE", raising=False)
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-noproxy")
        cmd = list(mock_exec.call_args[0])

        assert "--proxy" not in cmd
        cleanup_task_files(result.temp_dir)

@pytest.mark.anyio
async def test_download_audio_baixa_cookies_file_missing_no_flag(tmp_path, monkeypatch):
    # BAIXA_COOKIES_FILE apontando para arquivo inexistente não gera a flag.
    monkeypatch.setenv("BAIXA_COOKIES_FILE", str(tmp_path / "nao_existe.txt"))
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-env-missing")
        cmd = list(mock_exec.call_args[0])

        assert "--cookies" not in cmd
        cleanup_task_files(result.temp_dir)


@pytest.mark.anyio
async def test_download_audio_uses_baixa_player_clients_env(monkeypatch):
    # BAIXA_PLAYER_CLIENTS definida deve selecionar player_client no --extractor-args,
    # mantendo fetch_pot=always concatenado.
    monkeypatch.setenv("BAIXA_PLAYER_CLIENTS", "web_safari,mweb")
    monkeypatch.delenv("BAIXA_COOKIES_FILE", raising=False)
    monkeypatch.delenv("BAIXA_PROXY_URL", raising=False)
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-clients")
        cmd = list(mock_exec.call_args[0])

        assert "--extractor-args" in cmd
        extractor_args = cmd[cmd.index("--extractor-args") + 1]
        assert "player_client=web_safari,mweb" in extractor_args
        assert "fetch_pot=always" in extractor_args
        cleanup_task_files(result.temp_dir)


@pytest.mark.anyio
async def test_download_audio_default_player_clients_without_env(monkeypatch):
    # Sem BAIXA_PLAYER_CLIENTS o default atual player_client=tv,android,web é preservado,
    # com fetch_pot=always.
    monkeypatch.delenv("BAIXA_PLAYER_CLIENTS", raising=False)
    monkeypatch.delenv("BAIXA_COOKIES_FILE", raising=False)
    monkeypatch.delenv("BAIXA_PROXY_URL", raising=False)
    monkeypatch.setattr("app.downloader.YTDLP_COOKIES_FILE", "/caminho/que/nao/existe.txt")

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

        result = await download_audio("https://www.youtube.com/watch?v=123", "mp3", "task-default-clients")
        cmd = list(mock_exec.call_args[0])

        assert "--extractor-args" in cmd
        extractor_args = cmd[cmd.index("--extractor-args") + 1]
        assert "player_client=tv,android,web" in extractor_args
        assert "fetch_pot=always" in extractor_args
        cleanup_task_files(result.temp_dir)


def _make_search_proc(stdout=b"", stderr=b"", returncode=0):
    proc = MagicMock()
    proc.returncode = returncode
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    return proc


@pytest.mark.anyio
async def test_search_videos_uses_ytsearch10_flat_and_no_extract_audio():
    payload = json.dumps(
        {
            "id": "jNQXAC9IVRw",
            "title": "Me at the zoo",
            "channel": "jawed",
            "duration": 19,
            "view_count": 350000000,
        }
    ).encode("utf-8")
    fake_proc = _make_search_proc(stdout=payload)
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc
        resultados = await search_videos("me at the zoo")

    cmd = list(mock_exec.call_args[0])
    kwargs = mock_exec.call_args.kwargs
    assert "ytsearch10:me at the zoo" in cmd
    assert sum(1 for arg in cmd if str(arg).startswith("ytsearch10:")) == 1
    assert "--flat-playlist" in cmd
    assert "--print" in cmd
    assert cmd[cmd.index("--print") + 1] == "%()j"
    assert "--extract-audio" not in cmd
    assert "-o" not in cmd
    assert not kwargs.get("shell", False)
    assert len(resultados) == 1
    assert resultados[0]["video_id"] == "jNQXAC9IVRw"


@pytest.mark.anyio
async def test_search_videos_metacharacters_pass_untouched_as_single_arg():
    termo = '; rm -rf / $(echo pwned) `id` | cat'
    fake_proc = _make_search_proc()
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc
        await search_videos(termo)

    cmd = list(mock_exec.call_args[0])
    kwargs = mock_exec.call_args.kwargs
    assert f"ytsearch10:{termo}" in cmd
    assert sum(1 for arg in cmd if str(arg).startswith("ytsearch10:")) == 1
    assert not kwargs.get("shell", False)


@pytest.mark.anyio
async def test_search_videos_normalizes_duration_views_and_thumbnail():
    entries = [
        {"id": "abc", "title": "A", "channel": "Canal C", "duration": "3:45", "view_count": 1234},
        {"id": "def", "title": "B", "uploader": "Uploader U", "duration": "1:02:03"},
    ]
    payload = "\n".join(json.dumps(e) for e in entries).encode("utf-8")
    fake_proc = _make_search_proc(stdout=payload)
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc
        resultados = await search_videos("x")

    assert resultados[0]["duracao_segundos"] == 225
    assert resultados[0]["canal"] == "Canal C"
    assert resultados[0]["visualizacoes"] == 1234
    assert resultados[0]["url"] == "https://www.youtube.com/watch?v=abc"
    assert resultados[0]["thumbnail_url"] == "https://i.ytimg.com/vi/abc/hqdefault.jpg"
    assert resultados[1]["duracao_segundos"] == 3723
    assert resultados[1]["canal"] == "Uploader U"
    assert resultados[1]["visualizacoes"] is None
    assert resultados[1]["thumbnail_url"] == "https://i.ytimg.com/vi/def/hqdefault.jpg"


@pytest.mark.anyio
async def test_search_videos_limits_to_ten_results():
    payload = "\n".join(
        json.dumps({"id": f"vid{i}", "title": f"T{i}"}) for i in range(12)
    ).encode("utf-8")
    fake_proc = _make_search_proc(stdout=payload)
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc
        resultados = await search_videos("x")
    assert len(resultados) == 10


@pytest.mark.anyio
async def test_search_videos_process_failure_raises_downloader_error():
    fake_proc = _make_search_proc(stderr=b"ERROR: search failed", returncode=1)
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc
        with pytest.raises(DownloaderError) as exc_info:
            await search_videos("x")
    assert "ERROR: search failed" in str(exc_info.value)
    assert exc_info.value.stderr == "ERROR: search failed"


@pytest.mark.anyio
async def test_search_videos_timeout_kills_process(monkeypatch):
    monkeypatch.setattr("app.downloader.SEARCH_TIMEOUT_S", 0.05)
    fake_proc = MagicMock()

    async def slow_communicate():
        await asyncio.sleep(10)
        return b"", b""

    fake_proc.communicate = slow_communicate
    fake_proc.wait = AsyncMock(return_value=0)
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = fake_proc
        with pytest.raises(DownloaderError):
            await search_videos("x")
    assert fake_proc.kill.called
    fake_proc.wait.assert_awaited()


@pytest.mark.anyio
async def test_search_videos_rejects_term_over_200_chars():
    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        with pytest.raises(DownloaderError) as exc_info:
            await search_videos("a" * 201)
        mock_exec.assert_not_called()
    assert "200" in str(exc_info.value)
