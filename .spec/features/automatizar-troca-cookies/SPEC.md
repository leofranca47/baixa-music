# SPEC: automatizar-troca-cookies

## Metadata
- Source: developer description via /plan
- Service: baixa-youtube (monolito FastAPI + watchdog na VPS baixa-vps)
- Tier: standard
- Version: 1.0
- Architecture references: `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md`, `.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md` (padrão cron existente na VPS)

## Context
O app baixa áudio do YouTube autenticado por `cookies.txt` de navegador logado (via env `BAIXA_COOKIES_FILE`/`YTDLP_COOKIES_FILE`, verificado em `app/downloader.py:103-108`) e proxy sticky US via `BAIXA_PROXY_URL` (`app/downloader.py:111-113`). O YouTube invalida essa sessão periodicamente (rotação de cookies / experimentos DRM / bot-check). Hoje a detecção é **manual**: o operador só percebe a sessão morta quando um download do app falha com `FRIENDLY_ERROR_MESSAGE` (`app/main.py:56`) e o stderr sanitizado aparece no log — sem alerta proativo, a ferramenta fica indisponível por tempo indeterminado até uma inspeção manual.

O desenvolvedor confirmou (checkpoints §3, 2026-12-29) a **abordagem A — Watchdog + notificação**: um script na VPS executa um download de teste a cada 6 horas com a MESMA configuração do app; em caso de falha, classifica o modo pelo stderr e notifica via Telegram (bot @BotFather, token e chat ID via env) com diagnóstico + passo a passo. O export de cookies do navegador permanece manual (a sessão fresca só existe no browser). Já existe precedente de cron gerenciado na VPS: `/etc/cron.d/baixa-ytdlp-update` (atualização semanal do yt-dlp, verificado em `.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md:128`).

Orçamento de tráfego do plano DataImpulse confirmado: ~5–10 MB por check, 4 checks/dia ≈ 30 MB/dia.

## AS IS — Estado atual

```mermaid
flowchart LR
  Usuario["Usuário do app"] -->|"POST /api/convert"| App["app/main.py"]
  App -->|"download_audio"| DL["app/downloader.py<br/>yt-dlp com --cookies + --proxy"]
  DL -->|"stderr com falha"| Log["log sanitizado<br/>sanitize_log_text"]
  Operador["Operador"] -.->|"percebe a falha só manualmente<br/>sem alerta automático"| Log
  CronOld["/etc/cron.d/baixa-ytdlp-update<br/>atualiza yt-dlp 1x/semana"]
```

Fluxo atual: o yt-dlp falha com cookie morto/DRM/bot-check, o stderr é sanitizado por `sanitize_log_text` (`app/downloader.py:49`) e o cliente recebe `FRIENDLY_ERROR_MESSAGE` (`app/main.py:56`). Nenhum mecanismo verifica a saúde da sessão proativamente — o operador descobre a falha por inspeção manual. O único cron existente (`baixa-ytdlp-update`) atualiza o yt-dlp semanalmente e não toca na sessão.

## TO BE — Estado proposto

```mermaid
flowchart LR
  CronW["NEW_/etc/cron.d/baixa-cookie-watchdog (novo)"] -->|"dispara a cada 6h"| WD["NEW_scripts/cookie_watchdog.py (novo)"]
  WD -->|"mesma configuração do app:<br/>--cookies + --proxy (RF-01)"| YTDLP["subprocesso yt-dlp<br/>vídeo pequeno conhecido"]
  YTDLP -->|"returncode 0"| Silencio["nenhuma notificação enviada (RF-04)"]
  YTDLP -->|"stderr com falha"| Class["NEW_classificação do stderr:<br/>cookie/drm/bot-check/outro (RF-02)"]
  Class -->|"diagnóstico + passo a passo"| Telegram["NEW_Telegram sendMessage<br/>token e chat ID via env (RF-03, CT-01, CT-02)"]
  Operador2["Operador"] -->|"exporta cookies frescos<br/>(permanece manual)"| Cookies["cookies.txt na VPS"]
  Cookies -->|"lido pelo próximo check"| WD
```

Nós novos: cron `/etc/cron.d/baixa-cookie-watchdog` (RF-06, CT-03), script `scripts/cookie_watchdog.py` (RF-05, RF-01), classificador de stderr (RF-02) e o envio via Telegram (RF-03, CT-01, CT-02, com segredos via env — RNF-01). O loop se fecha no operador: notificação → export manual de cookies → próximo check volta a passar em silêncio (RF-04). O tráfego do proxy fica limitado ao orçamento de ~30 MB/dia (RNF-02).

