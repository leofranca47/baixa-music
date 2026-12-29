# Implementation Plan

## Request Summary
- Objective: Diagnosticar por que o download só passa com cookies (proxy sozinho não basta) e fazer conteúdo geral funcionar **proxy-only** como padrão de produção; música de gravadora mantém cookies como fallback documentado (bloqueio DRM upstream, issue yt-dlp #12563). Sucesso parcial declarado (Q-01).
- Scope: **In** — diagnóstico com evidência na VPS (reprodução, verificação de IP/país/rotação, versões), 3 tentativas de correção frescas e datadas na ordem fixa (sticky+BR via URL do proxy → player clients via env → PO token verificado), env `BAIXA_PLAYER_CLIENTS` no cmd builder, texto informativo de cookies na SPA, flip de padrão no deploy + reconfiguração do watchdog (Q-05), docs (README + cookies-watchdog), testes novos + regressão. **Out** — reintrodução de upload de cookies (UI/rota), login Google na tela, anúncios, expor segredos, mudanças no watchdog além de config, refatorações não relacionadas.
- Tier: complete
- Architecture references: `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md` (atuais em 1a6bccf)
- Contracts: CT-01 (superfície HTTP inalterada) e CT-02 (contrato de env) são **internos** — nenhum artefato OpenAPI/gRPC/AsyncAPI emitido; cobertura via testes (T05, T13).
- Evidência prévia de 2026-12-29 (description.md) = **background apenas**; toda tentativa ganha artefato fresco e datado (Q-02).

## AS IS — Componentes impactados

```mermaid
flowchart LR
  SPA["app/static/index.html"] -->|"POST /api/convert"| Conv["convert_video (app/main.py:124)"]
  Conv -->|"asyncio background"| DL["download_audio (app/downloader.py:73)"]
  DL --> Build["cmd builder fixo (downloader.py:79-115)"]
  Build -->|"arquivo existe"| Cookies["--cookies condicional (downloader.py:103-108)"]
  Build -->|"BAIXA_PROXY_URL setada"| Proxy["--proxy condicional (downloader.py:111-113)"]
  Build -->|"sempre"| XA["extractor-args fixo player_client=tv,android,web;fetch_pot=always (downloader.py:90)"]
  XA --> YTDLP["subprocesso yt-dlp + ffmpeg shell=False (downloader.py:118-122)"]
  YTDLP -->|"fetch_pot=always"| POT["PO token provider bgutil 127.0.0.1:4416"]
  Cron["cron watchdog 4x/dia (scripts/cookie_watchdog.py)"] -->|"reusa download_audio"| DL
  YTDLP -.->|"stderr sanitizado"| Sanit["sanitize_log_text (downloader.py:49-71)"]
```

Legenda PT-BR: fluxo atual de download — comando yt-dlp com `--extractor-args` imutável em código (`downloader.py:90`), cookies e proxy estritamente condicionais por env, watchdog reusando `download_audio` (todo teste do watchdog herda a mesma config). Todos os nós verificados no código em 1a6bccf.

## TO BE — Componentes propostos

```mermaid
flowchart LR
  SPA2["app/static/index.html (alterado) — T10, UI-01"] -->|"POST /api/convert inalterado CT-01"| Conv2["convert_video (inalterado)"]
  Conv2 -->|"asyncio background"| DL2["download_audio (alterado) — T05, RF-06"]
  DL2 --> Build2["cmd builder com player clients configuraveis (alterado) — T05"]
  Build2 -->|"ultimo recurso opcional"| Cookies2["--cookies via env (inalterado) — RF-10"]
  Build2 --> Proxy2["--proxy BAIXA_PROXY_URL integral no deploy (sem codigo novo) — T04 e T09, RF-05"]
  Build2 --> XA2["player_client=BAIXA_PLAYER_CLIENTS ou default tv,android,web com fetch_pot=always — T05, RF-06"]
  XA2 --> YTDLP2["subprocesso yt-dlp + ffmpeg"]
  YTDLP2 --> POT2["PO token provider bgutil verificado e documentado (sem codigo) — T07, RF-07"]
  Cron2["cron watchdog reconfigurado via env (deploy) — T09, Q-05"] -->|"reusa download_audio"| DL2
  Ev["evidence/ artefatos datados por tentativa (novo) — T01 T02 T03 T04 T06 T07 T08 T12"]
  Docs["README.md e docs/cookies-watchdog.md (alterados) — T11"]
```

Legenda PT-BR: nós novos/alterados por task — T05 altera `download_audio`/cmd builder (`BAIXA_PLAYER_CLIENTS`, default preservado); T10 altera a SPA (texto informativo); T04/T09 operam o padrão de URL do proxy e o flip de padrão **no deploy** (sem código de composição, Q-04); T07 verifica/documenta o PO token (sem código, Q-03); T09 reconfigura o watchdog por env (Q-05); T11 atualiza docs; T01–T04/T06–T08/T12 produzem os artefatos de evidência em `evidence/`.

## Tasks

### T01 — Reprodução proxy-only com stderr exato na VPS
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/01-reproducao-proxy-only.md` (novo)
- **Change**: Na VPS (root@2.24.101.80, `/opt/projects/baixa-music`), executar download de teste SEM cookies (apenas `BAIXA_PROXY_URL` ativa) para conteúdo geral e música de gravadora, reproduzindo o erro exato do yt-dlp; registrar stderr completo **sanitizado** (sem senha/sessão do proxy, sem valores de cookie — padrão `sanitize_log_text`) no artefato datado. Deve preceder qualquer commit de correção (RF-01).
- **Covers**: RF-01, RNF-01, RNF-04
- **Tests**: revisão manual do artefato — stderr completo presente, zero segredos, data anterior ao primeiro commit de correção
- **Risk**: Medium — opera em produção; stderr bruto pode conter segredos se não sanitizado
- **Dependencies**: none

### T02 — Verificação do proxy: IP de saída, país, rotação
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/02-verificacao-proxy.md` (novo)
- **Change**: Confirmar que o proxy está realmente em uso: IP de saída via proxy, país desse IP, e se o IP muda entre as requisições do mesmo download (sticky vs rotativo). Sem código — comandos de verificação na VPS com saída sanitizada.
- **Covers**: RF-02, RNF-01, RNF-04
- **Tests**: revisão manual — artefato registra IP de saída, país e observação de variação dentro de um único download
- **Risk**: Low
- **Dependencies**: T01

### T03 — Versões yt-dlp/ffmpeg/Node + atualização se atrasado
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/03-versoes.md` (novo)
- **Change**: Registrar as versões de yt-dlp, ffmpeg e Node.js da VPS; comparar o yt-dlp com a última estável do PyPI; se atrasado, atualizar no `.venv` e **repetir o teste proxy-only** do T01 com evidência do re-teste (RF-03).
- **Covers**: RF-03, RNF-04
- **Tests**: revisão manual — artefato com as 3 versões; re-teste evidenciado se o yt-dlp estava atrasado
- **Risk**: Medium — atualizar yt-dlp muda comportamento de produção (mitigação: cron semanal já atualiza; rollback via `pip install yt-dlp==<versão anterior>`)
- **Dependencies**: T01

### T04 — Tentativa 1: sticky + país Brasil embutidos na BAIXA_PROXY_URL (deploy, sem código)
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/04-sticky-br.md` (novo); config de deploy VPS (`BAIXA_PROXY_URL` no drop-in systemd `proxy.conf`)
- **Change**: Tentativa 1 da ordem fixa (RF-04): reconfigurar `BAIXA_PROXY_URL` **no deploy** embutindo sessão fixa + país Brasil no login (padrão `LOGIN__cr.br;sessid.<id>:SENHA@gw.dataimpulse.com:823`), **sem código de composição** (Q-04 — o comando continua recebendo a URL integral e verbatim); testar fresco (Q-02) conteúdo geral + música de gravadora sem cookies; registrar config testada + resultado exato.
- **Covers**: RF-04 (tentativa 1), RF-05 (padrão em prática), RNF-01, RNF-04
- **Tests**: revisão manual — evidência datada identifica a config testada e o erro/sucesso exato
- **Risk**: Medium — proxy de produção reconfigurado; rollback = valor anterior da `BAIXA_PROXY_URL` + restart
- **Dependencies**: T01, T02, T03

### T05 — Env BAIXA_PLAYER_CLIENTS no cmd builder + testes de seleção
- **Files**: `app/downloader.py`, `tests/test_downloader.py`
- **Change**: No cmd builder de `download_audio` (`downloader.py:79-115`), ler `BAIXA_PLAYER_CLIENTS` do ambiente; se definida, o `--extractor-args` usa `player_client=<valor configurado>` mantendo `fetch_pot=always` concatenado; se ausente, o default atual `player_client=tv,android,web` permanece idêntico (`downloader.py:90`). Seguir o padrão env-check + `cmd += [flag]` (`docs/agents/domain_rules.md:57-65`) — sem camadas novas. `--proxy` e cookies permanecem como estão; nenhuma outra flag muda.
- **Covers**: RF-06, CT-02(a), RNF-02
- **Tests**: `tests/test_downloader.py` — 2 testes novos (padrão dos existentes em `test_downloader.py:244-299`): (1) com `BAIXA_PLAYER_CLIENTS=web_safari,mweb`, o comando contém `player_client=web_safari,mweb`; (2) sem a env, o comando contém `player_client=tv,android,web` (default preservado)
- **Risk**: Medium — caminho quente do cmd builder; mitigação: default inalterado sem env + testes de seleção
- **Dependencies**: T03 (diagnóstico completo antes de mudanças de código para as tentativas)

### T06 — Tentativa 2: player clients alternativos via env (fresca)
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/05-player-clients.md` (novo); env `BAIXA_PLAYER_CLIENTS` na VPS por tentativa
- **Change**: Tentativa 2 da ordem fixa (RF-04): com o código do T05 deployado na VPS, testar conjuntos alternativos de player clients via `BAIXA_PLAYER_CLIENTS` — um conjunto por vez, escolhidos frescos na data (Q-02: clientes prévios como `web_safari`/`mweb`/`android_vr` são background apenas), mantendo o proxy; registrar config testada + resultado exato por run, sem combinar correções não avaliadas individualmente.
- **Covers**: RF-04 (tentativa 2), RF-06 (validação em ambiente real), RNF-01, RNF-04
- **Tests**: revisão manual — evidência datada por conjunto testado, ordem cronológica compatível com a ordem fixa
- **Risk**: Low — env opt-in, reversível (`unset` + restart)
- **Dependencies**: T04, T05

### T07 — Tentativa 3: PO token provider verificado + evidência (sem código)
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/06-po-token.md` (novo)
- **Change**: Tentativa 3 da ordem fixa (RF-04/RF-07): verificar o provider bgutil em execução na VPS (porta `127.0.0.1:4416`, versão do container), atualizar se atrasado conforme doc oficial do plugin, referenciar a doc no artefato; rodar teste proxy-only com o provider ativo e registrar resultado. **Sem mudança de código** — `fetch_pot=always` permanece forçado incondicionalmente (`downloader.py:87-90`, Q-03) e nenhuma env var de PO token é introduzida.
- **Covers**: RF-07, RF-04 (tentativa 3), RNF-01, RNF-04
- **Tests**: revisão manual — evidência do provider respondendo (porta/versão) + resultado proxy-only com provider ativo
- **Risk**: Low
- **Dependencies**: T06

### T08 — Relatório final: resultado por tentativa + decisão do watchdog
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/relatorio-final.md` (novo)
- **Change**: Consolidar o resultado de cada tentativa (T04, T06, T07) com seu erro/sucesso exato; declarar o caso parcial esperado (Q-01) — conteúdo geral = proxy-only (RF-08), música de gravadora = bloqueio DRM (issue yt-dlp #12563) com cookies como fallback documentado (RF-09); registrar como item explícito a decisão do watchdog (Q-05: `BAIXA_WATCHDOG_TEST_URL` → conteúdo geral + env próprio no `watchdog.env`, sem depender do cookies.txt do app).
- **Covers**: RF-08, RF-09
- **Tests**: revisão manual — relatório lista cada tentativa com erro exato, a limitação DRM referenciada e a decisão do watchdog
- **Risk**: Low
- **Dependencies**: T04, T06, T07

### T09 — Deploy: proxy-only padrão para conteúdo geral + watchdog reconfigurado
- **Files**: deploy VPS (envs do drop-in systemd `proxy.conf` + `watchdog.env`); evidência em `.spec/features/download-so-com-proxy-sem-cookie/evidence/07-validacao-final.md` (novo, parcial)
- **Change**: Aplicar a configuração vencedora na VPS: cookies fora do caminho padrão (deploy sem `BAIXA_COOKIES_FILE` apontando no fluxo padrão — permanece fallback opcional documentado de servidor), proxy-only como padrão para conteúdo geral; reconfigurar o watchdog: `BAIXA_WATCHDOG_TEST_URL` → conteúdo geral e `watchdog.env` com env próprio (token/chat/URL) sem depender do cookies.txt do app; reiniciar uvicorn (**1 worker** — task store em memória). **Sem mudança de código** — `cookie_watchdog.py` já lê `BAIXA_WATCHDOG_TEST_URL` do env (`cookie_watchdog.py:231`) e o cron já carrega `watchdog.env`.
- **Covers**: RF-08, RF-10 (cookies fora do caminho padrão), Q-05
- **Tests**: revisão manual + evidência da config aplicada; ciclo do watchdog observado sem alerta de cookie morto
- **Risk**: High — flip de padrão em produção + reconfiguração do watchdog; rollback = restaurar envs anteriores + restart uvicorn
- **Dependencies**: T08

### T10 — UI: texto informativo de cookies (sem formulário)
- **Files**: `app/static/index.html`, `tests/test_api.py`
- **Change**: Adicionar texto informativo pt-BR na SPA sobre cookies como último recurso opcional de servidor, incluindo o aviso para usar conta Google separada, nunca a principal — **apenas texto**, sem formulário, campo de entrada, upload ou endpoint (UI-01, RF-10).
- **Covers**: UI-01, RF-10
- **Tests**: `tests/test_api.py` — teste novo: `GET /` retorna página contendo o texto informativo (aviso de conta separada) e sem elemento de upload/input de cookies
- **Risk**: Low
- **Dependencies**: none (agendada na Fase 4)

### T11 — Docs: README (env vars, padrão de URL do proxy, cookies fallback) + cookies-watchdog
- **Files**: `README.md`, `docs/cookies-watchdog.md`
- **Change**: README — documentar `BAIXA_PLAYER_CLIENTS` (nome, efeito, default `tv,android,web`), o padrão de URL do `BAIXA_PROXY_URL` (sessão fixa + país embutidos no login, ex. `LOGIN__cr.<país>;sessid-<id>:SENHA@gw.dataimpulse.com:823` — composição é no deploy, não em código), e cookies como fallback opcional de servidor; corrigir a linha stale :47 (cita `POST /api/cookies` removido). `docs/cookies-watchdog.md` — nova configuração do watchdog (URL de teste → conteúdo geral, env próprio no `watchdog.env`, papel dos cookies como fallback).
- **Covers**: RF-05, RF-08, RF-09, CT-02
- **Tests**: revisão manual de docs (nenhum teste automatizado — tarefa documental)
- **Risk**: Low
- **Dependencies**: T08

### T12 — Validação final pela interface do site em produção
- **Files**: `.spec/features/download-so-com-proxy-sem-cookie/evidence/07-validacao-final.md` (completo)
- **Change**: Validar pela interface do site (não só CLI — RNF-03): (a) download completo de conteúdo geral SEM cookies com a configuração vencedora; (b) busca por termo retornando resultados na tela; (c) conversão iniciada por URL colada; (d) música de gravadora conforme o fallback documentado. Registrar passos e resultados no artefato.
- **Covers**: RF-08, RF-11, RNF-03
- **Tests**: manual via interface em produção — evidência dos 4 fluxos no artefato
- **Risk**: Low
- **Dependencies**: T09, T10

### T13 — Suíte pytest 100% + guard test mantido
- **Files**: `tests/` (execução; nenhum arquivo novo além dos criados em T05/T10)
- **Change**: Rodar a suíte completa (71 testes atuais + novos de T05/T10); confirmar que o guard `test_upload_cookies_route_removed_returns_404` (`tests/test_api.py:671`) passa e que nenhum endpoint novo foi criado (CT-01); registrar o resultado (contagem final) no relatório/entregável.
- **Covers**: RNF-02, RF-10, CT-01, CT-02
- **Tests**: `.venv/bin/pytest` — suíte 100% verde
- **Risk**: Low
- **Dependencies**: T05, T10

## Execution Phases
| Phase | Tasks | Parallel-safe? |
|-------|-------|----------------|
| 1 — Diagnóstico na VPS (evidência antes de qualquer correção) | T01, T02, T03 | Parcial — T01 primeiro (RF-01); T02 ∥ T03 após T01 |
| 2 — Tentativas de correção (uma por vez, ordem fixa RF-04) | T04, T05, T06, T07 | Parcial — T04 ∥ T05 (superfícies distintas: deploy vs código); T06 após T04+T05; T07 após T06 |
| 3 — Decisão + deploy da configuração vencedora | T08, T09 | Não — T08 decide, T09 aplica |
| 4 — UI e documentação | T10, T11 | Sim — arquivos distintos |
| 5 — Validação final | T12, T13 | Sim — validações independentes |

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| Segredo (senha/sessão do proxy, valores de cookie) vaza em artefato de evidência | Alto — commit + log | Saída sempre sanitizada (padrão `sanitize_log_text`); revisão manual de cada artefato antes do commit (RNF-01) | Remover artefato do commit + girar a credencial exposta |
| Flip de padrão em produção (T09) derruba downloads que dependiam de cookies | Alto — produção inteira | Config vencedora validada via interface antes (T12); passos de deploy documentados (T08/T11) | Restaurar `BAIXA_COOKIES_FILE`/envs anteriores + restart uvicorn (1 worker) |
| Ondas de DRM tornam tentativa fresca não reprodutível entre runs (Q-02) | Médio — conclusão do relatório | Artefatos datados por tentativa; re-run datado se a onda mudar; limitação documentada (RF-09, issue #12563) | Nova tentativa datada no `evidence/` |
| Mudança no cmd builder quebra o default sem env (T05) | Médio — todos os downloads | Default idêntico sem `BAIXA_PLAYER_CLIENTS` + 2 testes de seleção (RF-06 AC) | Reverter o commit do T05 |
| Watchdog dispara alertas 4x/dia de cookie morto após o flip | Médio — spam no Telegram | T09 reconfigura `BAIXA_WATCHDOG_TEST_URL` → conteúdo geral + env próprio no `watchdog.env` (Q-05) | Restaurar `watchdog.env` anterior |

## Open Questions
- Nenhuma bloqueante — Q-01 a Q-05 foram resolvidas no SPEC v1.1. Nota operacional (não bloqueante): o conjunto exato de player clients do T06 é decidido na data da tentativa (ondas de DRM), não é requisito fixo — os candidatos prévios (`web_safari`, `mweb`, `android,web`, `android_vr`) são background apenas (Q-02).

## Assumptions
- Acesso VPS `root@2.24.101.80`, deploy em `/opt/projects/baixa-music`, drop-in systemd `proxy.conf` com `BAIXA_PROXY_URL` embutida — [UNVERIFIED no repo — configuração de deploy fora do controle de versão; contexto fornecido pelo router/description].
- Reconfiguração do watchdog é deploy-only, sem código: `cookie_watchdog.py:231` já lê `BAIXA_WATCHDOG_TEST_URL` do env e o cron já carrega `watchdog.env` (verificado em `AGENTS.md` + `docs/agents/architecture.md`).
- Cron semanal de atualização do yt-dlp (domingo 04:00) já existe na VPS — [UNVERIFIED no repo; fonte: `.handoff/description.md`].
- yt-dlp 2026.12.12 era a última do PyPI em 2026-12-29 — [UNVERIFIED; T03 re-verifica na data].
- Padrão real da URL do proxy na VPS hoje: `LOGIN__cr.us;sessid.baixa001:SENHA@gw.dataimpulse.com:823` (fonte: clarifier-answers Q-04) — [UNVERIFIED no repo; segredo nunca deve aparecer em artefato].
