# Evidência T01 — Reprodução da falha na VPS com `--verbose` e causa raiz

- **Data da coleta:** 2026-12-29 (horário local da máquina de desenvolvimento, America/Sao_Paulo)
- **Alvo de produção:** `https://baixa.lgfsoft.com.br/` (resolve para `2.24.101.80`)
- **Servidor HTTP observado:** `server: uvicorn` com proxy `via: 1.1 Caddy`
- **URLs de teste:**
  - `https://www.youtube.com/watch?v=jNQXAC9IVRw`
  - `https://www.youtube.com/watch?v=IxXtgJphWS8`
- **Cobre:** RF-01

## 1. Acesso à VPS (limitação registrada antes da conclusão)

Tentativa de acesso SSH direto para executar o comando manualmente na VPS:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=10 root@2.24.101.80 "cd /opt/projects/baixa-music && ..."
```

Saída completa:

```text
root@2.24.101.80: Permission denied (publickey,password).
```

O ambiente de execução desta sessão não possui chave privada autorizada para
`root@2.24.101.80` (`~/.ssh` contém apenas chaves do GitHub/GitLab e não há
agente SSH carregado). Por isso **não foi possível** abrir shell na VPS para:

- rodar manualmente o `yt-dlp --verbose` dentro de `/opt/projects/baixa-music`;
- ler `journalctl -u baixa-music` ou logs do Caddy/Nginx;
- medir espaço em disco, permissões de `/tmp` e `which ffmpeg` na VPS;
- confirmar as versões instaladas no venv da VPS.

Esses itens ficam marcados como **UNKNOWN (SSH negado)** nas seções abaixo.
Em substituição, a falha na VPS foi reproduzida pelo **endpoint público de
produção**, que executa exatamente `download_audio()` (subprocesso `yt-dlp`
com o comando montado em `app/downloader.py`) dentro da VPS.

O HTML servido em produção é byte-idêntico ao `app/static/index.html` do
repositório (`sha256 489893e046b5f78c95282bc729e76c1c4fb708984e9e35321396f879c5d3b81e`),
o que confirma que a VPS está rodando o código atual deste repositório
(commits até `314b913`, incluindo o upload/validação de cookies e a mensagem
"cookies.txt atual NÃO contém sessão logada").

## 2. Comando que a aplicação monta

Lido de `app/downloader.py` no commit atual (a VPS executa este mesmo código):

```text
<venv python> -m yt_dlp --no-playlist --extract-audio --audio-format mp3 \
  --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o <temp_dir>/%(title)s.%(ext)s \
  [--cookies <YTDLP_COOKIES_FILE>] \
  <url>
```

Na VPS o `YTDLP_COOKIES_FILE` padrão (lido de `app/downloader.py`) é
`/opt/projects/baixa-music/cookies.txt`, e a resposta de produção confirma que
o arquivo existe, mas **não contém cookies de sessão logada**
(`SID`/`LOGIN_INFO`/`SAPISID`).

## 3. Reprodução da falha na VPS via endpoint de produção

Requisição executada externamente contra a VPS:

```bash
curl -sS -m 120 -w '\nHTTP %{http_code} time=%{time_total}s\n' \
  -X POST https://baixa.lgfsoft.com.br/api/convert \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw","format":"mp3"}'
```

Resposta completa (HTTP 422, tempo total 3,78 s):

```text
{"detail":"Erro ao processar áudio: ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips on effectively exporting YouTube cookies\n\nAviso: o cookies.txt atual NÃO contém sessão logada (faltam SID/LOGIN_INFO) — provavelmente foi exportado de um navegador deslogado. Reexporte logado e substitua o arquivo."}
HTTP 422 time=3.782436s
```

Segunda URL distinta, mesma falha (HTTP 422, tempo total 2,15 s):

```bash
curl -sS -m 60 -w '\nHTTP %{http_code} time=%{time_total}s\n' \
  -X POST https://baixa.lgfsoft.com.br/api/convert \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.youtube.com/watch?v=IxXtgJphWS8","format":"mp3"}'
