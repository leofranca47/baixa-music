# Diagnóstico VPS — tarefa `9a3ef711-a86e-420e-89d5-b15dba4d9b64`

- **Data da coleta:** 2026-12-29 (horário da VPS `-03:00`, entre 12:56 e 12:59)
- **VPS:** `baixa-vps` (`root@2.24.101.80`, hostname `srv1674031`)
- **Serviço:** `baixa-music` (`/opt/projects/baixa-music`, uvicorn `127.0.0.1:9005`)
- **Vídeo:** `https://www.youtube.com/watch?v=jNQXAC9IVRw`
- **Escopo:** somente diagnóstico (RF-01). Nenhuma correção de código, cookie, yt-dlp ou docker foi aplicada nesta etapa.

## 1. Stderr real da tarefa (journalctl)

Comando (somente leitura):

```sh
journalctl -u baixa-music --no-pager -o short-iso | grep -A2 "9a3ef711"
```

Trecho real coletado:

```
2026-12-29T12:48:31-03:00 srv1674031 uvicorn[2277206]: INFO:     187.0.46.80:0 - "POST /api/convert HTTP/1.1" 202 Accepted
2026-12-29T12:48:31-03:00 srv1674031 uvicorn[2277206]: 2026-12-29 12:48:31,928 WARNING - [cookies] arquivo atual sem sessão logada — restaurado do último upload validado
2026-12-29T12:48:32-03:00 srv1674031 uvicorn[2277206]: 2026-12-29 12:48:32,998 ERROR 9a3ef711-a86e-420e-89d5-b15dba4d9b64 Falha no download do vídeo. stderr completo do yt-dlp:
2026-12-29T12:48:32-03:00 srv1674031 uvicorn[2277206]: ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips on effectively exporting YouTube cookies
2026-12-29T12:48:37-03:00 srv1674031 uvicorn[2277206]: INFO:     187.0.46.80:0 - "GET /api/status/9a3ef711-a86e-420e-89d5-b15dba4d9b64 HTTP/1.1" 200 OK
```

Contexto da linha do tempo no mesmo journal:

- 12:07:37 — `POST /api/cookies` 200 OK (upload de cookies que gerou `cookies.txt.valido`).
- 12:09:11 a 12:18:49 — downloads concluíram com sucesso (incluindo `GET /api/download/... 200 OK`).
- 12:46:33 em diante — todos os downloads passam a falhar com o mesmo `Sign in to confirm you’re not a bot`; as tarefas seguintes registram `[cookies] arquivo atual sem sessão logada — restaurado do último upload validado` e também falham.
- 12:50:29 — restart do serviço (deploy do commit `bdb04f9`, que não alterou `app/downloader.py`; mtime do arquivo é 11:54:47).

## 2. Checagem das 4 hipóteses (em ordem)

### Hipótese 1 — yt-dlp desatualizado: DESCARTADA

```
$ cd /opt/projects/baixa-music && .venv/bin/python -m yt_dlp --version
2026.12.12

$ .venv/bin/pip show yt-dlp
Name: yt-dlp
Version: 2026.12.12
Location: /opt/projects/baixa-music/.venv/lib/python3.11/site-packages

$ curl -sS https://pypi.org/pypi/yt-dlp/json | python -c '...'
2026.12.12
```

A versão instalada no venv é a mesma última versão estável publicada no PyPI na data (`2026.12.12`).

### Hipótese 2 — sessão dos cookies de produção expirada/inválida: CONFIRMADA

Inventário (somente nomes/domínios/expiração, sem valores):

```
$ ls -la /opt/projects/baixa-music/cookies.txt*
-rw-r--r-- 1 root root 1928 Dec 29 12:48 /opt/projects/baixa-music/cookies.txt
-rw------- 1 root root 3063 Dec 29 12:07 /opt/projects/baixa-music/cookies.txt.valido

$ presença de SID / LOGIN_INFO / SAPISID
/opt/projects/baixa-music/cookies.txt:        SID=0 LOGIN_INFO=0 SAPISID=0
/opt/projects/baixa-music/cookies.txt.valido: SID=1 LOGIN_INFO=1 SAPISID=1
```

