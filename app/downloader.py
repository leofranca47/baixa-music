import asyncio
import json
import logging
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Timeout máximo (segundos) da busca de vídeos via yt-dlp (RNF-03)
SEARCH_TIMEOUT_S = 30
# Limite extra de tamanho do termo de busca (proteção contra abuso)
MAX_SEARCH_TERM_LENGTH = 200

# Caminho do arquivo de cookies (pode ser configurado via env YTDLP_COOKIES_FILE)
YTDLP_COOKIES_FILE = os.environ.get("YTDLP_COOKIES_FILE", "/opt/projects/baixa-music/cookies.txt")

# Cookies que só existem em sessão logada do YouTube
_LOGIN_COOKIES = ("SID", "LOGIN_INFO", "SAPISID")

def _cookies_tem_login(caminho: str) -> bool:
    """Confere se o arquivo de cookies contém cookies de sessão logada."""
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as f:
            conteudo = f.read()
    except OSError:
        return False
    return any(f"\t{name}\t" in conteudo for name in _LOGIN_COOKIES)

@dataclass
class DownloadResult:
    task_id: str
    title: str
    file_path: str
    format: str
    temp_dir: str

class DownloaderError(Exception):
    """Exceção levantada quando ocorre erro durante a execução do yt-dlp."""

    def __init__(self, message: str, stderr: Optional[str] = None):
        super().__init__(message)
        self.stderr = stderr if stderr is not None else message


def sanitize_log_text(text: str) -> str:
    """Remove caminhos e valores de cookies de textos que serão logados (RNF-03)."""
    if not text:
        return text
    candidates = [os.environ.get("BAIXA_COOKIES_FILE"), YTDLP_COOKIES_FILE]
    sanitized = text
    for path in candidates:
        if not path:
            continue
        sanitized = sanitized.replace(path, "[cookies]")
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if not line.strip() or line.startswith("#"):
                        continue
                    parts = line.rstrip("\r\n").split("\t")
                    if len(parts) >= 7:
                        value = parts[-1]
                        if value:
                            sanitized = sanitized.replace(value, "[cookie]")
        except OSError:
            pass
    return sanitized

async def download_audio(url: str, audio_format: str, task_id: str) -> DownloadResult:
    """
    Executa o yt-dlp em um subprocesso seguro para extrair o áudio do vídeo na URL.
    """
    temp_dir = tempfile.mkdtemp(prefix=f"baixa_yt_{task_id}_")

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "--extract-audio",
        "--audio-format", audio_format,
        "--audio-quality", "0",
        # O YouTube exige resolução de desafios JS (nsig/PO token); sem um
        # runtime JS a extração do cliente web falha ou perde formatos.
        "--js-runtimes", "node",
        "--retries", "3",
        "--fragment-retries", "3",
        "--no-warnings",
        "-o", os.path.join(temp_dir, "%(title)s.%(ext)s"),
    ]

    # Player clients selecionáveis via ambiente; sem a variável, o default
    # atual permanece. fetch_pot=always segue sempre concatenado: sessão
    # anônima negocia PO token com o provider bgutil (docker em
    # 127.0.0.1:4416), contornando o bot-check que o YouTube aplica a IPs
    # de datacenter.
    player_clients = os.environ.get("BAIXA_PLAYER_CLIENTS") or "tv,android,web"
    cmd += [
        "--extractor-args",
        f"youtube:player_client={player_clients};fetch_pot=always",
    ]

    # Cookies de sessão autenticada contornam bloqueios de IP de datacenter
    # (bot-check/403); o arquivo é opcional e a flag só entra se existir.
    # BAIXA_COOKIES_FILE tem precedência; sem ela, mantém o caminho legado.
    cookies_file = os.environ.get("BAIXA_COOKIES_FILE")
    if cookies_file:
        if os.path.isfile(cookies_file):
            cmd += ["--cookies", cookies_file]
    elif os.path.isfile(YTDLP_COOKIES_FILE):
        cmd += ["--cookies", YTDLP_COOKIES_FILE]

    # Proxy opcional via ambiente; ausente por padrão (nenhum proxy utilizado).
    proxy_url = os.environ.get("BAIXA_PROXY_URL")
    if proxy_url:
        cmd += ["--proxy", proxy_url]

    cmd.append(str(url))

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raw_stderr = stderr.decode(errors="replace")
            error_msg = raw_stderr.strip() or "Erro desconhecido ao processar com yt-dlp."
            if "Sign in to confirm" in error_msg:
                if not os.path.isfile(YTDLP_COOKIES_FILE):
                    error_msg += (
                        "\n\nAviso: este vídeo exige sessão logada e não há cookies.txt"
                        " configurado no servidor. Configure BAIXA_COOKIES_FILE com um"
                        " cookies.txt de navegador logado no YouTube."
                    )
                elif not _cookies_tem_login(YTDLP_COOKIES_FILE):
                    error_msg += (
                        "\n\nAviso: o cookies.txt atual NÃO contém sessão logada"
                        " (faltam SID/LOGIN_INFO) — provavelmente foi exportado de um"
                        " navegador deslogado. Configure no servidor um cookies.txt"
                        " logado via BAIXA_COOKIES_FILE."
                    )
            cleanup_task_files(temp_dir)
            raise DownloaderError(error_msg, stderr=raw_stderr or error_msg)

        # Procura o arquivo gerado com a extensão esperada
        target_files = [
            f for f in os.listdir(temp_dir)
            if f.lower().endswith(f".{audio_format.lower()}")
        ]

        if not target_files:
            # Caso o ffmpeg tenha mantido outra extensão ou nome
            all_files = os.listdir(temp_dir)
            if not all_files:
                cleanup_task_files(temp_dir)
                raise DownloaderError("Nenhum arquivo de áudio foi gerado pelo processo.")
            target_file_name = all_files[0]
        else:
            target_file_name = target_files[0]

        file_path = os.path.join(temp_dir, target_file_name)
        title = os.path.splitext(target_file_name)[0]

        return DownloadResult(
            task_id=task_id,
            title=title,
            file_path=file_path,
            format=audio_format,
            temp_dir=temp_dir
        )

    except Exception:
        cleanup_task_files(temp_dir)
        raise

