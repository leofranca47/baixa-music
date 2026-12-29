import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.downloader import DownloaderError, DownloadResult
from scripts.cookie_watchdog import (
    CATEGORIA_BOT_CHECK,
    CATEGORIA_COOKIE,
    CATEGORIA_DRM,
    CATEGORIA_OUTRO,
    MENSAGEM_TESTE,
    classificar_erro,
    enviar_notificacao_telegram,
    main,
    montar_mensagem,
)


def _resultado_sucesso():
    return DownloadResult(
        task_id="watchdog",
        title="Teste",
        file_path="/tmp/fake/Teste.mp3",
        format="mp3",
        temp_dir="/tmp/baixa_yt_watchdog_fake",
    )


def _resposta_ok():
    resposta = MagicMock()
    resposta.raise_for_status.return_value = None
    return resposta


@pytest.fixture
def telegram_env(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:SEGREDO-TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "987654321")
    return "123456:SEGREDO-TOKEN", "987654321"


# --- RF-02: classificação pura do stderr ---


def test_classificar_erro_cookie_no_longer_valid():
    assert classificar_erro("ERROR: cookies are no longer valid") == "cookie invalidado"


def test_classificar_erro_cookie_rotated():
    assert classificar_erro("ERROR: session rotated by YouTube") == "cookie invalidado"


def test_classificar_erro_drm_protected():
    assert classificar_erro("ERROR: This video is DRM protected") == "DRM experiment"


def test_classificar_erro_drm_format_not_available():
    assert (
        classificar_erro("ERROR: Requested format is not available")
        == "DRM experiment"
    )


def test_classificar_erro_bot_check():
    assert (
        classificar_erro("ERROR: Sign in to confirm you're not a bot")
        == "bot-check"
    )


def test_classificar_erro_network_error_is_outro_erro():
    assert (
        classificar_erro("ERROR: Unable to download webpage: timeout")
        == "outro erro"
    )


def test_classificar_erro_sobreposicao_cookie_vence_bot_check():
    stderr = (
        "ERROR: Sign in to confirm you're not a bot\n"
        "ERROR: cookies are no longer valid"
    )
    assert classificar_erro(stderr) == "cookie invalidado"


def test_classificar_erro_sobreposicao_cookie_vence_drm():
    stderr = "ERROR: DRM protected\nERROR: session rotated"
    assert classificar_erro(stderr) == "cookie invalidado"


def test_classificar_erro_sobreposicao_drm_vence_bot_check():
    stderr = (
        "ERROR: Sign in to confirm you're not a bot\n"
        "ERROR: This video is DRM protected"
    )
    assert classificar_erro(stderr) == "DRM experiment"


def test_classificar_erro_vazio_retorna_outro_erro():
    assert classificar_erro("") == "outro erro"


# --- T01/RF-04: sucesso silencioso ---


def test_watchdog_success_is_silent_and_cleans_up(monkeypatch):
    monkeypatch.setenv("BAIXA_WATCHDOG_TEST_URL", "https://www.youtube.com/watch?v=test")
    result = _resultado_sucesso()

    with (
        patch("scripts.cookie_watchdog.download_audio", new_callable=AsyncMock) as mock_download,
        patch("scripts.cookie_watchdog.cleanup_task_files") as mock_cleanup,
        patch("scripts.cookie_watchdog.httpx.post") as mock_post,
    ):
        mock_download.return_value = result
        exit_code = main([])

    assert exit_code == 0
    mock_download.assert_awaited_once_with(
        "https://www.youtube.com/watch?v=test", "mp3", "watchdog"
    )
    mock_cleanup.assert_called_once_with(result.temp_dir)
    mock_post.assert_not_called()


def test_watchdog_url_flag_overrides_env(monkeypatch):
    monkeypatch.setenv("BAIXA_WATCHDOG_TEST_URL", "https://www.youtube.com/watch?v=env")
    result = _resultado_sucesso()

    with (
        patch("scripts.cookie_watchdog.download_audio", new_callable=AsyncMock) as mock_download,
        patch("scripts.cookie_watchdog.cleanup_task_files"),
        patch("scripts.cookie_watchdog.httpx.post") as mock_post,
    ):
        mock_download.return_value = result
        exit_code = main(["--url", "https://www.youtube.com/watch?v=flag"])

    assert exit_code == 0
    mock_download.assert_awaited_once_with(
        "https://www.youtube.com/watch?v=flag", "mp3", "watchdog"
    )
    mock_post.assert_not_called()


def test_env_ausente_retorna_exit_2(monkeypatch):
    monkeypatch.delenv("BAIXA_WATCHDOG_TEST_URL", raising=False)
    with patch("scripts.cookie_watchdog.download_audio", new_callable=AsyncMock) as mock_download:
        exit_code = main([])
    assert exit_code == 2
    mock_download.assert_not_called()


# --- T03/RF-03/CT-01/RNF-01: notificação Telegram ---


@pytest.mark.parametrize(
    ("categoria", "trecho_passo"),
    [
        (CATEGORIA_COOKIE, "Exporte cookies frescos"),
        (CATEGORIA_DRM, "atualize o yt-dlp"),
        (CATEGORIA_BOT_CHECK, "SID/LOGIN_INFO/SAPISID"),
        (CATEGORIA_OUTRO, "Inspecione o log"),
    ],
)
def test_enviar_notificacao_telegram_por_categoria(
    categoria, trecho_passo, telegram_env
):
    token, chat_id = telegram_env

    with patch(
        "scripts.cookie_watchdog.httpx.post", return_value=_resposta_ok()
    ) as mock_post:
        enviar_notificacao_telegram(categoria, "stderr sanitizado")

    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert args[0] == f"https://api.telegram.org/bot{token}/sendMessage"
    payload = kwargs["json"]
    assert payload["chat_id"] == chat_id
    assert categoria in payload["text"]
    assert trecho_passo in payload["text"]