## Scope
- **In**: script watchdog versionado em `scripts/` (novo diretório no repo); download de teste periódico com a mesma configuração do app; classificação de falha por stderr; notificação Telegram com diagnóstico + passo a passo; silêncio em sucesso; cron em `/etc/cron.d/` instalado pelo deploy; testes da lógica de classificação; documentação (env vars, instalação do cron, passo a passo por diagnóstico).
- **Out**: export automático de cookies do navegador (extensão auto-upload — opção B descartada); conta dedicada aged (opção C); qualquer mudança nas rotas HTTP do app ou na SPA; restauração/rotação automática de cookies; alteração no cron existente `baixa-ytdlp-update`.

## RIGID (Non-Negotiable)

### Functional Requirements

- RF-01 [Event-driven]: Quando o cron disparar (a cada 6 horas, 4 execuções/dia), o watchdog DEVE executar um download de teste de um vídeo pequeno e conhecido, construindo o comando yt-dlp com a MESMA configuração do app: proxy via `BAIXA_PROXY_URL` (verified at app/downloader.py:111) e cookies via `BAIXA_COOKIES_FILE`/`YTDLP_COOKIES_FILE` (verified at app/downloader.py:103-108), usando as mesmas flags condicionais do downloader.
  - AC: Com o mesmo ambiente do app setado (`BAIXA_PROXY_URL` + arquivo de cookies existente), o comando yt-dlp gerado pelo watchdog contém `--proxy <BAIXA_PROXY_URL>` e `--cookies <arquivo>`, idêntico ao que `download_audio` geraria para a mesma URL; a URL de teste é configurável por env (CT-02).
  - AC: Executando o watchdog 2 vezes seguidas com o mesmo ambiente, a segunda execução ocorre no mínimo 6 horas após a primeira (agendamento, não loop contínuo).

- RF-02 [Event-driven]: Quando o download de teste falhar (returncode ≠ 0), o watchdog DEVE classificar o modo de falha pelo stderr em exatamente uma de quatro categorias: **cookie invalidado** (stderr contém "no longer valid" ou "rotated"), **DRM experiment** (stderr contém "drm protected" ou "format is not available"), **bot-check** (stderr contém "Sign in to confirm", padrão já tratado no app — verified at app/downloader.py:128) ou **outro erro** (nenhum dos padrões anteriores).
  - AC: Dado stderr contendo "no longer valid", a classificação retorna "cookie invalidado" e nenhuma outra categoria.
  - AC: Dado stderr contendo "drm protected", a classificação retorna "DRM experiment" e nenhuma outra categoria.
  - AC: Dado stderr contendo "Sign in to confirm", a classificação retorna "bot-check" e nenhuma outra categoria.
  - AC: Dado stderr sem nenhum dos padrões (ex.: erro de rede), a classificação retorna "outro erro".
  - AC: A prioridade de match entre categorias sobrepostas é determinística e coberta por teste.

- RF-03 [Event-driven]: Quando uma falha for classificada, o watchdog DEVE enviar notificação via Telegram (Bot API, bot criado pelo @BotFather) contendo: a categoria classificada, o diagnóstico e o passo a passo específico para a categoria (ex.: cookie invalidado → "exporte cookies frescos no navegador logado e envie o caminho").
  - AC: Para cada uma das 4 categorias, existe um passo a passo distinto e a mensagem enviada contém o passo a passo correspondente à categoria detectada.
  - AC: A mensagem enviada contém a categoria detectada em texto legível.

- RF-04 [Unwanted]: Quando o download de teste passar (returncode 0), o watchdog NÃO DEVE enviar nenhuma notificação Telegram nem gerar alerta.
  - AC: Com o teste passando, zero chamadas à API do Telegram são realizadas durante a execução do watchdog.

- RF-05 [State-driven]: Enquanto o watchdog existir, o script DEVE estar versionado no repositório dentro do diretório `scripts/` (novo diretório; hoje inexistente no repo).
  - AC: `git ls-files scripts/` retorna o script do watchdog após o merge; o script é executável (`+x`).

- RF-06 [Event-driven]: Quando o deploy instalar o watchdog na VPS, ele DEVE registrar o agendamento via arquivo cron em `/etc/cron.d/` (mesmo padrão do `/etc/cron.d/baixa-ytdlp-update` existente — verified at .spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md:128), com período de 6 horas, invocando o script versionado.
  - AC: Após o deploy, existe um arquivo em `/etc/cron.d/` para o watchdog cuja expressão cron executa 4 vezes/dia em intervalos de 6 horas e cujo comando aponta para o script do watchdog na VPS.

- RF-07 [Event-driven]: Quando o operador receber uma notificação, a documentação do repo DEVE conter o passo a passo correspondente a cada categoria de diagnóstico, além das variáveis de ambiente exigidas e do procedimento de instalação do cron.
  - AC: A documentação descreve as 4 categorias com seu passo a passo e lista todas as env vars do CT-02; um operador novo consegue instalar o cron seguindo apenas a documentação.

### Contracts