```

```text
{"detail":"Erro ao processar áudio: ERROR: [youtube] IxXtgJphWS8: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips on effectively exporting YouTube cookies\n\nAviso: o cookies.txt atual NÃO contém sessão logada (faltam SID/LOGIN_INFO) — provavelmente foi exportado de um navegador deslogado. Reexporte logado e substitua o arquivo."}
HTTP 422 time=2.152519s
```

Verificação de que a VPS ainda está no fluxo síncrono antigo (sem endpoint de
status, portanto sem `background` ainda):

```text
GET https://baixa.lgfsoft.com.br/api/status/foo -> HTTP 404 {"detail":"Not Found"}
```

## 4. Verificações de ambiente na VPS

| Verificação | Resultado na VPS | Evidência |
|---|---|---|
| Bloqueio de IP de datacenter / bot-check | **SIM** — `Sign in to confirm you’re not a bot` em 2 URLs distintas | Resposta HTTP 422 acima |
| `cookies.txt` presente e com sessão logada | **Presente, mas SEM sessão logada** (`SID`/`LOGIN_INFO`/`SAPISID` ausentes) | Aviso emitido pelo próprio `app/downloader.py` na resposta |
| `ffmpeg` instalado / no PATH | **UNKNOWN** (SSH negado) | — |
| Permissão de escrita no diretório temporário | **UNKNOWN** (SSH negado) | — |
| Espaço em disco | **UNKNOWN** (SSH negado) | — |
| Logs da aplicação (`journalctl -u baixa-music`) | **UNKNOWN** (SSH negado) | — |
| Logs do servidor web (Caddy) | **UNKNOWN** (SSH negado) | — |
| Serviço/workers do uvicorn | **UNKNOWN** (SSH negado) | — |

Nenhuma evidência aponta para falta de `ffmpeg`, permissão ou disco: o
subprocesso falha na extração do YouTube (bot-check), antes de baixar/converter
qualquer mídia.

## 5. Saída `--verbose` completa (referência local, mesmo comando)

Como não foi possível executar `--verbose` dentro da VPS (SSH negado), a
saída `--verbose` completa abaixo foi capturada no ambiente local com o mesmo
comando do `app/downloader.py` (mesmas flags, mesma versão de `yt-dlp` do
`requirements.txt`), para comparação. Observação: o ambiente local **também**
falha atualmente, mas com erro diferente (`The page needs to be reloaded`,
causado por `yt-dlp` desatualizado e ausência do servidor bgutil em
`127.0.0.1:4416`), não com bot-check de IP.

Comando executado localmente:

```bash
TMPD=$(mktemp -d /tmp/baixa_local_diag_XXXX)
timeout 90 .venv/bin/python -m yt_dlp --verbose --no-playlist \
  --extract-audio --audio-format mp3 --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o "$TMPD/%(title)s.%(ext)s" \
  "https://www.youtube.com/watch?v=jNQXAC9IVRw"
```

Saída completa (`stdout` + `stderr`, exit code 1):

```text
[debug] Command-line config: ['--verbose', '--no-playlist', '--extract-audio', '--audio-format', 'mp3', '--audio-quality', '0', '--extractor-args', 'youtube:player_client=tv,android,web;fetch_pot=always', '--js-runtimes', 'node', '--retries', '3', '--fragment-retries', '3', '--no-warnings', '-o', '/tmp/baixa_local_diag_toZq/%(title)s.%(ext)s', 'https://www.youtube.com/watch?v=jNQXAC9IVRw']
[debug] System config "/etc/yt-dlp.conf": ['--js-runtimes', 'node']
[debug] Encodings: locale UTF-8, fs utf-8, pref UTF-8, out utf-8 (dumb,No ANSI), error utf-8 (dumb,No ANSI), screen utf-8 (dumb,No ANSI)
[debug] yt-dlp version stable@2026.10.26 from yt-dlp/yt-dlp [c91f8de0b] (pip)
[debug] Python 3.14.10 (CPython x86_64 64bit) - Linux-7.3.8-4-omarchy-x86_64-with-glibc2.44 (OpenSSL 3.5.10 1 Dec 2026, glibc 2.44)
[debug] exe versions: ffmpeg 9.1 (setts), ffprobe 9.1
[debug] Optional libraries: certifi-2026.10.23, sqlite3-3.54.1
[debug] JS runtimes: node-26.15.1
[debug] Proxy map: {'no': '127.0.0.1,localhost,::1'}
[debug] Request Handlers: urllib
[debug] Plugin directories: /home/leofranca47/Projects/baixa-youtube/.venv/lib/python3.14/site-packages/yt_dlp_plugins
[debug] Loaded 1747 extractors
[debug] [youtube] [pot:bgutil:script-node] No server_home or script_path passed, defaulting to /home/leofranca47/bgutil-ytdlp-pot-provider/server
[debug] [youtube] [pot:bgutil:script-node] Script path doesn't exist: /home/leofranca47/bgutil-ytdlp-pot-provider/server/build/generate_once.js
[debug] [youtube] [pot:bgutil:script-deno] No server_home or script_path passed, defaulting to /home/leofranca47/bgutil-ytdlp-pot-provider/server
[debug] [youtube] [pot:bgutil:script-deno] Script path doesn't exist: /home/leofranca47/bgutil-ytdlp-pot-provider/server/src/generate_once.ts
[debug] [youtube] [pot] PO Token Providers: bgutil:http-2.0.2 (external), bgutil:script-node-2.0.2 (external, unavailable), bgutil:script-deno-2.0.2 (external, unavailable)
[debug] [youtube] [pot] PO Token Cache Providers: memory
[debug] [youtube] [pot] PO Token Cache Spec Providers: webpo
[debug] [youtube] [jsc] JS Challenge Providers: bun (unavailable), deno (unavailable), node, quickjs (unavailable)
[youtube] Extracting URL: https://www.youtube.com/watch?v=jNQXAC9IVRw
[youtube] jNQXAC9IVRw: Downloading webpage
[youtube] jNQXAC9IVRw: Downloading tv client config
[debug] [youtube] Unable to determine player JS variant
        player = /s/player/e03ac44d/player_es6_tcl.vflset/en_US/base.js
