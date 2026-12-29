import asyncio
import logging
import os
import uuid
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.schemas import (
    ConvertRequest,
    ConvertAcceptedResponse,
    AudioFormat,
    SearchResponse,
    SearchResult,
    TaskStatus,
    TaskStatusResponse,
)
from app.downloader import (
    download_audio,
    search_videos,
    cleanup_task_files,
    DownloaderError,
    MAX_SEARCH_TERM_LENGTH,
    sanitize_log_text,
)


class _TaskIdFormatter(logging.Formatter):
    """Formata logs com task_id, usando '-' quando o registro não tem um."""

    def format(self, record):
        if not hasattr(record, "task_id"):
            record.task_id = "-"
        return super().format(record)


_root_logger = logging.getLogger()
if not _root_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        _TaskIdFormatter("%(asctime)s %(levelname)s %(task_id)s %(message)s")
    )
    _root_logger.addHandler(_handler)
_root_logger.setLevel(logging.INFO)
logger = logging.getLogger("baixa_youtube")

app = FastAPI(title="Baixa YouTube", version="1.0.0")

# Armazenamento em memória de tarefas (status + dados para download)
active_downloads: Dict[str, Dict[str, Any]] = {}

# Referências fortes às tasks em background (evita garbage collection prematura)
_background_tasks: set = set()

FRIENDLY_ERROR_MESSAGE = "Não foi possível baixar este vídeo agora. Tente outro link."

SEARCH_EMPTY_TERM_MESSAGE = "Digite um termo para buscar."
SEARCH_TERM_TOO_LONG_MESSAGE = (
    f"O termo de busca é muito longo (máximo {MAX_SEARCH_TERM_LENGTH} caracteres)."
)
SEARCH_ERROR_MESSAGE = "Não foi possível buscar agora. Tente novamente em instantes."
SEARCH_TIMEOUT_MESSAGE = "A busca demorou demais. Tente um termo mais específico."

MEDIA_TYPES = {
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "wav": "audio/wav",
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def get_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_file):
        raise HTTPException(status_code=404, detail="Interface web não encontrada.")
    with open(index_file, "r", encoding="utf-8") as f:
        content = f.read()
    return HTMLResponse(content=content)

async def _run_download_task(task_id: str, url: str, format_str: str) -> None:
    """Worker em background: executa o download e atualiza o status da tarefa."""
    task_data = active_downloads.get(task_id)
    if task_data is None:
        return
    task_data["status"] = TaskStatus.processing
    task_log = logging.LoggerAdapter(logger, {"task_id": task_id})
    try:
        result = await download_audio(
            url=url,
            audio_format=format_str,
            task_id=task_id,
        )
    except DownloaderError as e:
        raw_stderr = getattr(e, "stderr", None) or str(e)
        task_log.error(
            "Falha no download do vídeo. stderr completo do yt-dlp:\n%s",
            sanitize_log_text(raw_stderr),
        )
        task_data["status"] = TaskStatus.failed
        task_data["error_message"] = FRIENDLY_ERROR_MESSAGE
        return
    except Exception as e:
        task_log.error(
            "Erro inesperado no download do vídeo: %s",
            sanitize_log_text(str(e)),
        )
        task_data["status"] = TaskStatus.failed
        task_data["error_message"] = FRIENDLY_ERROR_MESSAGE
        return

    task_data["file_path"] = result.file_path
    task_data["filename"] = os.path.basename(result.file_path)
    task_data["format"] = format_str
    task_data["temp_dir"] = result.temp_dir
    task_data["status"] = TaskStatus.completed


@app.post("/api/convert", status_code=202, response_model=ConvertAcceptedResponse)
async def convert_video(payload: ConvertRequest):
    task_id = str(uuid.uuid4())
    format_str = payload.format.value
    url_str = str(payload.url)

    active_downloads[task_id] = {
        "status": TaskStatus.pending,
        "format": format_str,
        "file_path": None,
        "filename": None,
        "temp_dir": None,
        "error_message": None,
    }

    task = asyncio.create_task(_run_download_task(task_id, url_str, format_str))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    return ConvertAcceptedResponse(
        task_id=task_id,
        status_url=f"/api/status/{task_id}",
    )

def _is_search_timeout(exc: DownloaderError) -> bool:
    """Identifica se o DownloaderError da busca veio do timeout do backend."""
    stderr = getattr(exc, "stderr", None) or ""
    return "timeout" in stderr.lower() or "tempo limite" in str(exc).lower()


@app.get("/api/search", response_model=SearchResponse)
async def search_videos_route(q: str = Query(...)):
    """Busca vídeos por nome via yt-dlp (CT-01, RF-07 a RF-10)."""
    termo = q.strip()
    if not termo:
        raise HTTPException(status_code=422, detail=SEARCH_EMPTY_TERM_MESSAGE)
    if len(termo) > MAX_SEARCH_TERM_LENGTH:
        raise HTTPException(status_code=422, detail=SEARCH_TERM_TOO_LONG_MESSAGE)

    try:
        resultados = await search_videos(termo)
    except DownloaderError as e:
        raw_stderr = getattr(e, "stderr", None) or str(e)
        logger.error(
            "Falha na busca de vídeos. stderr completo do yt-dlp:\n%s",
            sanitize_log_text(raw_stderr),
        )
        if _is_search_timeout(e):
            raise HTTPException(status_code=504, detail=SEARCH_TIMEOUT_MESSAGE)
        raise HTTPException(status_code=502, detail=SEARCH_ERROR_MESSAGE)
    except Exception as e:
        logger.error(
            "Erro inesperado na busca de vídeos: %s",
            sanitize_log_text(str(e)),
        )
        raise HTTPException(status_code=502, detail=SEARCH_ERROR_MESSAGE)

    return SearchResponse(
        resultados=[SearchResult(**item) for item in resultados[:10]]
    )


@app.get(
    "/api/status/{task_id}",
    response_model=TaskStatusResponse,
    response_model_exclude_none=True,
)
async def get_task_status(task_id: str):
    task_data = active_downloads.get(task_id)
    if not task_data:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")

    status = task_data.get("status", TaskStatus.pending)
    download_url = (
        f"/api/download/{task_id}" if status == TaskStatus.completed else None
    )
    error_message = None
    if status == TaskStatus.failed:
        error_message = task_data.get("error_message") or FRIENDLY_ERROR_MESSAGE

    return TaskStatusResponse(
        task_id=task_id,
        status=status,
        download_url=download_url,
        error_message=error_message,
    )


def _cleanup_task(task_id: str, temp_dir: str):
    """Executado em segundo plano após o streaming do arquivo."""
    active_downloads.pop(task_id, None)
    cleanup_task_files(temp_dir)

@app.get("/api/download/{task_id}")
async def download_file(task_id: str, background_tasks: BackgroundTasks):
    task_data = active_downloads.get(task_id)
    if not task_data:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado ou já expirado.")

    status = task_data.get("status")
    if status is not None and status != TaskStatus.completed:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado ou já expirado.")

    file_path = task_data.get("file_path")
    if not file_path:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado ou já expirado.")
    if not os.path.exists(file_path):
        active_downloads.pop(task_id, None)
        raise HTTPException(status_code=404, detail="Arquivo físico não encontrado em disco.")

    media_type = MEDIA_TYPES.get(task_data["format"], "application/octet-stream")
    background_tasks.add_task(_cleanup_task, task_id, task_data["temp_dir"])

    return FileResponse(
        path=file_path,
        filename=task_data["filename"],
        media_type=media_type,
        content_disposition_type="attachment"
    )