def test_mensagens_das_quatro_categorias_sao_distintas():
    textos = {
        montar_mensagem(categoria, "mesmo stderr")
        for categoria in (
            CATEGORIA_COOKIE,
            CATEGORIA_DRM,
            CATEGORIA_BOT_CHECK,
            CATEGORIA_OUTRO,
        )
    }
    assert len(textos) == 4


def test_download_falho_classifica_e_notifica(telegram_env, monkeypatch):
    monkeypatch.setenv("BAIXA_WATCHDOG_TEST_URL", "https://www.youtube.com/watch?v=x")

    with (
        patch(
            "scripts.cookie_watchdog.httpx.post", return_value=_resposta_ok()
        ) as mock_post,
        patch(
            "scripts.cookie_watchdog.download_audio",
            new_callable=AsyncMock,
            side_effect=DownloaderError(
                "falha",
                stderr="ERROR: [youtube] abc: Sign in to confirm you're not a bot",
            ),
        ),
    ):
        exit_code = main([])

    assert exit_code == 1
    mock_post.assert_called_once()
    payload = mock_post.call_args.kwargs["json"]
    assert CATEGORIA_BOT_CHECK in payload["text"]
    assert "SID/LOGIN_INFO/SAPISID" in payload["text"]


def test_enviar_teste_envia_mensagem_fixa(telegram_env, monkeypatch):
    monkeypatch.setenv("BAIXA_WATCHDOG_TEST_URL", "https://www.youtube.com/watch?v=x")

    with (
        patch(
            "scripts.cookie_watchdog.httpx.post", return_value=_resposta_ok()
        ) as mock_post,
        patch("scripts.cookie_watchdog.download_audio", new_callable=AsyncMock) as mock_download,
    ):
        exit_code = main(["--enviar-teste"])

    assert exit_code == 0
    mock_download.assert_not_called()
    mock_post.assert_called_once()
    payload = mock_post.call_args.kwargs["json"]
    assert payload["text"] == MENSAGEM_TESTE


def test_falha_no_envio_loga_sanitizado_e_retorna_1(
    telegram_env, monkeypatch, caplog
):
    token, chat_id = telegram_env
    monkeypatch.setenv("BAIXA_WATCHDOG_TEST_URL", "https://www.youtube.com/watch?v=x")
    caplog.set_level(logging.DEBUG)

    with (
        patch(
            "scripts.cookie_watchdog.httpx.post",
            side_effect=RuntimeError(
                f"erro em https://api.telegram.org/bot{token}/sendMessage chat={chat_id}"
            ),
        ),
        patch(
            "scripts.cookie_watchdog.download_audio",
            new_callable=AsyncMock,
            side_effect=DownloaderError(
                "falha", stderr="ERROR: cookies are no longer valid"
            ),
        ),
    ):
        exit_code = main([])

    assert exit_code == 1
    assert token not in caplog.text
    assert chat_id not in caplog.text


def test_envio_nao_loga_token_do_telegram(telegram_env, caplog):
    token, chat_id = telegram_env
    caplog.set_level(logging.DEBUG)

    def fake_post(url, **kwargs):
        # Simula o logger INFO do httpx, que inclui a URL com o token.
        logging.getLogger("httpx").info("HTTP Request: POST %s", url)
        logging.getLogger("httpcore").info("request %s", url)
        return _resposta_ok()

    with patch("scripts.cookie_watchdog.httpx.post", side_effect=fake_post):
        exit_code = main(["--enviar-teste"])

    assert exit_code == 0
    assert token not in caplog.text
    assert chat_id not in caplog.text


def test_logs_e_notificacao_nao_vazam_valores_de_cookies(
    telegram_env, monkeypatch, tmp_path, caplog
):
    cookies = tmp_path / "cookies.txt"
    cookies.write_text(
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t0\tSID\tVALOR-SECRETO-COOKIE\n"
    )
    monkeypatch.setenv("BAIXA_COOKIES_FILE", str(cookies))
    monkeypatch.setenv("BAIXA_WATCHDOG_TEST_URL", "https://www.youtube.com/watch?v=x")
    caplog.set_level(logging.DEBUG)

    stderr = (
        f"ERROR: failed reading {cookies} with cookie VALOR-SECRETO-COOKIE; "
        "cookies are no longer valid"
    )
    with (
        patch(
            "scripts.cookie_watchdog.httpx.post", return_value=_resposta_ok()
        ) as mock_post,
        patch(
            "scripts.cookie_watchdog.download_audio",
            new_callable=AsyncMock,
            side_effect=DownloaderError("falha", stderr=stderr),
        ),
    ):
        exit_code = main([])

    assert exit_code == 1
    payload = mock_post.call_args.kwargs["json"]
    assert "VALOR-SECRETO-COOKIE" not in payload["text"]
    assert str(cookies) not in payload["text"]
    assert "VALOR-SECRETO-COOKIE" not in caplog.text
    assert str(cookies) not in caplog.text
    assert CATEGORIA_COOKIE in payload["text"]
