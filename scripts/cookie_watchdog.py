#!/usr/bin/env python3
"""Watchdog de cookies do baixa-youtube.

Executa um download de teste com a mesma configuração do app (proxy e
cookies via env, reusando ``app.downloader.download_audio``) e, em caso
de falha, classifica o stderr e notifica o operador via Telegram.
"""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import List, Optional

import httpx

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from app.downloader import (  # noqa: E402
    YTDLP_COOKIES_FILE,
    DownloaderError,
    _cookies_tem_login,
    cleanup_task_files,
    download_audio,
    sanitize_log_text,
)

logger = logging.getLogger("cookie_watchdog")

CATEGORIA_COOKIE = "cookie invalidado"
CATEGORIA_DRM = "DRM experiment"
CATEGORIA_BOT_CHECK = "bot-check"
CATEGORIA_OUTRO = "outro erro"

TELEGRAM_API_BASE = "https://api.telegram.org"

MENSAGEM_TESTE = (
    "[baixa-youtube] Teste do watchdog de cookies: canal de notificação "
    "do Telegram funcionando."
)

DIAGNOSTICOS_POR_CATEGORIA = {
    CATEGORIA_COOKIE: (
        "A sessão de cookies foi invalidada pelo YouTube (rotação/expiração)."
    ),
    CATEGORIA_DRM: (
        "O YouTube está aplicando bloqueio DRM ou formato indisponível "
        "para o vídeo de teste."
    ),
    CATEGORIA_BOT_CHECK: (
        "O YouTube exigiu confirmação de sessão logada (bot-check)."
    ),
    CATEGORIA_OUTRO: (
        "Falha não reconhecida nos padrões conhecidos de cookie/DRM/bot-check."
    ),
}

PASSOS_POR_CATEGORIA = {
    CATEGORIA_COOKIE: (
        "Exporte cookies frescos no navegador logado e substitua o arquivo "
        "no caminho configurado (BAIXA_COOKIES_FILE)."
    ),
    CATEGORIA_DRM: (
        "Aguarde/atualize o yt-dlp e teste novamente."
    ),
    CATEGORIA_BOT_CHECK: (
        "Verifique se o cookies.txt contém sessão logada "
        "(SID/LOGIN_INFO/SAPISID) e exporte novamente."
    ),
    CATEGORIA_OUTRO: (
        "Inspecione o log do servidor e o stderr sanitizado abaixo."
    ),
}


class NotificacaoError(Exception):
    """Erro ao enviar notificação via Telegram (sem vazar segredos)."""


def _sanitizar_segredos(texto: str) -> str:
    """Remove token e chat ID do Telegram de textos que serão logados."""
    if not texto:
        return texto
    sanitizado = texto
    for segredo in (
        os.environ.get("TELEGRAM_BOT_TOKEN"),
        os.environ.get("TELEGRAM_CHAT_ID"),
    ):
        if segredo:
            sanitizado = sanitizado.replace(segredo, "[segredo]")
    return sanitizado


def _caminho_cookies_atual() -> str:
    return os.environ.get("BAIXA_COOKIES_FILE") or YTDLP_COOKIES_FILE


def montar_mensagem(categoria: str, stderr_sanitizado: str) -> str:
    """Monta o texto da notificação: categoria + diagnóstico + passo a passo."""
    diagnostico = DIAGNOSTICOS_POR_CATEGORIA.get(
        categoria, DIAGNOSTICOS_POR_CATEGORIA[CATEGORIA_OUTRO]
    )
    if categoria == CATEGORIA_BOT_CHECK:
        try:
            tem_login = _cookies_tem_login(_caminho_cookies_atual())
        except OSError:
            tem_login = False
        if not tem_login:
            diagnostico += (
                " O cookies.txt configurado não parece conter sessão logada."
            )

    passo_a_passo = PASSOS_POR_CATEGORIA.get(
        categoria, PASSOS_POR_CATEGORIA[CATEGORIA_OUTRO]
    )
    linhas = [
        f"[baixa-youtube] Watchdog de cookies — falha detectada",
        f"Categoria: {categoria}",
        f"Diagnóstico: {diagnostico}",
        f"Passo a passo: {passo_a_passo}",
    ]
    if stderr_sanitizado:
        linhas.append("stderr (sanitizado):")
        linhas.append(stderr_sanitizado)
    return "\n".join(linhas)


