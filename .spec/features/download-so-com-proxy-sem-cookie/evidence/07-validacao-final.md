# 07 — Deploy da configuração vencedora + watchdog reconfigurado (T09)

- **Data (UTC):** 2026-12-29 20:56–20:58
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-08, RF-10, Q-05 (T09)
- **Escopo deste artefato:** aplicação da configuração vencedora na VPS (deploy-only, **sem mudança de código**) — proxy-only como padrão para conteúdo geral, cookies fora do caminho padrão e watchdog reconfigurado com env próprio. A validação pela interface do site (fluxos completos) é registrada na fase de validação final (T12).

## Configuração aplicada

### 1) Serviço `baixa-music` (drop-in systemd `proxy.conf`)

- Drop-in `/etc/systemd/system/baixa-music.service.d/proxy.conf` (modo `0600`) mantém apenas:
  - `BAIXA_PROXY_URL` com sessão fixa + país Brasil embutidos no login (`__cr.br;sessid.<id>`; valor integral mascarado — RNF-01).
- **Sem `BAIXA_COOKIES_FILE`** no drop-in/serviço → fluxo padrão é proxy-only (cookies fora do caminho padrão).
- **Sem `BAIXA_PLAYER_CLIENTS`** → default atual `tv,android,web` preservado (`fetch_pot=always` incondicional).
- `baixa-music.service` reiniciado com **1 worker** (`uvicorn app.main:app --host 127.0.0.1 --port 9005`, sem `--workers`); `ActiveState=active`; 1 processo uvicorn observado.

Verificação do ambiente do processo `MainPID` após restart (valores sensíveis mascarados):

```text
SERVICE: active
PROCESS_COUNT: 1
BAIXA_PROXY_URL=<REDACTED_STICKY_BR>
COOKIES_DEFAULT_EXISTS=no
COOKIES_VALIDO_DEFAULT_EXISTS=no
```

### 2) Cookies fora do caminho padrão

- `/opt/projects/baixa-music/cookies.txt` e `cookies.txt.valido` movidos para `/opt/baixa-music-fallback/` (diretório `0700`, arquivos `0600`, fora do repositório).
- Caminho padrão do app (`/opt/projects/baixa-music/cookies.txt`) **não existe** mais — fallback opcional de servidor documentado, configurável via `BAIXA_COOKIES_FILE` quando necessário para música de gravadora.

### 3) Watchdog reconfigurado (`watchdog.env`, modo `0600`)

`/opt/projects/baixa-music/watchdog.env` passou a ter env próprio, sem depender do `cookies.txt` do app:

```text
TELEGRAM_BOT_TOKEN=[REDACTED]
TELEGRAM_CHAT_ID=[REDACTED]
BAIXA_PROXY_URL=<REDACTED_STICKY_BR>
BAIXA_COOKIES_FILE='/opt/projects/baixa-music/watchdog-cookies.disabled'
BAIXA_WATCHDOG_TEST_URL='https://www.youtube.com/watch?v=dQw4w9WgXcQ'
```

- `BAIXA_WATCHDOG_TEST_URL` aponta para **conteúdo geral** (`dQw4w9WgXcQ`, Rick Astley — validado proxy-only em `01`, `04`, `06`).
- `BAIXA_COOKIES_FILE` aponta para um caminho dedicado do watchdog **inexistente** (`watchdog-cookies.disabled`) — garante que o watchdog não leia o `cookies.txt` do app nem se um fallback dele for restaurado; `download_audio` só adiciona `--cookies` se o arquivo existir, então o ciclo roda 100% proxy-only.
- Cron permanece inalterado (`/etc/cron.d/baixa-cookie-watchdog`, 4x/dia, carrega `./watchdog.env` via `set -a`).

## Passos de deploy executados

