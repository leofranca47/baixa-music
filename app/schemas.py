from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator


class AudioFormat(str, Enum):
    mp3 = "mp3"
    m4a = "m4a"
    wav = "wav"


class TaskStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class ConvertRequest(BaseModel):
    url: HttpUrl
    format: AudioFormat = AudioFormat.mp3

    @field_validator("url", mode="before")
    @classmethod
    def validate_url_string(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("URL deve ser uma string.")
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError("A URL deve iniciar com http:// ou https://")
        return v


class ConvertAcceptedResponse(BaseModel):
    """Resposta HTTP 202 do POST /api/convert (CT-01)."""
    task_id: str
    status_url: str


class TaskStatusResponse(BaseModel):
    """Resposta HTTP 200 do GET /api/status/{task_id} (CT-02)."""
    task_id: str
    status: TaskStatus
    download_url: Optional[str] = None
    error_message: Optional[str] = None

    @model_validator(mode="after")
    def validate_status_fields(self) -> "TaskStatusResponse":
        if self.download_url is not None and self.status != TaskStatus.completed:
            raise ValueError("download_url só é permitido quando status é 'completed'.")
        if self.error_message is not None and self.status != TaskStatus.failed:
            raise ValueError("error_message só é permitido quando status é 'failed'.")
        return self


class SearchResult(BaseModel):
    """Item de resultado da busca de vídeos (CT-01, RF-08)."""
    video_id: str
    url: str
    titulo: str
    canal: str
    duracao_segundos: Optional[int]
    thumbnail_url: str
    visualizacoes: Optional[int] = None


class SearchResponse(BaseModel):
    """Resposta HTTP 200 do GET /api/search (CT-01, RF-08): 0 a 10 itens."""
    resultados: List[SearchResult] = Field(default_factory=list, max_length=10)


class ConvertResponse(BaseModel):
    """Schema legado da resposta síncrona de /api/convert (obsoleto)."""
    task_id: str
    title: str
    format: AudioFormat
    download_url: str
