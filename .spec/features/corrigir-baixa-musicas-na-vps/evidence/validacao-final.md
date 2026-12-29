# Evidência T13 — Validação final: VPS (2 URLs) + local + auditoria

- **Data da validação:** 2026-12-29 (America/Sao_Paulo)
- **Alvo de produção:** `https://baixa.lgfsoft.com.br/` (`2.24.101.80`, host `srv1674031`)
- **Aplicação na VPS:** `/opt/projects/baixa-music` (venv em `/opt/projects/baixa-music/.venv`)
- **Serviço:** `baixa-music.service` (systemd, ativo) — `uvicorn app.main:app --host 127.0.0.1 --port 9005` (1 worker)
- **Commit implantado na VPS:** `e364421 feat(phase-6): Testes e documentação`
- **Cobre:** RF-08, RF-09, RNF-01, RNF-04

## 1. Deploy e reinício do serviço

```bash
# Local -> origin
git push origin main
# 3df3382..e364421  main -> main

# VPS
cd /opt/projects/baixa-music
git pull --ff-only origin main
# Updating 314b913..e364421 (fast-forward)

systemctl restart baixa-music
systemctl is-active baixa-music
# active
```

Estado final do ambiente de produção após o deploy e os ajustes necessários
para a validação:

```text
$ systemctl is-active baixa-music
active

$ cd /opt/projects/baixa-music && git log --oneline -1
e364421 feat(phase-6): Testes e documentação

$ .venv/bin/python --version
Python 3.11.15

$ .venv/bin/python -m yt_dlp --version
2026.12.12

$ .venv/bin/pip show yt-dlp-ejs | grep Version
Version: 0.9.0

$ node --version
v22.21.1

$ ffmpeg -version | head -1
ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2026 the FFmpeg developers

$ curl -sS http://127.0.0.1:4416/ping
{"server_uptime":...,"version":"2.0.2"}
```

Ajustes de ambiente feitos na VPS durante a validação (fora do repositório git,
nenhuma alteração em `.env` de produção ou em variáveis `BAIXA_*`):

1. **Node.js suportado pelo `yt-dlp-ejs`:** a VPS estava com `v20.20.2`, que o
   yt-dlp reportava como `(unsupported)`; instalado Node `v22.21.1` em
   `/opt/node22` com link em `/usr/bin/node` (backup do binário antigo em
   `/usr/bin/node.v20.bak`). Sem isso, a extração com o yt-dlp `2026.12.12`
   falhava com `Requested format is not available`.
2. **`yt-dlp-ejs`:** atualizado de `0.8.0` para `0.9.0` no venv da aplicação
   (o yt-dlp `2026.12.12` exige o solver `0.9.0`).
3. **Cookies de sessão válidos:** o `cookies.txt` anterior estava com cookies
   rotacionados pelo YouTube. Um `cookies.txt` válido (exportado de sessão
   logada, não versionado) foi enviado pela própria interface/API:
   `POST /api/cookies` → `HTTP 200 {"ok":true,"cookies":21,"mensagem":"Sessão
   logada detectada e cookies salvos. Teste a conversão agora."}`.
   O arquivo permanece **fora do repositório**, em
   `/opt/projects/baixa-music/cookies.txt` (e backup `cookies.txt.valido`),
   ambos com permissão **`0600`**. Nenhum valor de cookie foi logado ou
   retornado.
4. O provider `bgutil-provider` (`2.0.2`) já estava ativo em `127.0.0.1:4416`.

## 2. Validação na VPS pela interface (2 URLs distintas)

A validação foi executada por um navegador Chromium headless controlando a
interface pública `https://baixa.lgfsoft.com.br/`: preencher o campo de URL,
selecionar o formato **MP3**, clicar em **Converter e Baixar**, aguardar o
status na tela e salvar o arquivo entregue pelo link automático de download.

### 2.1 Música (`https://www.youtube.com/watch?v=dQw4w9WgXcQ`)

| Campo | Resultado |
|---|---|
| `task_id` | `c0e99f93-d36b-4d46-84af-b6f68502fb87` |
| Transição de status | `processing` → `completed` |
| Arquivo sugerido | `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3` |
| Tamanho baixado | `6.403.148` bytes |
| `ffprobe` | `format_name=mp3`, duração `213.043084 s` |
| SHA-256 | `d4c7fbcde405ef28947c3c496366aa089b919f75a61ef026aa83cc4360df65ab` |