def _post_telegram(texto: str) -> None:
    """Envia uma mensagem ao Telegram; segredos só via env (CT-01/RNF-01)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        logger.error(
            "TELEGRAM_BOT_TOKEN e/ou TELEGRAM_CHAT_ID ausentes; "
            "notificação não enviada."
        )
        raise NotificacaoError("configuração do Telegram ausente")

    url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
    try:
        resposta = httpx.post(
            url,
            json={"chat_id": chat_id, "text": texto},
            timeout=10.0,
        )
        status_code = getattr(resposta, "status_code", None)
        if isinstance(status_code, int) and status_code >= 400:
            raise RuntimeError(f"Telegram retornou HTTP {status_code}")
        raise_for_status = getattr(resposta, "raise_for_status", None)
        if callable(raise_for_status):
            raise_for_status()
    except Exception as exc:
        detalhe = _sanitizar_segredos(str(exc))
        logger.error("Falha ao enviar notificação Telegram: %s", detalhe)
        raise NotificacaoError("falha ao enviar notificação Telegram") from exc


def enviar_notificacao_telegram(categoria: str, stderr_sanitizado: str) -> None:
    """Envia notificação Telegram com diagnóstico e passo a passo (RF-03)."""
    texto = montar_mensagem(categoria, stderr_sanitizado)
    _post_telegram(texto)


def classificar_erro(stderr: str) -> str:
    """Classifica o stderr do yt-dlp em exatamente uma de quatro categorias.

    Função pura (sem I/O). A prioridade de match em sobreposições é
    determinística, avaliada nesta ordem (primeiro match vence):

    1. ``cookie invalidado`` — contém "no longer valid" ou "rotated";
    2. ``DRM experiment`` — contém "drm protected" ou
       "format is not available";
    3. ``bot-check`` — contém "Sign in to confirm";
    4. ``outro erro`` — nenhum dos padrões anteriores.

    A comparação ignora maiúsculas/minúsculas.
    """
    texto = (stderr or "").lower()

    if "no longer valid" in texto or "rotated" in texto:
        return CATEGORIA_COOKIE
    if "drm protected" in texto or "format is not available" in texto:
        return CATEGORIA_DRM
    if "sign in to confirm" in texto:
        return CATEGORIA_BOT_CHECK
    return CATEGORIA_OUTRO


def main(argv: Optional[List[str]] = None) -> int:
    """Ponto de entrada do watchdog.

    Retorna: 0 em sucesso (ou envio de teste ok), 1 em falha, 2 quando a
    URL de teste não foi configurada.
    """
    parser = argparse.ArgumentParser(
        description="Watchdog de cookies do baixa-youtube"
    )
    parser.add_argument(
        "--url",
        default=None,
        help="URL do vídeo de teste (sobrescreve BAIXA_WATCHDOG_TEST_URL)",
    )
    parser.add_argument(
        "--enviar-teste",
        action="store_true",
        help="Envia uma mensagem fixa de validação ao Telegram e encerra",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    # O cliente httpx loga a URL completa em INFO, o que inclui o token do
    # bot no caminho (/bot<token>/sendMessage) — nunca logar segredos (RNF-01).
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    if args.enviar_teste:
        try:
            _post_telegram(MENSAGEM_TESTE)
        except NotificacaoError:
            return 1
        logger.info("Mensagem de teste enviada ao Telegram.")
        return 0

    test_url = args.url or os.environ.get("BAIXA_WATCHDOG_TEST_URL")
    if not test_url:
        logger.error(
            "BAIXA_WATCHDOG_TEST_URL não definida (ou use --url). "
            "Nenhum download de teste foi executado."
        )
        return 2

    try:
        result = asyncio.run(download_audio(test_url, "mp3", "watchdog"))
    except DownloaderError as exc:
        raw_stderr = exc.stderr or str(exc)
        stderr_sanitizado = _sanitizar_segredos(sanitize_log_text(raw_stderr))
        categoria = classificar_erro(raw_stderr)
        logger.error(
            "Download de teste falhou (%s): %s",
            categoria,
            stderr_sanitizado,
        )
        try:
            enviar_notificacao_telegram(categoria, stderr_sanitizado)
        except NotificacaoError:
            return 1
        return 1
    except Exception as exc:  # pragma: no cover - defesa contra erro inesperado
        logger.error(
            "Erro inesperado no download de teste: %s",
            _sanitizar_segredos(sanitize_log_text(str(exc))),
        )
        return 1

    cleanup_task_files(result.temp_dir)
    logger.info("Download de teste concluído com sucesso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
