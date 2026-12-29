# Phases: automatizar-troca-cookies

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/automatizar-troca-cookies/PHASES.md`.

## Phase 1: Watchdog, classificação, Telegram e testes (repo)

Antes de implementar, leia:
1. `.spec/features/automatizar-troca-cookies/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/automatizar-troca-cookies/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Script watchdog executável com download de teste (reuso de `download_audio`)
      Arquivos: `scripts/cookie_watchdog.py`
      Mudança: criar script standalone com shebang e bit executável; `main()` lê `BAIXA_WATCHDOG_TEST_URL` (obrigatória; ausente → log de erro e exit 2) e executa `asyncio.run(download_audio(test_url, "mp3", "watchdog"))` importando de `app.downloader`. Sucesso: `cleanup_task_files` e exit 0 sem notificação. Falha: stderr bruto via `e.stderr` para classificação; todo log passa por `sanitize_log_text`; token Telegram nunca logado. Flag `--url` opcional sobrescreve a env.
      Cobre: RF-01, RF-04, RF-05, CT-02, RNF-01
      Acceptance criteria: com `BAIXA_PROXY_URL` + cookies existente no ambiente, o comando yt-dlp executado é idêntico ao que `download_audio` geraria para a mesma URL (reuso direto); em sucesso não há chamada HTTP alguma e exit 0; `test -x scripts/cookie_watchdog.py` passa.
      Testes: `tests/test_cookie_watchdog.py` — com `download_audio` mockada retornando sucesso, watchdog encerra exit 0, chama `cleanup_task_files` e realiza zero chamadas HTTP.
- [ ] T02 — Classificador puro `classificar_erro(stderr) -> str`
      Arquivos: `scripts/cookie_watchdog.py`
      Mudança: função pura sem I/O retornando exatamente uma de 4 categorias: "cookie invalidado" ("no longer valid"/"rotated"), "DRM experiment" ("drm protected"/"format is not available"), "bot-check" ("Sign in to confirm"), "outro erro" (nenhum padrão). Prioridade determinística avaliada em ordem: cookie → DRM → bot-check → outro erro (primeiro match vence, documentado em docstring).
      Cobre: RF-02
      Acceptance criteria: para cada padrão da SPEC a função retorna exclusivamente a categoria correspondente; stderr sem nenhum padrão retorna "outro erro"; sobreposição retorna sempre a mesma categoria (ordem documentada).
      Testes: `tests/test_cookie_watchdog.py` — um caso por categoria + sobreposição ("no longer valid" + "Sign in to confirm" → "cookie invalidado") + erro de rede → "outro erro".
- [ ] T03 — Notificação Telegram com passo a passo por categoria
      Arquivos: `scripts/cookie_watchdog.py`
      Mudança: `enviar_notificacao_telegram(categoria, stderr_sanitizado)` via `httpx`: `POST https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage` com payload `{"chat_id": TELEGRAM_CHAT_ID, "text": ...}`. Texto = categoria + diagnóstico + passo a passo distinto por categoria (cookie → exportar cookies frescos; DRM → aguardar/atualizar yt-dlp; bot-check → verificar sessão logada via `_cookies_tem_login`; outro → stderr sanitizado + inspecionar log). Segredos só via env. Flag CLI `--enviar-teste` envia mensagem fixa de validação. Falha de envio: log sanitizado + exit 1.
      Cobre: RF-03, CT-01, CT-02, RNF-01
      Acceptance criteria: para cada uma das 4 categorias a mensagem enviada contém a categoria em texto legível e o passo a passo correspondente; mensagens de categorias distintas são distintas; nenhum teste realiza rede real (HTTP mockado); logs não contêm token/chat ID.
      Testes: `tests/test_cookie_watchdog.py` — HTTP mockado, asserção de conteúdo da mensagem por categoria.
- [ ] T04 — Suíte de testes do watchdog
      Arquivos: `tests/test_cookie_watchdog.py`
      Mudança: criar suíte seguindo as convenções do repo (pytest-asyncio `asyncio_mode=auto`, `unittest.mock`): classificação (6+ casos com sobreposição e prioridade), sucesso silencioso (zero chamadas HTTP), notificação mockada por categoria, `--enviar-teste`, env ausente → exit 2. Import via `from scripts.cookie_watchdog import ...`.
      Cobre: RF-02, RF-03, RF-04, RNF-03
      Acceptance criteria: `pytest` executa a suíte completa (51 testes existentes + novos) com resultado 100% verde — gate 2 do `ralph.sh`.
      Testes: self — `pytest` verde com suíte completa.

