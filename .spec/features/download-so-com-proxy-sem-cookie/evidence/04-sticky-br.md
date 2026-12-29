# 04 — Tentativa 1: sticky + país Brasil embutidos na BAIXA_PROXY_URL (deploy, sem código)

- **Data (UTC):** 2026-12-29 20:48
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-04 (tentativa 1), RF-05, RNF-01, RNF-04
- **Ordem fixa:** tentativa 1 de 3 (sticky+BR no proxy → player clients → PO token). Nenhuma outra correção foi aplicada nesta tentativa: código inalterado (VPS em `7cfe58f`, `--extractor-args youtube:player_client=tv,android,web;fetch_pot=always`), sem `--cookies`.

## Configuração testada (deploy-only, sem código)

- **Arquivo de deploy:** `/etc/systemd/system/baixa-music.service.d/proxy.conf` (modo `0600`)
- **Alteração:** country do login do proxy trocado de `__cr.us` para `__cr.br`, mantendo o mesmo `sessid` fixo (`sessid.baixa010`) — sessão fixa + país Brasil embutidos na própria `BAIXA_PROXY_URL`
- **Formato da URL (segredos mascarados):**

```text
http://<LOGIN>__cr.br;sessid.baixa010:<SENHA_REDACTED>@gw.dataimpulse.com:823
```

- **Aplicação:** `systemctl daemon-reload && systemctl restart baixa-music` (1 worker); env do processo `MainPID` confirmado com `HAS_BR: True`, `HAS_SESSID: True`, `HAS_HOST: gw.dataimpulse.com:823`
- **Código:** nenhum código de composição adicionado a `download_audio` — o comando recebe a `BAIXA_PROXY_URL` integral e verbatim (`--proxy "$BAIXA_PROXY_URL"`).

## Verificação do proxy após a troca

```text
curl -sS --max-time 20 --proxy "$BAIXA_PROXY_URL" https://ipinfo.io/json
ip=189.201.234.139 country=BR region=Bahia city=Posto da Mata org=AS263252 GIGASAT SERVIÇOS DE PROCESSAMENTOS DE DADOS LTDA
```

## Teste proxy-only (sem cookies)

Comando base idêntico ao `download_audio` de `app/downloader.py` (sem `--cookies`):

```text
.venv/bin/python -m yt_dlp --no-playlist --extract-audio --audio-format mp3 \
  --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o <tmp>/%(title)s.%(ext)s --proxy "$BAIXA_PROXY_URL" <URL>
```

### Caso 1 — Conteúdo geral (sucesso)

- **URL:** `https://www.youtube.com/watch?v=dQw4w9WgXcQ` (Rick Astley — Never Gonna Give You Up)
- **Exit code:** 0
- **Duração:** 44.44s
- **Arquivo gerado:** `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3` (6.403.148 bytes)

STDOUT (sanitizado):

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
[download] Destination: /tmp/t04_vu162zq2/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp4

[download] 100% of   11.28MiB in 00:00:19 at 605.39KiB/s
[ExtractAudio] Destination: /tmp/t04_vu162zq2/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3
Deleting original file /tmp/t04_vu162zq2/Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp4 (pass -k to keep)
```

STDERR (sanitizado):

```text
(vazio)
```

### Caso 2 — Música de gravadora (falha)

- **URL:** `https://www.youtube.com/watch?v=EFXAWHXU5Rs` (Gustavo Mioto — Sem Hora Pra Voltar (Ao Vivo), Sony Music BR)
- **Exit code:** 1
- **Duração:** 12.17s
- **Arquivos gerados:** nenhum

STDOUT (sanitizado):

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

STDERR (sanitizado — mensagem completa):

```text
ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats
```

## Resultado da tentativa 1

- Proxy agora em **BR** (`189.201.234.139`, Bahia) com sessão fixa (`sessid.baixa010`).
- **Conteúdo geral:** sucesso proxy-only (exit 0, 6.403.148 bytes).
- **Música de gravadora:** falha persistente com `Requested format is not available` (exit 1) — mesma limitação de DRM (issue yt-dlp #12563) observada no diagnóstico.
- Nenhum segredo (login, senha, sessão do proxy ou cookies) presente neste artefato.