def _normalizar_duracao(valor: Any) -> Optional[int]:
    """Normaliza duração (int ou string como '3:45') para segundos."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return max(int(valor), 0)
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return None
        if ":" in texto:
            try:
                total = 0
                for parte in texto.split(":"):
                    total = total * 60 + int(parte)
                return max(total, 0)
            except ValueError:
                return None
        try:
            return max(int(float(texto)), 0)
        except ValueError:
            return None
    return None


def _normalizar_visualizacoes(valor: Any) -> Optional[int]:
    """Normaliza contagem de visualizações quando o yt-dlp fornece o campo."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return max(int(valor), 0)
    if isinstance(valor, str):
        texto = valor.strip().replace(",", "").replace(".", "")
        if texto.isdigit():
            return int(texto)
    return None


def _extrair_thumbnail(entrada: Dict[str, Any], video_id: str) -> str:
    """Extrai URL de miniatura; usa fallback canônico quando ausente."""
    thumb = entrada.get("thumbnail")
    if isinstance(thumb, str) and thumb.strip():
        return thumb.strip()
    thumbs = entrada.get("thumbnails")
    if isinstance(thumbs, list):
        for item in reversed(thumbs):
            if isinstance(item, dict):
                url = item.get("url")
                if isinstance(url, str) and url.strip():
                    return url.strip()
            elif isinstance(item, str) and item.strip():
                return item.strip()
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def _normalizar_resultado_busca(entrada: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Converte uma entrada flat do yt-dlp no formato de resultado de busca."""
    video_id = entrada.get("id") or entrada.get("video_id")
    if video_id is None:
        return None
    video_id = str(video_id).strip()
    if not video_id:
        return None

    titulo = entrada.get("title") or entrada.get("fulltitle") or "Sem título"
    canal = (
        entrada.get("channel")
        or entrada.get("uploader")
        or entrada.get("channel_name")
        or "Canal desconhecido"
    )
    duracao_bruta = entrada.get("duration")
    if duracao_bruta is None:
        duracao_bruta = entrada.get("duration_string")

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "titulo": str(titulo),
        "canal": str(canal),
        "duracao_segundos": _normalizar_duracao(duracao_bruta),
        "thumbnail_url": _extrair_thumbnail(entrada, video_id),
        "visualizacoes": _normalizar_visualizacoes(entrada.get("view_count")),
    }


async def search_videos(termo: str) -> List[Dict[str, Any]]:
    """
    Busca vídeos no YouTube via yt-dlp (ytsearch10 + extração flat), sem baixar
    mídia (RF-07, RF-08, RF-13). Executa com args explícitos e shell=False
    (RNF-01), com timeout de 30s e kill do subprocesso (RNF-03).
    """
    if len(termo) > MAX_SEARCH_TERM_LENGTH:
        raise DownloaderError(
            f"O termo de busca é muito longo (máximo {MAX_SEARCH_TERM_LENGTH} caracteres).",
            stderr="termo de busca excede o limite de 200 caracteres",
        )

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--flat-playlist",
        "--print", "%()j",
        "--no-warnings",
        f"ytsearch10:{termo}",
    ]

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as exc:
        raise DownloaderError("Não foi possível iniciar a busca.", stderr=str(exc)) from exc

    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(), timeout=SEARCH_TIMEOUT_S
        )
    except asyncio.TimeoutError:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        await process.wait()
        raise DownloaderError(
            "A busca excedeu o tempo limite.",
            stderr=f"timeout ao executar yt-dlp na busca após {SEARCH_TIMEOUT_S}s",
        )

    raw_stderr = (stderr or b"").decode(errors="replace")
    if process.returncode != 0:
        error_msg = raw_stderr.strip() or "Erro desconhecido ao buscar vídeos com yt-dlp."
        raise DownloaderError(error_msg, stderr=raw_stderr or error_msg)

    stdout_text = (stdout or b"").decode(errors="replace")
    entradas: List[Any] = []
    for linha in stdout_text.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        try:
            dado = json.loads(linha)
        except json.JSONDecodeError:
            continue
        if isinstance(dado, dict):
            entradas.append(dado)
        elif isinstance(dado, list):
            entradas.extend(dado)

    resultados: List[Dict[str, Any]] = []
    for entrada in entradas:
        if not isinstance(entrada, dict):
            continue
        normalizado = _normalizar_resultado_busca(entrada)
        if normalizado is not None:
            resultados.append(normalizado)

    if not resultados and stdout_text.strip():
        raise DownloaderError(
            "Não foi possível interpretar os resultados da busca.",
            stderr=stdout_text,
        )

    return resultados[:10]


def cleanup_task_files(temp_dir: str) -> None:
    """Remove o diretório temporário e quaisquer arquivos nele contidos."""
    if temp_dir and os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)