- O `cookies.txt` vigente (12:48) está **sem** cookies de sessão logada (`SID`/`LOGIN_INFO`/`SAPISID`). Foi reescrito pelo próprio yt-dlp ao final da execução que falhou (mtime 12:48:32, mesmo segundo do erro da tarefa `9a3ef711`), após o mecanismo de restauração copiar o `.valido` (aviso de 12:48:31).
- O backup `cookies.txt.valido` (12:07, do último upload) **contém** `SID`/`LOGIN_INFO`/`SAPISID` e demais cookies `__Secure-*`, com timestamps de expiração futuros. Ainda assim, a sessão **não autentica mais** no YouTube, como comprovado pelos testes HTTP abaixo.

Teste de estado de login no YouTube usando uma cópia do `cookies.txt.valido` (sem alterar os arquivos de produção):

```
$ curl -sS -b copia_do_valido.txt -A "Mozilla/5.0 ... Chrome/131.0 Safari/537.36" https://www.youtube.com/ -o home.html
HTTP=200
$ grep -o '"LOGGED_IN":[a-z]*' home.html
"LOGGED_IN":false
```

```
$ curl -sS -o /dev/null -D - -b copia_do_valido.txt ... https://www.youtube.com/account
HTTP/2 303
location: https://accounts.google.com/ServiceLogin?service=youtube&...
```

Ou seja, mesmo o backup com todos os cookies de sessão presentes é redirecionado para o login do Google: a sessão Google/YouTube foi expirada/invalidada no servidor entre os downloads bem-sucedidos (12:09–12:18) e as falhas a partir de 12:46.

### Hipótese 3 — PO token provider fora do ar: DESCARTADA

```
$ docker ps --filter name=bgutil-provider
bgutil-provider brainicism/bgutil-ytdlp-pot-provider Up 54 minutes

$ curl -sS -m 5 http://127.0.0.1:4416/ping
{"server_uptime":3272.067445063,"version":"2.0.2"}

$ curl -sS -m 5 -i http://127.0.0.1:4416/
HTTP/1.1 400 Bad Request
... (mensagem padrão do provider: "This server is not meant to be accessed directly ...")
```

O container está de pé, o `/ping` responde `version 2.0.2` e o `docker logs` mostra geração de PO tokens (`Generating POT for jNQXAC9IVRw` / `poToken: ...`) para cada tentativa.

### Hipótese 4 — mudança do player do YouTube: NÃO INDICADA

Teste manual reproduzindo as flags de `download_audio` (`app/downloader.py:134-163`) com o mesmo vídeo `jNQXAC9IVRw`, usando cópias dos cookies em `/tmp` (nada em produção foi modificado):

```
cd /opt/projects/baixa-music
.venv/bin/python -m yt_dlp --no-playlist --extract-audio --audio-format mp3 --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o "/tmp/diag_baixa/out/%(title)s.%(ext)s" \
  --cookies /tmp/diag_baixa/cookies_valido.txt \
  "https://www.youtube.com/watch?v=jNQXAC9IVRw"
```

Saída real (idêntica com o `cookies.txt` atual e com o `.valido`):

```
[youtube] Extracting URL: https://www.youtube.com/watch?v=jNQXAC9IVRw
[youtube] jNQXAC9IVRw: Downloading webpage
[youtube] jNQXAC9IVRw: Downloading tv client config
[youtube] [pot:bgutil:http] Generating a player PO Token for tv client via bgutil HTTP server
[youtube] jNQXAC9IVRw: Downloading player e03ac44d-tcl
[youtube] jNQXAC9IVRw: Downloading tv player API JSON
[youtube] jNQXAC9IVRw: Downloading android player API JSON
ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. ...
EXIT=1
```

