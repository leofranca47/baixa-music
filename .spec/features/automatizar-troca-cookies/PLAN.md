# Implementation Plan

## Request Summary
- Objective: Watchdog na VPS que executa download de teste a cada 6h com a mesma configuração do app (proxy + cookies via `download_audio`), classifica falhas pelo stderr em 4 categorias e notifica o operador via Telegram com diagnóstico + passo a passo; silencioso em sucesso; script versionado em `scripts/` + cron instalado no deploy.
- Scope: in — script watchdog, classificador puro, notificador Telegram, testes de classificação/notificação, artefato cron versionado, documentação (env vars + passo a passo + instalação), deploy na VPS + smoke. Out — export automático de cookies, mudanças em rotas HTTP/SPA, alteração no cron `baixa-ytdlp-update`, qualquer mudança em `app/` (reuso por import, zero diff no app).
- Tier: standard
- Architecture references (PRESENT, citadas): `AGENTS.md` (regras: subprocesso yt-dlp com args explícitos `shell=False`, stderr técnico nunca na resposta, segredos via env, `pytest` gate 2 do `ralph.sh`), `docs/agents/architecture.md` (camadas e flags condicionais do downloader), `docs/agents/domain_rules.md` (regras de negócio conforme implementadas), `.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md` (padrão cron `/etc/cron.d/baixa-ytdlp-update`: SHELL/PATH header, flock, log em `/var/log/`, modo 0644).

## AS IS — Componentes impactados

```mermaid
flowchart LR
  Usuario["Usuário do app"] -->|"POST /api/convert"| Main["app/main.py"]
  Main -->|"download_audio"| DL["app/downloader.py<br/>cmd yt-dlp inline :79-115<br/>--cookies :103-108, --proxy :111-113"]
  DL -->|"stderr bruto"| Err["DownloaderError.stderr :143"]
  Err -->|"log via sanitize_log_text :49"| Log["log do servidor"]
  Operador["Operador"] -.->|"inspeção manual<br/>sem alerta proativo"| Log
  CronOld["/etc/cron.d/baixa-ytdlp-update<br/>yt-dlp 1x/semana (evidence :128)"]
```

Legenda: hoje o operador só descobre cookie morto/DRM/bot-check por inspeção manual do log sanitizado — nenhum componente verifica a saúde da sessão proativamente. O único cron existente (`baixa-ytdlp-update`) atualiza o yt-dlp semanalmente e não toca na sessão. Nenhum nó novo é alterado: `app/` permanece intocado (reuso por import).

## TO BE — Componentes propostos

```mermaid
flowchart LR
  Cron["/etc/cron.d/baixa-cookie-watchdog<br/>0 */6 * * * (novo, T05 + T07)"] -->|"dispara a cada 6h"| WD["scripts/cookie_watchdog.py<br/>(novo, T01)"]
  WD -->|"reuso por import — flags idênticas<br/>(RF-01)"| DL["app/downloader.py<br/>download_audio (inalterado)"]
  DL -->|"DownloaderError.stderr"| Class["classificar_erro<br/>(novo, T02) — 4 categorias (RF-02)"]
  Class -->|"categoria + diagnóstico + passo a passo"| TG["enviar_notificacao_telegram<br/>(novo, T03) — CT-01, CT-02"]
  CronModel["scripts/baixa-cookie-watchdog.cron<br/>(novo, T05)"] -.->|"copiado no deploy"| Cron
  Docs["docs/cookies-watchdog.md<br/>(novo, T06)"]
```

Legenda: T01 cria o script watchdog (RF-01, RF-04, RF-05) reusando `download_audio` — comando idêntico por construção, zero diff em `app/`. T02 adiciona o classificador puro (RF-02); T03 o notificador Telegram com passo a passo por categoria (RF-03, CT-01) e flag `--enviar-teste` para smoke. T04 cria a suíte de testes (RNF-03); T05 o artefato cron versionado (RF-06, CT-03); T06 a documentação (RF-07); T07/T08 executam deploy e smoke na VPS.

## Tasks

