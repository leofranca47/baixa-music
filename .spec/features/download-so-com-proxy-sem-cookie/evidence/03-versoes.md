# 03 — Versões yt-dlp / ffmpeg / Node.js na VPS

- **Data (UTC):** 2026-12-29 20:52
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-03, RNF-04

## Versões instaladas

```text
yt-dlp: 2026.12.12
ffmpeg: ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2023 the FFmpeg developers
node: v22.21.1
```

Comandos (executados com o `.venv` do deploy):

```text
.venv/bin/python -m yt_dlp --version
ffmpeg -version | head -1
node --version
```

## Comparação do yt-dlp com a última estável do PyPI

```text
pypi_latest: 2026.12.12
pypi_release_date: 2026-12-13T00:16:42.807052Z
```

Consulta feita via `https://pypi.org/pypi/yt-dlp/json` (campo `info.version`).

## Conclusão

- **yt-dlp está atualizado** (`2026.12.12` = última estável publicada no PyPI em `2026-12-13`); não há atualização a aplicar.
- ffmpeg `6.1.1-3ubuntu5` e Node.js `v22.21.1` registrados.
- Como o yt-dlp não estava atrasado, o re-teste pós-atualização do T01 não se aplica (condição de RF-03 não acionada).
- Nenhum segredo presente neste artefato.
