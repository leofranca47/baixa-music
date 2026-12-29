# 06 — Tentativa 3: PO token provider verificado + evidência (sem código)

- **Data (UTC):** 2026-12-29 20:54 (após `05-player-clients.md`)
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-07, RF-04 (tentativa 3), RNF-01, RNF-04
- **Ordem fixa:** tentativa 3 de 3. Sem mudança de código nesta tentativa — `--extractor-args youtube:player_client=tv,android,web;fetch_pot=always` permanece forçado incondicionalmente (`app/downloader.py`), e nenhuma env var de PO token foi introduzida. Proxy BR sticky mantido; **sem cookies**.

## Verificação do provider bgutil

### Provider respondendo na porta 127.0.0.1:4416

```text
$ curl -sS --max-time 5 http://127.0.0.1:4416/ping
{"server_uptime":9541.480709336,"version":"2.0.2"}
```

### Porta em escuta

```text
$ ss -ltnp | grep 4416
LISTEN 0 4096 127.0.0.1:4416 0.0.0.0:* users:(("docker-proxy",pid=2325656,fd=8))
```

### Container em execução e versão

```text
$ docker ps --format "{{.Names}} {{.Image}} {{.Status}} {{.Ports}}"
bgutil-provider brainicism/bgutil-ytdlp-pot-provider Up 3 hours 127.0.0.1:4416->4416/tcp

$ docker inspect bgutil-provider --format "Image={{.Config.Image}} Created={{.Created}} Status={{.State.Status}} StartedAt={{.State.StartedAt}}"
Image=brainicism/bgutil-ytdlp-pot-provider Created=2026-11-14T15:17:52.997562571Z Status=running StartedAt=2026-12-29T18:15:03.768006635Z

$ docker image inspect brainicism/bgutil-ytdlp-pot-provider --format "ID={{.Id}} Created={{.Created}}"
ID=sha256:d7d34108b76e52c7d3b575fe9e797e4bf41c1b2a08f80c5292eff6f851ce8472 Created=2026-10-07T17:20:59.684223244Z
```

### Plugin yt-dlp instalado no `.venv`

```text
$ .venv/bin/python -m pip show bgutil-ytdlp-pot-provider
Name: bgutil-ytdlp-pot-provider
Version: 2.0.2

$ .venv/bin/python -m yt_dlp --version
2026.12.12
```

### Doc oficial do plugin

- Referência: https://github.com/Brainicism/bgutil-ytdlp-pot-provider (README oficial — seção *Installation* / *HTTP Server Option* e *Verification*).
- O README oficial usa `2.0.2` como versão corrente de referência (comando `git clone --single-branch --branch 2.0.2`), e o servidor HTTP em Docker é publicado em `127.0.0.1:4416` — exatamente o que está em execução. Plugin e provider estão ambos em `2.0.2` (versões casadas); **não há atualização pendente**, logo nenhuma atualização foi aplicada.

## Teste proxy-only com provider ativo (sem cookies)

Comando base idêntico ao `download_audio` de `app/downloader.py` (sem `--cookies`; `--extractor-args "youtube:player_client=tv,android,web;fetch_pot=always"`):

### Caso 1 — Conteúdo geral (sucesso)

- **URL:** `https://www.youtube.com/watch?v=dQw4w9WgXcQ`
- **Início (UTC):** 2026-12-29 20:54:13
- **Exit code:** 0
- **Duração:** 36.98s
- **Arquivo gerado:** `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3` (6.403.148 bytes)

STDOUT (sanitizado, trecho relevante):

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
[download] Sleeping 4.00 seconds as required by the site...
[download] 100% of   11.28MiB in 00:00:16 at 719.72KiB/s
[ExtractAudio] Destination: /tmp/t07_8qo2misg/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3
```

STDERR (sanitizado):

```text
(vazio)
```

### Caso 2 — Música de gravadora (falha)

- **URL:** `https://www.youtube.com/watch?v=EFXAWHXU5Rs`
- **Início (UTC):** 2026-12-29 20:54:50
- **Exit code:** 1
- **Duração:** 14.12s
- **Arquivos gerados:** nenhum

STDOUT (sanitizado, trecho relevante):

```text
[youtube] Extracting URL: https://www.youtube.com/watch?v=EFXAWHXU5Rs
[youtube] EFXAWHXU5Rs: Downloading webpage
[youtube] EFXAWHXU5Rs: Downloading tv client config
[youtube] [pot:bgutil:http] Generating a player PO Token for tv client via bgutil HTTP server
[youtube] EFXAWHXU5Rs: Downloading player 4c4e7363-tcl
[youtube] EFXAWHXU5Rs: Downloading tv player API JSON
[youtube] EFXAWHXU5Rs: Downloading android player API JSON
[youtube] [pot:bgutil:http] Generating a gvs PO Token for tv client via bgutil HTTP server
[youtube] [jsc:node] Solving JS challenges using node
```

STDERR (sanitizado — mensagem completa):

```text
ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats
```

## Resultado da tentativa 3

- Provider bgutil `2.0.2` ativo em `127.0.0.1:4416` (Docker `brainicism/bgutil-ytdlp-pot-provider`, plugin `2.0.2`), respondendo a `/ping` e gerando player + gvs PO tokens durante a extração (`[pot:bgutil:http]`).
- **Conteúdo geral:** sucesso proxy-only (exit 0, 6.403.148 bytes) com provider ativo.
- **Música de gravadora:** falha persistente `Requested format is not available` (exit 1), mesmo com provider ativo e PO tokens gerados — limitação de DRM upstream (issue yt-dlp #12563).
- Nenhuma alteração de código no `--extractor-args` nesta tentativa; `fetch_pot=always` segue incondicional; nenhuma env var de PO token foi introduzida.
- Nenhum segredo (proxy, sessão, senha ou cookies) presente neste artefato.