1. Backup de `watchdog.env` para `/root/watchdog.env.bak.20261229` (modo `0600`) e criação de `/opt/baixa-music-fallback/` (`0700`).
2. Movidos `cookies.txt` e `cookies.txt.valido` para `/opt/baixa-music-fallback/` (`0600`).
3. Editado `watchdog.env`: removido o `BAIXA_COOKIES_FILE` antigo (`/opt/projects/baixa-music/cookies.txt`), adicionado `BAIXA_COOKIES_FILE='/opt/projects/baixa-music/watchdog-cookies.disabled'` e `BAIXA_WATCHDOG_TEST_URL` de conteúdo geral.
4. `systemctl daemon-reload && systemctl restart baixa-music` (1 worker; `active`).
5. Confirmados: processo com `BAIXA_PROXY_URL` sticky BR e sem `BAIXA_COOKIES_FILE`; caminho padrão de cookies ausente.
6. Ciclo do watchdog executado manualmente como no cron (com `flock` e carregando `watchdog.env`).

## Ciclo do watchdog observado

Execução com o env novo (mesmo comando do cron):

```text
$ cd /opt/projects/baixa-music && set -a && . ./watchdog.env && set +a \
  && flock -n /var/lock/baixa-cookie-watchdog.lock \
     .venv/bin/python scripts/cookie_watchdog.py >> /var/log/baixa-cookie-watchdog.log 2>&1
```

- Observação com a URL anterior `jNQXAC9IVRw` às 20:56 UTC: falha `bot-check` (`ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you’re not a bot. ...`) — **não** foi classificado como cookie morto; a URL foi então ajustada para o conteúdo geral validado `dQw4w9WgXcQ`.
- Execução final com `BAIXA_WATCHDOG_TEST_URL='https://www.youtube.com/watch?v=dQw4w9WgXcQ'`:

```text
WATCHDOG_EXIT=0
2026-12-29 17:57:54,119 INFO Download de teste concluído com sucesso.
```

- Resultado: ciclo concluído com sucesso, exit 0, **sem alerta de cookie morto** e sem notificação de falha.

## Critérios de aceite (T09)

| Critério | Resultado |
|---|---|
| Proxy-only como padrão para conteúdo geral | Serviço reiniciado com `BAIXA_PROXY_URL` sticky BR e sem `BAIXA_COOKIES_FILE`; watchdog proxy-only passou (exit 0) em `dQw4w9WgXcQ` |
| Cookies ausentes do caminho padrão | `/opt/projects/baixa-music/cookies.txt` e `cookies.txt.valido` movidos para `/opt/baixa-music-fallback/` (`0700`/`0600`); `COOKIES_DEFAULT_EXISTS=no` |
| Watchdog reconfigurado (conteúdo geral + env próprio) | `BAIXA_WATCHDOG_TEST_URL` → `dQw4w9WgXcQ`; `BAIXA_COOKIES_FILE` próprio inexistente; sem dependência do `cookies.txt` do app |
| Ciclo do watchdog sem alerta de cookie morto | Execução final exit 0, log `Download de teste concluído com sucesso.` |
| Reinício com 1 worker | `ActiveState=active`, 1 processo uvicorn, sem `--workers` |
| Sem mudança de código | Deploy-only; `git` do repo em `7cfe58f` (+ alteração de `app/downloader.py` já deployada no T05/T06), nenhum código novo nesta fase |
| RNF-01 | Nenhum segredo (proxy, sessão, senha, cookies, token/chat Telegram) presente neste artefato |

## Rollback

- Restaurar `watchdog.env` de `/root/watchdog.env.bak.20261229` e os arquivos de `/opt/baixa-music-fallback/` para `/opt/projects/baixa-music/`.
- `systemctl restart baixa-music` (1 worker).

---

# 07 (continuação) — Validação final pela interface do site em produção (T12)