### T01 — Script watchdog executável com download de teste (reuso de `download_audio`)
- **Files**: `scripts/cookie_watchdog.py` (novo)
- **Change**: criar script standalone com shebang `#!/usr/bin/env python3` e bit executável (`chmod +x`, RF-05). `main()` carrega `BAIXA_WATCHDOG_TEST_URL` (CT-02; env obrigatória — ausência → log de erro claro e exit 2, sem fallback hardcoded) e executa `asyncio.run(download_audio(test_url, "mp3", "watchdog"))` importando de `app.downloader` (mesmo venv do app na VPS). Sucesso: `cleanup_task_files(result.temp_dir)` e exit 0 **sem nenhuma notificação** (RF-04). Falha (`DownloaderError`): o stderr bruto chega via `e.stderr` (verified at `app/downloader.py:143`) para classificação (T02); TODO texto logado passa por `sanitize_log_text` (verified at `app/downloader.py:49-71`) e o token do Telegram nunca é logado (RNF-01, padrão `AGENTS.md` "Logs sanitizados"). Argumento `--url <url>` opcional sobrescreve a env para uso manual/smoke.
- **Covers**: RF-01, RF-04, RF-05, CT-02, RNF-01
- **Tests**: `tests/test_cookie_watchdog.py` — com `download_audio` mockada retornando sucesso, o watchdog encerra exit 0, chama `cleanup_task_files` e realiza zero chamadas HTTP.
- **Risk**: Medium — o reuso acopla o teste ao pipeline de áudio completo (ffmpeg); mitigação: é exatamente o que garante flags idênticas ao app (AC RF-01) sem duplicar o builder inline `app/downloader.py:79-115`; rollback: remover `scripts/` (feature isolada, zero impacto no app).
- **Dependencies**: none

### T02 — Classificador puro `classificar_erro(stderr) -> str`
- **Files**: `scripts/cookie_watchdog.py`
- **Change**: função pura (sem I/O) retornando exatamente uma de 4 categorias (RF-02): **"cookie invalidado"** (stderr contém "no longer valid" ou "rotated"), **"DRM experiment"** ("drm protected" ou "format is not available"), **"bot-check"** ("Sign in to confirm" — padrão já tratado no app, verified at `app/downloader.py:128`), **"outro erro"** (nenhum dos anteriores). Prioridade determinística em caso de sobreposição, avaliada nesta ordem: cookie invalidado → DRM experiment → bot-check → outro erro (primeira categoria que casa vence; ordem documentada em docstring). Isolada do I/O para ser trivialmente testável com strings mockadas (sugestão FLEXIBLE do SPEC).
- **Covers**: RF-02
- **Tests**: `tests/test_cookie_watchdog.py` — um caso por categoria + caso de sobreposição ("no longer valid" + "Sign in to confirm" → "cookie invalidado") + erro de rede sem padrões → "outro erro".
- **Risk**: Low — função pura, sem efeitos colaterais.
- **Dependencies**: T01

### T03 — Notificação Telegram com passo a passo por categoria
- **Files**: `scripts/cookie_watchdog.py`
- **Change**: `enviar_notificacao_telegram(categoria: str, stderr_sanitizado: str)` via `httpx` (já presente em `requirements.txt`, sem dependência nova): `POST https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage` com payload `{"chat_id": TELEGRAM_CHAT_ID, "text": ...}` (CT-01). Texto = categoria detectada + diagnóstico + passo a passo distinto por categoria (mapa categoria → mensagem): cookie invalidado → "exporte cookies frescos no navegador logado e substitua o arquivo no caminho configurado (BAIXA_COOKIES_FILE)"; DRM experiment → "aguarde/atualize yt-dlp e teste novamente"; bot-check → "verifique se o cookies.txt contém sessão logada (SID/LOGIN_INFO/SAPISID) e exporte novamente"; outro erro → stderr sanitizado + "inspecione o log do servidor". Enriquecimento opcional: reusar `_cookies_tem_login` (`app/downloader.py:24-31`) no diagnóstico de bot-check/cookie. Segredos `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` somente via env (CT-02, RNF-01). Flag CLI `--enviar-teste` envia mensagem fixa de validação do canal (usada no smoke T08, sem depender de falha real). Falha no envio: log sanitizado (sem token) + exit 1.
- **Covers**: RF-03, CT-01, CT-02, RNF-01
- **Tests**: `tests/test_cookie_watchdog.py` — com HTTP mockado (nenhuma rede real), para cada uma das 4 categorias a mensagem enviada contém a categoria em texto legível e o passo a passo correspondente; payloads de categorias distintas são distintos entre si.
- **Risk**: Medium — manuseio de segredos; mitigação: env-only + teste RNF-01 (logs e repo sem token/chat ID).
- **Dependencies**: T02

### T04 — Suíte de testes do watchdog
- **Files**: `tests/test_cookie_watchdog.py` (novo)
- **Change**: criar suíte seguindo as convenções do repo (pytest-asyncio `asyncio_mode=auto`, `unittest.mock` `patch`/`AsyncMock`/`MagicMock`, padrão de `tests/test_downloader.py`): (1) classificação — 6+ casos de RF-02 incluindo sobreposição e prioridade; (2) sucesso silencioso — zero chamadas HTTP (RF-04); (3) notificação mockada por categoria (RF-03); (4) `--enviar-teste`; (5) env ausente → exit 2. Import via `from scripts.cookie_watchdog import ...` (namespace package com `pythonpath=.` do `pytest.ini`). Suíte existente (51 testes) + novos permanece 100% verde no `pytest` (gate 2 do `ralph.sh`, RNF-03).
- **Covers**: RF-02, RF-03, RF-04, RNF-03
- **Tests**: self — `pytest` verde com a suíte completa (51 + novos).
- **Risk**: Low
- **Dependencies**: T01, T02, T03

