# 01 — Reprodução proxy-only com stderr exato na VPS

- **Data (UTC):** 2026-12-29 20:45
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-01, RNF-01, RNF-04
- **Contexto:** executado **antes** de qualquer commit de correção de código desta feature. Apenas `BAIXA_PROXY_URL` ativa (lida do ambiente do processo `baixa-music.service`); **sem `--cookies`** (arquivo de cookies não foi passado ao yt-dlp).
- **Comando base (idêntico ao `download_audio` de `app/downloader.py`, sem a flag `--cookies`):**

```text
.venv/bin/python -m yt_dlp --no-playlist --extract-audio --audio-format mp3 \
  --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o <tmp>/%(title)s.%(ext)s --proxy "$BAIXA_PROXY_URL" <URL>
```

- **Sanitização:** saída filtrada em memória antes de gravar (URL integral do proxy, usuário/senha/sessão do proxy e valores de cookies → `[REDACTED]`; padrões genéricos de credenciais também mascarados). Zero segredos no artefato.
- **Versões no momento do teste:** yt-dlp `2026.12.12`, ffmpeg `6.1.1-3ubuntu5`, Node.js `v22.21.1`.

## Caso 1 — Conteúdo geral (sucesso)

- **URL:** `https://www.youtube.com/watch?v=dQw4w9WgXcQ` (Rick Astley — Never Gonna Give You Up)
- **Duração:** 15.58s
- **Exit code:** 0
- **Arquivo gerado:** `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3` (6.403.148 bytes)

### STDOUT (sanitizado)

```text
[youtube] Extracting URL: https://www.youtube.com/watch?v=dQw4w9WgXcQ
[youtube] dQw4w9WgXcQ: Downloading webpage
[youtube] dQw4w9WgXcQ: Downloading tv client config
[youtube] [pot:bgutil:http] Generating a player PO Token for tv client via bgutil HTTP server
[youtube] dQw4w9WgXcQ: Downloading player e03ac44d-tcl
[youtube] dQw4w9WgXcQ: Downloading tv player API JSON
[youtube] dQw4w9WgXcQ: Downloading android player API JSON
[youtube] [pot:bgutil:http] Generating a gvs PO Token for tv client via bgutil HTTP server
[youtube] [jsc:node] Solving JS challenges using node
[info] dQw4w9WgXcQ: Downloading 1 format(s): 18
[download] Sleeping 3.00 seconds as required by the site...
[download] Destination: /tmp/t01_miltplv8/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp4

[download]   0.0% of   11.28MiB at  Unknown B/s ETA Unknown
[download]   0.0% of   11.28MiB at    2.52MiB/s ETA 00:04  
[download]   0.1% of   11.28MiB at  277.01KiB/s ETA 00:41
[download]   0.1% of   11.28MiB at  578.43KiB/s ETA 00:19
[download]   0.3% of   11.28MiB at  593.04KiB/s ETA 00:19
[download]   0.5% of   11.28MiB at  472.69KiB/s ETA 00:24
[download]   1.1% of   11.28MiB at  823.45KiB/s ETA 00:13
[download]   2.2% of   11.28MiB at    1.50MiB/s ETA 00:07
[download]   4.4% of   11.28MiB at    2.63MiB/s ETA 00:04
[download]   8.9% of   11.28MiB at    4.42MiB/s ETA 00:02
[download]  17.7% of   11.28MiB at    6.93MiB/s ETA 00:01
[download]  35.4% of   11.28MiB at    8.19MiB/s ETA 00:00
[download]  70.9% of   11.28MiB at    9.39MiB/s ETA 00:00
[download]  84.7% of   11.28MiB at    9.65MiB/s ETA 00:00
[download]  84.7% of   11.28MiB at  Unknown B/s ETA Unknown
[download]  84.7% of   11.28MiB at  Unknown B/s ETA Unknown
[download]  84.7% of   11.28MiB at    3.42MiB/s ETA 00:00  
[download]  84.8% of   11.28MiB at  519.78KiB/s ETA 00:03
[download]  84.9% of   11.28MiB at  664.38KiB/s ETA 00:02
[download]  85.2% of   11.28MiB at  844.83KiB/s ETA 00:02
[download]  85.8% of   11.28MiB at    1.23MiB/s ETA 00:01
[download]  86.9% of   11.28MiB at    2.11MiB/s ETA 00:00
[download]  89.1% of   11.28MiB at    3.76MiB/s ETA 00:00
[download]  93.5% of   11.28MiB at    6.52MiB/s ETA 00:00
[download] 100.0% of   11.28MiB at    8.87MiB/s ETA 00:00
[download] 100% of   11.28MiB in 00:00:01 at 6.47MiB/s   
[ExtractAudio] Destination: /tmp/t01_miltplv8/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3
Deleting original file /tmp/t01_miltplv8/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp4 (pass -k to keep)
```

### STDERR (sanitizado)

```text
(vazio)
```

## Caso 2 — Música de gravadora (falha)

- **URL:** `https://www.youtube.com/watch?v=EFXAWHXU5Rs` (Gustavo Mioto — Sem Hora Pra Voltar (Ao Vivo), Sony Music BR)
- **Duração:** 5.52s
- **Exit code:** 1
- **Arquivos gerados:** nenhum

### STDOUT (sanitizado)

```text
[youtube] Extracting URL: https://www.youtube.com/watch?v=EFXAWHXU5Rs
[youtube] EFXAWHXU5Rs: Downloading webpage
[youtube] EFXAWHXU5Rs: Downloading tv client config
[youtube] [pot:bgutil:http] Generating a player PO Token for tv client via bgutil HTTP server
[youtube] EFXAWHXU5Rs: Downloading player e03ac44d-tcl
[youtube] EFXAWHXU5Rs: Downloading tv player API JSON
[youtube] EFXAWHXU5Rs: Downloading android player API JSON
[youtube] [pot:bgutil:http] Generating a gvs PO Token for tv client via bgutil HTTP server
[youtube] [jsc:node] Solving JS challenges using node
```

### STDERR (sanitizado — mensagem completa)

```text
ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats
```

## Conclusão do diagnóstico inicial

- Proxy-only **funciona para conteúdo geral** na data (exit 0, 6,4 MB gerados).
- Proxy-only **falha para música de gravadora** (Sony Music BR) com `ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats` (exit 1).
- O provider bgutil respondeu durante a extração (`[pot:bgutil:http]` gerou player e gvs PO tokens) e o runtime JS `node` foi usado (`[jsc:node]`).
- Nenhum segredo (proxy ou cookies) presente neste artefato.