### 2.2 Vídeo longo de 10+ min (`https://www.youtube.com/watch?v=aqz-KE-bpKQ`)

| Campo | Resultado |
|---|---|
| `task_id` | `ce655613-af90-4828-a5fa-f7b687535f82` |
| Transição de status | `processing` → `completed` |
| Arquivo sugerido | `Big Buck Bunny 60fps 4K - Official Blender Foundation Short Film.mp3` |
| Tamanho baixado | `17.992.577` bytes |
| `ffprobe` | `format_name=mp3`, duração `634.578141 s` (10 min 34 s) |
| SHA-256 | `f90ffa9e54035fb110254b34992bd2f53920fd35a06d314d31e30965a95e1271` |

### 2.3 Logs da aplicação durante os 2 downloads bem-sucedidos

```text
Dec 29 12:09:10 srv1674031 uvicorn[2269443]: INFO:     "GET / HTTP/1.1" 200 OK
Dec 29 12:09:11 srv1674031 uvicorn[2269443]: INFO:     "POST /api/convert HTTP/1.1" 202 Accepted
Dec 29 12:09:11 srv1674031 uvicorn[2269443]: INFO:     "GET /favicon.ico HTTP/1.1" 404 Not Found
Dec 29 12:09:11 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:12 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:14 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:16 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:17 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:19 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:21 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:21 srv1674031 uvicorn[2269443]: INFO:     "GET /api/download/c0e99f93-d36b-4d46-84af-b6f68502fb87 HTTP/1.1" 200 OK
Dec 29 12:09:22 srv1674031 uvicorn[2269443]: INFO:     "GET / HTTP/1.1" 200 OK
Dec 29 12:09:23 srv1674031 uvicorn[2269443]: INFO:     "POST /api/convert HTTP/1.1" 202 Accepted
Dec 29 12:09:23 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:25 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:26 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:28 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:29 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:31 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:33 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:34 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:36 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:38 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:39 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:41 srv1674031 uvicorn[2269443]: INFO:     "GET /api/status/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
Dec 29 12:09:41 srv1674031 uvicorn[2269443]: INFO:     "GET /api/download/ce655613-af90-4828-a5fa-f7b687535f82 HTTP/1.1" 200 OK
```

### 2.4 Medição RNF-01 na VPS (resposta imediata do convert)

Medição adicional do mesmo vídeo longo pela API pública:

```text
$ curl -sS -w '\n%{http_code} %{time_total}' -X POST https://baixa.lgfsoft.com.br/api/convert \
    -H 'Content-Type: application/json' \
    -d '{"url":"https://www.youtube.com/watch?v=aqz-KE-bpKQ","format":"mp3"}'
{"task_id":"76a9349c-8a24-4b70-88e2-1dc7d6ff5845","status_url":"/api/status/76a9349c-8a24-4b70-88e2-1dc7d6ff5845"}
202 0.166170

$ curl -sS https://baixa.lgfsoft.com.br/api/status/76a9349c-8a24-4b70-88e2-1dc7d6ff5845
{"task_id":"76a9349c-8a24-4b70-88e2-1dc7d6ff5845","status":"completed","download_url":"/api/download/76a9349c-8a24-4b70-88e2-1dc7d6ff5845"}

$ curl -sS -o /dev/null -w 'download HTTP %{http_code} bytes=%{size_download}\n' \
    https://baixa.lgfsoft.com.br/api/download/76a9349c-8a24-4b70-88e2-1dc7d6ff5845
download HTTP 200 bytes=17992577
```

`POST /api/convert` respondeu **202 em 0,166 s** (≤ 2 s) sem aguardar o
download completo do vídeo de 10+ min.

### 2.5 Observação sobre o caminho de falha durante a validação

Antes dos ajustes de ambiente (cookies rotacionados / Node 20 / EJS 0.8), a
interface exibiu exatamente `Não foi possível baixar este vídeo agora. Tente
outro link.` e o status retornou `failed` com `error_message` amigável, sem
stderr na resposta HTTP; o stderr completo do yt-dlp ficou apenas no log nível
ERROR com o `task_id`. Exemplo de log registrado no período:

```text
Dec 29 11:55:37 srv1674031 uvicorn[2262231]: 2026-12-29 11:55:37,289 ERROR 05c379fe-cd84-422a-86df-af5cf286cd7c Falha no download do vídeo. stderr completo do yt-dlp:
Dec 29 11:55:37 srv1674031 uvicorn[2262231]: ERROR: [youtube] aqz-KE-bpKQ: Sign in to confirm you’re not a bot. ...
```

## 3. Validação local (RF-09)

Servidor local iniciado em `127.0.0.1:8010` com o mesmo código e sem
`BAIXA_COOKIES_FILE`/`BAIXA_PROXY_URL`, usando os mesmos endpoints
(`POST /api/convert` → `GET /api/status/{task_id}` → `GET /api/download/{task_id}`)
com a URL `https://www.youtube.com/watch?v=dQw4w9WgXcQ`:

| Formato | `task_id` | POST 202 | Transição | `Content-Type` | Bytes baixados | `ffprobe` |
|---|---|---|---|---|---|---|
| MP3 | `64bd7d27-f261-43c5-8df0-8866ca0f6ccc` | 0,0033 s | `processing` → `completed` | `audio/mpeg` | `6.403.055` | `mp3`, `213.043084 s` |
| M4A | `82441755-b245-403c-9b71-74a3efd2dee6` | 0,0013 s | `processing` → `completed` | `audio/mp4` | `3.446.285` | `mov,mp4,m4a,3gp,3g2,mj2`, `213.043084 s` |
| WAV | `aa9543d9-9e63-4e2d-ac52-4addfab99924` | 0,0014 s | `processing` → `completed` | `audio/wav` | `37.580.878` | `wav`, `213.043084 s` |

Os três downloads locais completaram com sucesso, com os media types e
extensões corretos; o servidor local foi encerrado após a validação.

## 4. Auditoria e limpeza

### 4.1 `pytest` (100%)

```text
$ /home/leofranca47/Projects/baixa-youtube/.venv/bin/pytest /home/leofranca47/Projects/baixa-youtube/tests/ -q
.......................................                                  [100%]
39 passed in 0.42s
```

### 4.2 `pip-audit` (0 vulnerabilidades)

```text
$ .venv/bin/pip-audit -r requirements.txt
No known vulnerabilities found
# exit code 0
```

### 4.3 Segurança / segredos no git

```text
$ git ls-files | grep -iE 'cookies|token|secret'
# (sem saída — nenhum arquivo tracked com cookies/token/secret)

$ ls -l /opt/projects/baixa-music/cookies.txt*
-rw------- 1 root root 3348 Dec 29 12:09 /opt/projects/baixa-music/cookies.txt
-rw------- 1 root root 3063 Dec 29 12:07 /opt/projects/baixa-music/cookies.txt.valido
```

### 4.4 Limpeza

- Servidor local de validação encerrado; arquivos temporários de download
  (`/tmp/opencode/*`) e caches temporários removidos.
- Diretórios temporários órfãos `baixa_diag_*`/`baixa_yt_*` removidos de
  `/tmp` na VPS; `baixa-music.service` reiniciado e confirmado `active`.
- `node_modules` não foi criado no repositório; nenhum arquivo de cookie,
  token ou segredo foi adicionado ao git.

## 5. Aceitação (RF-08, RF-09, RNF-01, RNF-04)

- [x] **RF-08:** 2 URLs distintas baixadas com sucesso na VPS pela interface
      (música `c0e99f93-...` + vídeo longo 10+ min `ce655613-...`), com
      `task_id`, logs, nomes/tamanhos de arquivo e verificação `ffprobe`.
- [x] **RF-09:** fluxo local MP3/M4A/WAV intacto pelos mesmos endpoints;
      suíte `pytest` 100% (39/39).
- [x] **RNF-01:** `POST /api/convert` respondeu `202` em `0,166 s` para vídeo
      de 10+ min na VPS.
- [x] **RNF-04:** `pytest` 100% e `pip-audit` com 0 vulnerabilidades.