### T05 — Artefato cron versionado
- **Files**: `scripts/baixa-cookie-watchdog.cron` (novo), `.gitignore` (alterado)
- **Change**: criar modelo do arquivo cron espelhando o padrão do `/etc/cron.d/baixa-ytdlp-update` (evidence `atualizacao-ytdlp.md:128`): cabeçalho `SHELL=/bin/bash` + `PATH=...`, expressão `0 */6 * * *` (4x/dia, CT-03), usuário `root`, comando wrapper `cd /opt/projects/baixa-music && set -a && . ./watchdog.env && set +a && flock -n /var/lock/baixa-cookie-watchdog.lock .venv/bin/python scripts/cookie_watchdog.py >> /var/log/baixa-cookie-watchdog.log 2>&1`. Segredos ficam em `watchdog.env` na VPS (0600, **nunca versionado**) — adicionar `watchdog.env` ao `.gitignore` (RNF-01). Alvo no deploy: `/etc/cron.d/baixa-cookie-watchdog` modo `0644` (CT-03).
- **Covers**: RF-06, CT-03, RNF-01
- **Tests**: none — artefato de infra; validação estrutural no smoke (T08).
- **Risk**: Low — padrão já comprovado na VPS pelo cron yt-dlp existente.
- **Dependencies**: T01 (referencia o caminho do script)