[debug] [youtube] Forcing "main" player JS variant for player e03ac44d
        original url = /s/player/e03ac44d/player_es6_tcl.vflset/en_US/base.js
[debug] [youtube] [pot:bgutil:http] No base_url provided, defaulting to http://127.0.0.1:4416
[debug] WARNING: [youtube] [pot:bgutil:http] Error reaching GET http://127.0.0.1:4416/ping (caused by TransportError). Please make sure that the server is reachable at http://127.0.0.1:4416.
[youtube] jNQXAC9IVRw: Downloading player e03ac44d-main
[youtube] jNQXAC9IVRw: Downloading tv player API JSON
[debug] [youtube] jNQXAC9IVRw: tv player response playability status: UNPLAYABLE
[youtube] jNQXAC9IVRw: Downloading android player API JSON
[debug] WARNING: [youtube] jNQXAC9IVRw: Some android client https formats have been skipped as they are missing a URL. YouTube may have enabled the SABR-only streaming experiment for the current session. See  https://github.com/yt-dlp/yt-dlp/issues/12482  for more details
[debug] [youtube] jNQXAC9IVRw: Detected experiment to bind GVS PO Token to video ID for web client
[debug] [youtube] jNQXAC9IVRw: Some web client https formats have been skipped as they are missing a URL. YouTube is forcing SABR streaming for this client. See  https://github.com/yt-dlp/yt-dlp/issues/12482  for more details
ERROR: [youtube] jNQXAC9IVRw: The page needs to be reloaded.
  File "/home/leofranca47/Projects/baixa-youtube/.venv/lib/python3.14/site-packages/yt_dlp/extractor/common.py", line 764, in extract
    ie_result = self._real_extract(url)
  File "/home/leofranca47/Projects/baixa-youtube/.venv/lib/python3.14/site-packages/yt_dlp/extractor/youtube/_video.py", line 4083, in _real_extract
    self.raise_no_formats(reason, expected=True)
    ~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/leofranca47/Projects/baixa-youtube/.venv/lib/python3.14/site-packages/yt_dlp/extractor/common.py", line 1271, in raise_no_formats
    raise ExtractorError(msg, expected=expected, video_id=video_id)
```

## 6. Causa raiz

**Causa raiz primária (confirmada por evidência):** a VPS está em IP de
datacenter e o YouTube aplica **bot-check** ("Sign in to confirm you’re not a
bot") nas requisições vindas desse IP; simultaneamente, o `cookies.txt`
presente na VPS está **sem cookies de sessão logada** (`SID`/`LOGIN_INFO`/
`SAPISID`), provavelmente exportado de navegador deslogado. Portanto o
`yt-dlp` não tem como autenticar a sessão e o download falha antes de gerar
o arquivo — em 2 URLs distintas.

**Causa secundária (evidenciada no ambiente local, provável na VPS —
versão exata da VPS UNKNOWN por SSH negado):** `yt-dlp` desatualizado.
Localmente está `2026.10.26`, enquanto a última estável publicada no PyPI é
`2026.12.12` (ver `evidence/versoes-vps-vs-local.md`), e o erro local
`The page needs to be reloaded` decorre justamente do extrator antigo +
ausência do provider bgutil (PO token) em `127.0.0.1:4416`. O mesmo provider
na VPS não pôde ser verificado (SSH negado).

**Hipóteses descartadas/abaixo na ordem:** falta de `ffmpeg`, permissão de
escrita e disco não têm evidência (falha ocorre na extração do YouTube, antes
de qualquer download/conversão), mas permanecem **UNKNOWN** até acesso SSH
à VPS.

## 7. Conclusão para a correção

1. Garantir `cookies.txt` com sessão logada na VPS (fluxo já existente em
   `/api/cookies`, que valida `SID`/`LOGIN_INFO`/`SAPISID`), fora do git e com
   permissão 0600.
2. Atualizar `yt-dlp` na VPS para a última estável e criar mecanismo de
   atualização periódica (T03).
3. Manter/validar o provider bgutil de PO token em `127.0.0.1:4416` na VPS.
4. Preparar suporte a proxy (`BAIXA_PROXY_URL`, desligado por padrão) como
   segunda linha caso cookies não resolvam o bot-check de IP de datacenter.