- **Data (UTC):** 2026-12-29 21:00–21:05
- **Site:** https://baixa.lgfsoft.com.br/ (VPS `root@2.24.101.80`, `/opt/projects/baixa-music`)
- **Cobre:** RF-08, RF-11, RNF-03 (T12); UI-01 (texto informativo já deployado no site)
- **Método:** navegação real na interface em produção (Chromium headless/Playwright), exercitando os mesmos formulários e endpoints da SPA (`GET /`, `GET /api/search`, `POST /api/convert`, `GET /api/status/{id}`, `GET /api/download/{id}`) — não apenas CLI.
- **Código em produção:** `app/main.py` e `app/downloader.py` idênticos ao repositório local (`sha256` conferido); `app/static/index.html` do T10 (texto informativo de cookies) deployado nesta validação (backup do anterior em `/root/baixa-index.html.bak.20261229`; `sha256` do novo: `56e18f9296715149b26b3241ee0e81740fcd09f3806d95aafb34894def007bfb`). Sem reinício necessário para HTML estático.

## Configuração vencedora ativa no momento da validação (proxy-only)

- Drop-in `/etc/systemd/system/baixa-music.service.d/proxy.conf` (`0600`): apenas `BAIXA_PROXY_URL` com sessão fixa + país Brasil embutidos no login (valor mascarado — RNF-01).
- **Sem `BAIXA_COOKIES_FILE`** e **sem `BAIXA_PLAYER_CLIENTS`** no ambiente do processo (`BAIXA_PROXY_URL=<SET>`; `COOKIES_DEFAULT=no` para `/opt/projects/baixa-music/cookies.txt`).
- Serviço `baixa-music` ativo com **1 único worker** (`uvicorn app.main:app --host 127.0.0.1 --port 9005`, 1 processo uvicorn).
- Cookies de fallback permanecem fora do caminho padrão, em `/opt/baixa-music-fallback/` (`0700`; arquivos `0600`).

## Fluxos validados pela interface

### (a) Download completo de conteúdo geral SEM cookies (RF-08, RNF-03)

- **Passos na tela:** abrir https://baixa.lgfsoft.com.br/ → colar `https://www.youtube.com/watch?v=dQw4w9WgXcQ` no campo “URL do Vídeo” → formato padrão `MP3` → clicar “Converter e Baixar” → aguardar status.
- **Resultado na tela:** `Conversão Concluída!` / `Seu áudio está pronto para baixar.`; botão “Baixar Novamente” apontando para `/api/download/<task_id>`; download automático disparado pela SPA.
- **Arquivo baixado:** `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3`
  - Tamanho: **6.403.148 bytes**
  - `ffprobe`: `format_name=mp3`, duração `213.043084`s
  - Integridade: `file` identifica “Audio file with ID3 version 2.4.0, contains: MPEG ADTS, layer III, v1, variable bitrate, 44.1 kHz, Stereo”
- **Sem cookies:** processo sem `BAIXA_COOKIES_FILE` e caminho padrão de cookies inexistente (ver configuração acima) — download 100% proxy-only.

### (b) Busca por termo retornando resultados na tela (RF-11)

- **Passos na tela:** digitar `Rick Astley Never Gonna Give You Up` no campo “Buscar Vídeos” → clicar “Buscar”.
- **Resultado na tela:** **10 resultados** renderizados em cards com miniatura, título, canal, duração/visualizações e botão “Baixar”; sem mensagem de erro.
- **Primeiro resultado exibido:** `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster)` — canal `Rick Astley` — `3:34 • 1.851.043.827 visualizações` — botão `Baixar`.

### (c) Conversão iniciada por URL colada (RF-11)

- **Passos na tela:** colar `https://www.youtube.com/watch?v=dQw4w9WgXcQ` diretamente no formulário “URL do Vídeo” (sem usar a busca) → clicar “Converter e Baixar”.
- **Resultado na tela:** `Conversão Concluída!` / `Seu áudio está pronto para baixar.`; `href` do botão de download `/api/download/dab7c3ab-0c1d-4408-8d2d-3dbd68d9bcf3`; arquivo MP3 de 6.403.148 bytes baixado pela própria SPA (mesmo arquivo de (a)).
- **Busca + colar URL:** ambos os fluxos de entrada da SPA continuam operacionais pós-mudança.

### (d) Música de gravadora conforme o fallback documentado (RF-08/RF-09, RNF-03)