- CT-01: Notificação Telegram — `POST https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage` com payload `{chat_id: <TELEGRAM_CHAT_ID>, text: <mensagem com categoria + diagnóstico + passo a passo>}` (novo contrato; envio só em falha — RF-03/RF-04).
- CT-02: Variáveis de ambiente — novas: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (segredos, nunca no repo), `BAIXA_WATCHDOG_TEST_URL` (URL do vídeo pequeno de teste). Reutilizadas do app (verified at app/downloader.py:19,103-113): `BAIXA_PROXY_URL`, `BAIXA_COOKIES_FILE`, `YTDLP_COOKIES_FILE`.
- CT-03: Artefato de agendamento — `/etc/cron.d/baixa-cookie-watchdog` (novo), modo `0644`, expressão `0 */6 * * *`, seguindo o padrão do `baixa-ytdlp-update` (log em `/var/log/` + lock, conforme evidence existente).

### Non-Functional Requirements
- RNF-01: Segredos (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, credenciais do proxy em `BAIXA_PROXY_URL`, valores de cookies) existem SOMENTE via variáveis de ambiente; nenhum segredo é commitado ao repo nem aparece em log — todo stderr logado pelo watchdog passa por `sanitize_log_text` (verified at app/downloader.py:49-71) e o token do Telegram nunca é logado.
  - AC: `git grep` no repo não encontra token/chat ID; logs de uma execução com falha não contêm valores de cookies nem o token do Telegram.
- RNF-02: O download de teste consome no máximo ~10 MB de tráfego do plano DataImpulse por execução (4 checks/dia ≈ 30 MB/dia), usando um vídeo curto conhecido.
  - AC: Uma execução do watchdog com o vídeo de teste baixa ≤ 10 MB (verificável no painel do proxy por janela de 6h).
- RNF-03: A lógica de classificação (RF-02) é coberta por testes pytest que passam na suíte existente (`pytest`, gate 2 do `ralph.sh`), seguindo as convenções do repo (pytest-asyncio, `unittest.mock`).
  - AC: `pytest` executa a suíte incluindo os testes de classificação com resultado 100% verde.

## FLEXIBLE (Implementation Suggestions)
- Script standalone em `scripts/cookie_watchdog.py` que **importa os módulos de `app/`** (`download_audio` ou o builder de comando) em vez de duplicar a montagem do comando — garante por construção que a configuração é idêntica à do app (fonte: `docs/agents/architecture.md`, flags condicionais em `app/downloader.py:79-113`).
- Classificador como função pura `classificar_erro(stderr: str) -> str` isolada do I/O — trivialmente testável com strings de stderr mockadas em `tests/test_cookie_watchdog.py`, seguindo o padrão `unittest.mock` do repo.
- Reusar `_cookies_tem_login` (`app/downloader.py:24-31`) para enriquecer o diagnóstico de bot-check/cookie (sessão sem `SID`/`LOGIN_INFO`/`SAPISID`) e `sanitize_log_text` para todo log.
- Envio Telegram via `urllib.request` (stdlib) ou `httpx` (já presente nos requirements para testes) — sem dependência nova.
- Cron file com lock (`flock`) + log em `/var/log/baixa-cookie-watchdog.log`, espelhando o padrão documentado no evidence do `baixa-ytdlp-update`.
- Escolha do vídeo de teste: vídeo oficial curto e estável (ex.: um vídeo do canal YouTube/Creators com <60s), definido no deploy via `BAIXA_WATCHDOG_TEST_URL`.
- Passo a passo por categoria alinhado ao playbook `procedures/checklist-download-baixa-music.md` (memória ai-memory do projeto).
- Documentação: nova seção no `README.md` (que já está parcialmente stale) ou doc dedicada em `docs/`.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | Download de teste a cada 6h com flags idênticas ao app (proxy + cookies) | Sim |
| RF-02 | Classificação determinística do stderr em 4 categorias | Sim |
| RF-03 | Notificação Telegram com categoria + diagnóstico + passo a passo por categoria | Sim |
| RF-04 | Silêncio total (zero chamadas Telegram) quando o teste passa | Sim |
| RF-05 | Script versionado em `scripts/` com bit executável | Sim |
| RF-06 | Cron `/etc/cron.d/` a cada 6h instalado pelo deploy | Sim |
| RF-07 | Documentação com passo a passo por categoria + env vars + instalação | Sim |
| CT-01 | Contrato sendMessage do Telegram definido | Sim |
| CT-02 | Env vars novas e reutilizadas definidas sem segredo no repo | Sim |
| CT-03 | Artefato cron `0 */6 * * *` modo 0644 | Sim |
| RNF-01 | Segredos só via env; logs sanitizados | Sim |
| RNF-02 | ≤ 10 MB de tráfego por check | Sim |
| RNF-03 | Testes de classificação verdes no `pytest` | Sim |
