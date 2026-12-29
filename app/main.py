import asyncio
import logging
import os
import uuid
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, BackgroundTasks, File, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app.schemas import (
    ConvertRequest,
    ConvertAcceptedResponse,
    AudioFormat,
    TaskStatus,
    TaskStatusResponse,
)
from app.downloader import (
    download_audio,
    cleanup_task_files,
    DownloaderError,
    salvar_cookies,
    sanitize_log_text,
    MAX_COOKIES_SIZE,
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

MEDIA_TYPES = {
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "wav": "audio/wav",
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

ADS_TXT_LINE = "google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0"


@app.get("/ads.txt", response_class=PlainTextResponse)
async def get_ads_txt():
    ads_file = os.path.join(STATIC_DIR, "ads.txt")
    if os.path.exists(ads_file):
        with open(ads_file, "r", encoding="utf-8") as f:
            content = f.read()
    else:
        content = ADS_TXT_LINE + "\n"
    return PlainTextResponse(content=content)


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


@app.post("/api/cookies")
async def upload_cookies(file: UploadFile = File(...)):
    """Recebe o cookies.txt exportado do navegador e valida na hora."""
    raw = await file.read()
    if len(raw) > MAX_COOKIES_SIZE:
        raise HTTPException(status_code=413, detail="Arquivo maior que 100 KB — não parece um cookies.txt.")
    try:
        resultado = salvar_cookies(raw.decode("utf-8", errors="replace"))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"ok": True, **resultado}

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
