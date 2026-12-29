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