### T06 — Documentação: env vars, categorias com passo a passo e instalação
- **Files**: `docs/cookies-watchdog.md` (novo), `README.md` (alterado — apontamento)
- **Change**: doc dedicada cobrindo: criação do bot via @BotFather (token) e obtenção do chat ID; todas as env vars do CT-02 (novas `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `BAIXA_WATCHDOG_TEST_URL` + reutilizadas `BAIXA_PROXY_URL`, `BAIXA_COOKIES_FILE`, `YTDLP_COOKIES_FILE`); as 4 categorias com critério de detecção e passo a passo correspondente; procedimento de instalação do cron (copiar artefato, criar `watchdog.env` 0600, chmod 0644) de forma que um operador novo consiga instalar seguindo apenas a doc; orçamento de tráfego ~30 MB/dia (RNF-02). Apontamento breve no `README.md`.
- **Covers**: RF-07, CT-02, RNF-02
- **Tests**: none — verificação por leitura contra o checklist RF-07.
- **Risk**: Low
- **Dependencies**: T05 (referencia o artefato cron)

### T07 — Deploy na VPS baixa-vps
- **Files**: nenhum arquivo do repo (operação na VPS `root@2.24.101.80`, app em `/opt/projects/baixa-music`)
- **Change**: (1) sincronizar o repo na VPS (git pull/checkout do merge) garantindo `scripts/cookie_watchdog.py` executável; (2) criar `/opt/projects/baixa-music/watchdog.env` (modo 0600) com `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `BAIXA_WATCHDOG_TEST_URL` (vídeo oficial curto <60s, ex. canal YouTube/Creators), `BAIXA_PROXY_URL` (mesma do drop-in systemd do app — valor só na VPS, nunca no repo) e `BAIXA_COOKIES_FILE=/opt/projects/baixa-music/cookies.txt`; (3) instalar `cp scripts/baixa-cookie-watchdog.cron /etc/cron.d/baixa-cookie-watchdog && chmod 0644` (CT-03); (4) confirmar `cron` ativo (já `active`/`enabled` per evidence).
- **Covers**: RF-06, CT-02, CT-03, RNF-01
- **Tests**: smoke T08.
- **Risk**: High — produção + segredos + agendamento; mitigação: procedimento reversível e idempotente; rollback: `rm /etc/cron.d/baixa-cookie-watchdog` interrompe o watchdog sem tocar no app.
- **Dependencies**: T04, T05, T06

### T08 — Smoke test na VPS
- **Files**: nenhum arquivo do repo (operação na VPS)
- **Change**: validação end-to-end pós-deploy: (1) caminho sucesso — execução manual forçada do watchdog com env carregado: download de teste passa, zero envio Telegram, `/var/log/baixa-cookie-watchdog.log` registra resultado; (2) caminho notificação — `scripts/cookie_watchdog.py --enviar-teste` entrega mensagem no chat do Telegram do operador; (3) conferir que o log não contém token/chat ID/valores de cookies (RNF-01); (4) conferir disparo da janela cron seguinte (syslog/CRON) respeitando intervalo de 6h (AC RF-01); (5) verificar tráfego ≤ 10 MB por execução no painel DataImpulse na janela (RNF-02).
- **Covers**: RF-01, RF-02, RF-03, RF-04, RF-06 (validação), RNF-01, RNF-02
- **Tests**: none — execução manual documentada; critérios verificáveis listados acima.
- **Risk**: Medium — depende de rede/proxy/YouTube no momento do teste; mitigação: reexecutável a qualquer momento, sem estado.
- **Dependencies**: T07

## Execution Phases
| Phase | Tasks | Parallel-safe? |
|-------|-------|----------------|
| 1 — Watchdog, classificação, Telegram e testes (repo) | T01, T02, T03, T04 | Não — T01–T03 tocam o mesmo arquivo `scripts/cookie_watchdog.py`; T04 depende de todos |
| 2 — Artefato cron e documentação (repo) | T05, T06 | Sim — arquivos distintos (`scripts/baixa-cookie-watchdog.cron` + `.gitignore` vs `docs/cookies-watchdog.md` + `README.md`) |
| 3 — Deploy e smoke na VPS | T07, T08 | Não — smoke depende do deploy concluído |

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| Segredos (token/chat ID/proxy) vazados em log ou commit | Alto — compromete o bot e a conta do proxy | Env-only em `watchdog.env` 0600 fora do repo (`.gitignore`), todo stderr via `sanitize_log_text`, token nunca logado; teste RNF-01 com `git grep` | Rotacionar token no @BotFather e credenciais no DataImpulse; remover artefatos |
| Falso positivo/negativo na classificação (stderr muda de formato entre versões do yt-dlp) | Médio — notificação errada ou ausente | Padrões de match são os mesmos já observados no app (`app/downloader.py:128`); categoria "outro erro" sempre notifica com stderr sanitizado — falha nunca é silenciosa | Ajustar padrões na função pura + testes (T02/T04), redeploy |
| Reuso de `download_audio` executa pipeline completo de áudio (ffmpeg) no check | Baixo — custo de tráfego ~5–10 MB/check (dentro do orçamento RNF-02) | Vídeo de teste curto <60s via env; verificação de tráfego no smoke (T08) | Trocar `BAIXA_WATCHDOG_TEST_URL` por vídeo menor |
| Cron sobrescreve ou conflita com agendamentos existentes na VPS | Médio — produção | Artefato novo e independente (`baixa-cookie-watchdog` ≠ `baixa-ytdlp-update`); flock evita execução sobreposta | `rm /etc/cron.d/baixa-cookie-watchdog` — app não é afetado |
| Notificação Telegram falha (token revogado, chat ID errado) | Médio — falha passa despercebida | Erro de envio logado (sanitizado) + exit 1; flag `--enviar-teste` permite revalidar o canal a qualquer momento | Recriar token via @BotFather, atualizar `watchdog.env` |

## Open Questions
- Escolha do vídeo de teste (`BAIXA_WATCHDOG_TEST_URL`): a SPEC sugere vídeo oficial curto <60s do canal YouTube/Creators, mas o vídeo concreto fica para o deploy (T07). Impacto: apenas RNF-02 — qualquer vídeo <60s atende ao orçamento.
- Envio de notificação em falha do próprio envio: o plano loga + exit 1 (T03). Alternativa seria retry simples — descartado por manter o script enxuto; o cron de 6h reexecuta e renotifica naturalmente.

## Assumptions
- Reusar `download_audio` garante por construção comando idêntico ao do app (AC RF-01): o builder está inline em `app/downloader.py:79-115` (flags condicionais `--cookies` :103-108 e `--proxy` :111-113), `DownloaderError` carrega o stderr bruto (`:143`) e o temp dir é limpo em falha (`:142`, `:172-174`) — verificado por leitura direta.
- `httpx` já está em `requirements.txt` (linha 4) — nenhuma dependência nova (RNF alinhada ao manifest único do repo).
- `from scripts.cookie_watchdog import ...` funciona nos testes: `pytest.ini` define `pythonpath=.` e Python 3.10+ suporta namespace packages (sem `__init__.py` necessário).
- Prioridade de match em sobreposição (cookie → DRM → bot-check) é decisão de planejamento — a SPEC exige apenas determinismo e cobertura por teste (AC RF-02); ajustável em T02 sem impacto de arquitetura.
- Cron ativo e `enabled` na VPS (evidence `atualizacao-ytdlp.md`) — nenhuma instalação adicional de agendador necessária.
- Suíte atual: 51 testes (31 `test_api.py` + 20 `test_downloader.py`, conforme `AGENTS.md`); o plano adiciona `tests/test_cookie_watchdog.py` sem tocar nos arquivos existentes.