- **Tentativa 1 — configuração vencedora proxy-only (sem cookies):** colar `https://www.youtube.com/watch?v=EFXAWHXU5Rs` (Sony Music BR) no formulário → clicar “Converter e Baixar”.
  - **Resultado na tela:** `Falha na Conversão` / `Não foi possível baixar este vídeo agora. Tente outro link.` (mensagem fixa pt-BR; nenhum stderr técnico exposto ao cliente — RNF-01/contrato).
  - **Log do servidor (sanitizado):** `ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats` — mesma limitação DRM documentada (issue yt-dlp #12563), comportamento esperado no caso parcial.
- **Tentativa 2 — fallback documentado de cookies de servidor:** para validar o caminho de fallback, foi temporariamente adicionado `BAIXA_COOKIES_FILE=/opt/baixa-music-fallback/cookies.txt` ao drop-in do systemd (backup do drop-in em `/root/proxy.conf.bak.phase5.20261229`, modo `0600`), com restart do serviço; repetida a mesma URL pela interface.
  - **Resultado na tela:** `Falha na Conversão` / `Não foi possível baixar este vídeo agora. Tente outro link.`
  - **Log do servidor (sanitizado):** `ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available...` — na data da validação a onda de DRM do YouTube (issue #12563) ainda bloqueou mesmo com os cookies de fallback carregados; o arquivo de fallback existe fora do repositório (`/opt/baixa-music-fallback/cookies.txt`, `0600`) e o mecanismo de configuração por `BAIXA_COOKIES_FILE` está documentado no README.
  - **Restauração imediata:** drop-in restaurado do backup, `systemctl daemon-reload && systemctl restart baixa-music`; confirmado `ActiveState=active`, 1 worker, ambiente apenas com `BAIXA_PROXY_URL=<SET>` (sem `BAIXA_COOKIES_FILE`) e `COOKIES_DEFAULT=no`.

## Contrato HTTP / UI observados em produção

| Verificação | Resultado |
|---|---|
| `GET /` (SPA) | `200`, HTML com bloco `#cookies-info` visível: “Sobre cookies (último recurso opcional)”, aviso de servidor e “conta Google separada, nunca a sua conta principal”; sem formulário/input de cookies |
| `POST /api/cookies` | `404` (rota removida — RF-10/CT-01) |
| `GET /ads.txt` | `404` |
| `GET /api/search?q=...` | `200` com 10 resultados exibidos na tela |
| `POST /api/convert` → `GET /api/status/{id}` → `GET /api/download/{id}` | Fluxo completo até o arquivo MP3 baixado pela SPA |
| Erro de música de gravadora | Mensagem fixa pt-BR na tela; stderr completo apenas no log do servidor sanitizado |

## Critérios de aceite (T12)

| Critério | Resultado |
|---|---|
| (a) Download completo de conteúdo geral SEM cookies pela interface em produção com configuração vencedora | **PASSOU** — MP3 6.403.148 bytes / 213.04s baixado via SPA com proxy sticky BR e sem cookies (`BAIXA_COOKIES_FILE` ausente; caminho padrão inexistente) |
| (b) Busca por termo retornando resultados na tela | **PASSOU** — 10 resultados renderizados com cards e botão “Baixar” |
| (c) Conversão iniciada por URL colada | **PASSOU** — status `Conversão Concluída!` e download automático pela SPA |
| (d) Música de gravadora conforme fallback documentado | **DOCUMENTADO** — sem cookies falha com mensagem fixa e DRM upstream (#12563); fallback de servidor via `BAIXA_COOKIES_FILE` foi exercitado e manteve a mesma limitação de DRM na data; configuração vencedora restaurada imediatamente |
| RNF-03 (validação pela interface, não só CLI) | **PASSOU** — todos os fluxos acima executados na interface real do site em produção |
| RNF-01 | **PASSOU** — nenhum segredo (proxy, sessão, senha, cookies, token) presente neste artefato; saídas sanitizadas |