## Phase 2: Artefato cron e documentação (repo)

Antes de implementar, leia:
1. `.spec/features/automatizar-troca-cookies/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/automatizar-troca-cookies/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T05 — Artefato cron versionado
      Arquivos: `scripts/baixa-cookie-watchdog.cron`, `.gitignore`
      Mudança: criar modelo do arquivo cron espelhando o padrão de `/etc/cron.d/baixa-ytdlp-update` (evidence `atualizacao-ytdlp.md:128`): cabeçalho SHELL/PATH, expressão `0 */6 * * *`, usuário root, wrapper `cd /opt/projects/baixa-music && set -a && . ./watchdog.env && set +a && flock -n /var/lock/baixa-cookie-watchdog.lock .venv/bin/python scripts/cookie_watchdog.py >> /var/log/baixa-cookie-watchdog.log 2>&1`. Adicionar `watchdog.env` ao `.gitignore` (segredos ficam só na VPS, modo 0600).
      Cobre: RF-06, CT-03, RNF-01
      Acceptance criteria: o artefato versionado contém a expressão `0 */6 * * *` (4 execuções/dia em intervalos de 6h) apontando para o script do watchdog; `git ls-files scripts/` lista script e artefato cron; `grep watchdog.env .gitignore` encontra a entrada.
      Testes: none — artefato de infra; validação estrutural no smoke (T08).
- [ ] T06 — Documentação: env vars, categorias com passo a passo e instalação
      Arquivos: `docs/cookies-watchdog.md`, `README.md`
      Mudança: doc dedicada com: criação do bot via @BotFather e obtenção do chat ID; todas as env vars do CT-02 (novas e reutilizadas); as 4 categorias com critério de detecção e passo a passo; procedimento de instalação do cron (copiar artefato, criar `watchdog.env` 0600, chmod 0644) que um operador novo consiga seguir sozinho; orçamento de tráfego ~30 MB/dia. Apontamento breve no `README.md`.
      Cobre: RF-07, CT-02, RNF-02
      Acceptance criteria: a doc descreve as 4 categorias com seu passo a passo e lista todas as env vars do CT-02; o procedimento de instalação é autossuficiente (um operador novo instala seguindo apenas a doc).
      Testes: none — verificação por leitura contra o checklist RF-07.

## Phase 3: Deploy e smoke na VPS

Antes de implementar, leia:
1. `.spec/features/automatizar-troca-cookies/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/automatizar-troca-cookies/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T07 — Deploy na VPS baixa-vps
      Arquivos: nenhum arquivo do repo (operação na VPS `root@2.24.101.80`, app em `/opt/projects/baixa-music`)
      Mudança: sincronizar o repo na VPS (script executável); criar `/opt/projects/baixa-music/watchdog.env` (0600) com `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `BAIXA_WATCHDOG_TEST_URL` (vídeo oficial <60s), `BAIXA_PROXY_URL` (mesma do drop-in systemd do app) e `BAIXA_COOKIES_FILE=/opt/projects/baixa-music/cookies.txt`; instalar `cp scripts/baixa-cookie-watchdog.cron /etc/cron.d/baixa-cookie-watchdog && chmod 0644`; confirmar `cron` ativo.
      Cobre: RF-06, CT-02, CT-03, RNF-01
      Acceptance criteria: existe `/etc/cron.d/baixa-cookie-watchdog` (modo 0644, expressão `0 */6 * * *`, comando apontando para o script do watchdog na VPS); `watchdog.env` existe com modo 0600 e fora do repo; nenhum segredo em arquivo versionado.
      Testes: smoke T08.
- [ ] T08 — Smoke test na VPS
      Arquivos: nenhum arquivo do repo (operação na VPS)
      Mudança: validação end-to-end: (1) execução manual forçada com env carregado — download passa, zero envio Telegram, log registra resultado; (2) `scripts/cookie_watchdog.py --enviar-teste` entrega mensagem no chat do operador; (3) log sem token/chat ID/valores de cookies; (4) conferir disparo da janela cron seguinte respeitando intervalo de 6h; (5) tráfego ≤ 10 MB por execução no painel DataImpulse na janela.
      Cobre: RF-01, RF-02, RF-03, RF-04, RF-06, RNF-01, RNF-02
      Acceptance criteria: caminho sucesso silencioso confirmado no log; mensagem de teste entregue no Telegram; log livre de segredos; tráfego da janela dentro do orçamento RNF-02.
      Testes: none — execução manual documentada com critérios verificáveis.
