# Relatório final — download-so-com-proxy-sem-cookie

- **Data (UTC):** 2026-12-29
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Feature:** `download-so-com-proxy-sem-cookie`
- **Cobre:** RF-08, RF-09 (e consolida RF-01 a RF-07)
- **Decisão de sucesso:** **SUCESSO PARCIAL** (Q-01) — conteúdo geral passa a ser proxy-only em produção; música de gravadora permanece coberta pelo fallback documentado de cookies de servidor por causa do bloqueio DRM upstream (issue yt-dlp #12563).

## Resumo das tentativas (ordem fixa do RF-04)

Cada tentativa foi executada de forma fresca e datada, uma correção por vez, com o proxy mantido e sem cookies. Artefatos de evidência individuais em `evidence/`.

### Tentativa 0 — Reprodução proxy-only (RF-01, `01-reproducao-proxy-only.md`)

- **Configuração:** apenas `BAIXA_PROXY_URL` (US sticky da configuração vigente), sem `--cookies`, yt-dlp `2026.12.12`, ffmpeg `6.1.1-3ubuntu5`, Node `v22.21.1`.
- **Conteúdo geral** (`dQw4w9WgXcQ`): sucesso, exit 0, 6.403.148 bytes.
- **Música de gravadora** (`EFXAWHXU5Rs`, Sony Music BR): falha, exit 1.
  - Erro exato: `ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats`

### Tentativa 1 — Sticky + país Brasil embutidos na `BAIXA_PROXY_URL` (T04, RF-04/RF-05, `04-sticky-br.md`)

- **Data (UTC):** 2026-12-29 20:48
- **Configuração testada (deploy-only, sem código):** `/etc/systemd/system/baixa-music.service.d/proxy.conf` alterado de `__cr.us` para `__cr.br`, mantendo o `sessid` fixo. URL integral e verbatim entregue ao yt-dlp (`--proxy "$BAIXA_PROXY_URL"`); nenhum código de composição em `download_audio`.
- **Proxy confirmado:** IP `189.201.234.139`, país `BR` (Bahia).
- **Conteúdo geral:** **SUCESSO** — exit 0, 44.44s, 6.403.148 bytes.
- **Música de gravadora:** **FALHA** — exit 1, 12.17s.
  - Erro exato: `ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats`

### Tentativa 2 — Player clients alternativos via `BAIXA_PLAYER_CLIENTS` (T06, RF-04/RF-06, `05-player-clients.md`)

- **Data (UTC):** 2026-12-29 20:50–20:54
- **Configuração:** proxy BR sticky da tentativa 1 mantido; sem cookies; código do T05 deployado (`player_client=<BAIXA_PLAYER_CLIENTS>;fetch_pot=always`).
- **Run 1 — `web_safari,mweb`:**
  - Conteúdo geral: **SUCESSO** — exit 0, 175.76s, 6.403.366 bytes.
  - Música de gravadora: **SUCESSO** — exit 0, 31.19s, 6.394.088 bytes (resultado de uma rodada fresca; comportamento DRM oscila por ondas — issue yt-dlp #12563).
- **Run 2 — `android_vr`:**
  - Conteúdo geral: **FALHA** — exit 1, 5.99s.
  - Música de gravadora: **FALHA** — exit 1, 8.25s.
  - Erro exato (ambos): `ERROR: unable to download video data: HTTP Error 403: Forbidden`

### Tentativa 3 — PO token provider verificado (T07, RF-04/RF-07, `06-po-token.md`)

- **Data (UTC):** 2026-12-29 20:54
- **Configuração:** sem mudança de código — `fetch_pot=always` permanece incondicional; nenhuma env var de PO token introduzida. Proxy BR sticky mantido; sem cookies.
- **Provider:** `bgutil-ytdlp-pot-provider` `2.0.2` (plugin `.venv` e container Docker `brainicism/bgutil-ytdlp-pot-provider`), ativo em `127.0.0.1:4416`, `/ping` respondendo `{"version":"2.0.2"}`, sem atualização pendente conforme doc oficial (https://github.com/Brainicism/bgutil-ytdlp-pot-provider).
- **Conteúdo geral:** **SUCESSO** — exit 0, 36.98s, 6.403.148 bytes, PO tokens gerados (`[pot:bgutil:http]`).
- **Música de gravadora:** **FALHA** — exit 1, 14.12s, PO tokens gerados.
  - Erro exato: `ERROR: [youtube] EFXAWHXU5Rs: Requested format is not available. Use --list-formats for a list of available formats`

## Decisão da configuração vencedora

- **Conteúdo geral:** **proxy-only como padrão de produção** — `BAIXA_PROXY_URL` com sessão fixa + país Brasil embutidos no login do deploy, sem cookies (`BAIXA_COOKIES_FILE` fora do fluxo padrão).
- **Música de gravadora:** permanece com o bloqueio DRM do YouTube, experimento rastreado na **issue yt-dlp #12563** (oscila por ondas; pode alternar entre `This video is DRM protected` / `Requested format is not available` e sucesso pontual, como observado em `web_safari,mweb`). Por ser limitação upstream instável, **cookies de servidor ficam como fallback opcional documentado** para música de gravadora — arquivo fora do repositório, permissão restrita, configurado apenas por `BAIXA_COOKIES_FILE` no servidor, sem upload HTTP/UI (`POST /api/cookies` permanece 404 — RF-10).

## Decisão do watchdog de cookies (Q-05 — item explícito)

- `BAIXA_WATCHDOG_TEST_URL` passa a apontar para **conteúdo geral** (URL de conteúdo geral estável), em vez de música de gravadora.
- O watchdog ganha **env próprio em `watchdog.env`** (URL de teste, token/chat do Telegram e env do watchdog) **sem depender do `cookies.txt` do app** — o fallback de cookies do app não é mais caminho padrão, então o watchdog não deve herdar nem ler `cookies.txt` da aplicação.
- Objetivo: eliminar alertas 4x/dia de "cookie morto" após o flip para proxy-only, mantendo o sinal de falhas relevantes por Telegram.
- A aplicação dessa decisão (VPS) está registrada em `07-validacao-final.md` (T09).

## Arquivos de evidência

| Artefato | Conteúdo |
|---|---|
| `01-reproducao-proxy-only.md` | Reprodução inicial proxy-only com stderr exato (RF-01) |
| `02-verificacao-proxy.md` | IP, país e rotação do proxy (RF-02) |
| `03-versoes.md` | Versões yt-dlp/ffmpeg/Node + comparação PyPI (RF-03) |
| `04-sticky-br.md` | Tentativa 1 — sticky + BR (RF-04/RF-05) |
| `05-player-clients.md` | Tentativa 2 — player clients via env (RF-04/RF-06) |
| `06-po-token.md` | Tentativa 3 — provider bgutil verificado (RF-04/RF-07) |
| `07-validacao-final.md` | Deploy da configuração vencedora + watchdog (T09) e validação final pela interface em produção (T12) |
| `relatorio-final.md` | Este relatório (RF-08/RF-09) |

## Validação final da suíte pytest (T13)

- **Data (UTC):** 2026-12-29 21:05
- **Comando:** `/home/leofranca47/Projects/baixa-youtube/.venv/bin/pytest /home/leofranca47/Projects/baixa-youtube/tests/`
- **Resultado:** **77 passed em 0.50s** — 100% verde, sem falhas ou skips.
  - `tests/test_api.py`: 32 testes (inclui o teste novo do texto informativo de cookies da SPA, T10/UI-01)
  - `tests/test_cookie_watchdog.py`: 23 casos (20 funções, 1 parametrizada com 4 casos)
  - `tests/test_downloader.py`: 22 testes (inclui os 2 testes novos de seleção de player client via `BAIXA_PLAYER_CLIENTS`, T05/RF-06)
- **Guard test RF-10/CT-01:** `tests/test_api.py::test_upload_cookies_route_removed_returns_404` **PASSED** (`POST /api/cookies` retorna 404); confirmado também em produção (`POST /api/cookies` → 404).
- **Superfície HTTP (CT-01):** rotas de API inalteradas — apenas `POST /api/convert`, `GET /api/search`, `GET /api/status/{task_id}` e `GET /api/download/{task_id}` (mais `/`, `/static`, docs padrão do FastAPI); nenhum endpoint novo criado e `/api/cookies` ausente.
- **Contagem final:** 77 testes coletados, 77 aprovados, 0 falhas.

## RNF-01 — Segredos

Nenhum segredo (login/senha/sessão do proxy, conteúdo de cookies ou token Telegram) aparece neste relatório ou nos artefatos de evidência; saídas foram sanitizadas antes de gravar.