O erro é exatamente o mesmo da tarefa `9a3ef711`; o PO token foi gerado normalmente e a extração morreu no bot-check porque os cookies não representam sessão autenticada. Não há evidência de regressão de player/flags do yt-dlp (a versão é a última estável e o código de `download_audio` não mudou desde 11:54; downloads funcionaram às 12:09–12:18 com o mesmo binário).

## 3. Causa raiz nomeada

**Sessão dos cookies do YouTube expirada/invalidada no servidor** (hipótese 2): o `cookies.txt.valido` preserva os nomes `SID`/`LOGIN_INFO`/`SAPISID`, mas o YouTube já não os reconhece como sessão logada (`"LOGGED_IN":false` e `303 → accounts.google.com/ServiceLogin`), e o `cookies.txt` vigente ficou adicionalmente sem cookies de login porque o yt-dlp o reescreveu ao final da execução falha. Sem sessão autenticada, o IP de datacenter da VPS recebe `Sign in to confirm you’re not a bot` mesmo com o PO token provider saudável (`bgutil` v2.0.2) e o yt-dlp atualizado (`2026.12.12`).

## 4. Encaminhamento (não executado nesta fase)

- Correção em T02 (fora do escopo de T01): o Leonardo deve reexportar os cookies de um navegador **logado** no YouTube e substituir manualmente `cookies.txt` na VPS (config de servidor), preservando o suporte via env (`BAIXA_COOKIES_FILE`/`YTDLP_COOKIES_FILE`).
- Sem alteração de código nesta fase; nenhum arquivo de produção na VPS foi modificado (cópias de teste ficaram apenas em `/tmp/diag_baixa` e foram removidas).

## 5. Pós-correção (T02 — validado em 2026-12-29, 13:01–13:02 `-03:00`)

- **Causa atendida:** hipótese 2 (sessão Google/YouTube dos cookies expirada/invalidada), conforme seção 3.
- **Correção aplicada:** cookies reexportados de um navegador logado no YouTube (conferido `"LOGGED_IN":true` e `/account` respondendo 200 antes da troca) e substituído manualmente `/opt/projects/baixa-music/cookies.txt` na VPS (`root:root`, modo `600`), sem registrar valores no repositório/log. Nenhuma alteração de código no repo, nenhuma mudança de versão do yt-dlp (`2026.12.12`), PO token (`bgutil` 2.0.2) ou flags de `download_audio` foi necessária.
- **Serviço reiniciado:** `systemctl restart baixa-music`; `systemctl is-active` = `active`; comando inalterado `/opt/projects/baixa-music/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 9005` com **1 worker** (um único processo uvicorn, PID `2286465` — RNF-04).
- **Validação do download (RF-02):**
  - `POST http://127.0.0.1:9005/api/convert` com `{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw","format":"mp3"}` → **HTTP 202**, `task_id` `1ceee151-be9a-4e54-ae0c-b8c001690e3f`, `status_url` `/api/status/1ceee151-be9a-4e54-ae0c-b8c001690e3f`.
  - `GET /api/status/1ceee151-be9a-4e54-ae0c-b8c001690e3f` → `{"task_id":"1ceee151-be9a-4e54-ae0c-b8c001690e3f","status":"completed","download_url":"/api/download/1ceee151-be9a-4e54-ae0c-b8c001690e3f"}` (`download_url` não-nulo).
  - `GET /api/download/1ceee151-be9a-4e54-ae0c-b8c001690e3f` → HTTP 200, `content-type: audio/mpeg`, 230602 bytes; `ffprobe` confirmou `format_name=mp3`, duração `18.99s` (arquivo de áudio válido). Arquivo temporário de validação removido em seguida.
  - `journalctl -u baixa-music` pós-restart sem erros de download (`POST /api/convert 202`, `GET /api/status 200`, `GET /api/download 200`).
- **Escopo preservado:** o backup `cookies.txt.valido` permanece no servidor apenas até a limpeza de artefatos de upload prevista para a fase final (T13/RF-06); nesta fase ele não foi utilizado (o `cookies.txt` novo tem sessão logada).
