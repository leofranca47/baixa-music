# SPEC: download-so-com-proxy-sem-cookie

## Metadata
- Source: developer description via /plan
- Service: baixa-youtube (FastAPI + yt-dlp + ffmpeg; deploy VPS `/opt/projects/baixa-music`, https://baixa.lgfsoft.com.br/)
- Tier: complete
- Version: 1.1
- Architecture references: `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md`
- Clarifier answers: `.spec/features/download-so-com-proxy-sem-cookie/.handoff/clarifier-answers.md` (Q-01 a Q-05 aplicadas 2026-12-29 — ver notas `[RESOLVED 2026-12-29]` nos RFs/CTs/RNFs)

## Context
O proxy residencial DataImpulse já está contratado e configurado na VPS via `BAIXA_PROXY_URL` (→ `--proxy`, `app/downloader.py:111-113`), mas o download só passa com o arquivo de cookies (`--cookies` condicional, `app/downloader.py:103-108`). Objetivo: diagnosticar por que o proxy sozinho não basta e fazer o download funcionar **sem cookies (proxy-only)**; cookies ficam como último recurso opcional (config de servidor + texto informativo na tela).

Evidência prévia coletada em 2026-12-29 (ponto de partida do diagnóstico, registrado em `.handoff/description.md`): proxy US sticky passa para conteúdo geral sem cookies (Rick Astley 6,4 MB; Big Buck Bunny 18 MB, via interface em produção); música de gravadora (Sony Music BR) falha com "This video is DRM protected" / "Requested format is not available" — experimento DRM do YouTube rastreado na issue yt-dlp #12563 (oscila por ondas); pool BR e FR sem cookies deram bot-check, pool US era o limpo; clientes `web_safari`/`mweb` (bot-check), `android,web` (formato) e `android_vr` (403 sem GVS PO token) já testados sem sucesso para DRM às ~16:45; PO token provider bgutil já instalado (Docker em 127.0.0.1:4416, `fetch_pot=always` já forçado em `app/downloader.py:87-90`); yt-dlp 2026.12.12 era a última do PyPI; cron de atualização semanal do yt-dlp e watchdog de cookies (4x/dia, Telegram) já operacionais.

[RESOLVED 2026-12-29 — Q-01] Critério de sucesso declarado explicitamente: SUCESSO PARCIAL — conteúdo geral passa a proxy-only como padrão de produção (RF-08); música de gravadora mantém cookies como fallback documentado por causa do bloqueio DRM upstream (issue yt-dlp #12563, RF-09).

[RESOLVED 2026-12-29 — Q-02] A evidência prévia de 2026-12-29 acima vale como contexto/background apenas: cada uma das 3 correções ganha tentativa fresca com artefato datado no evidence dir (ondas de DRM podem mudar resultados entre runs); RF-02 (IP/país/rotação) nunca teve evidência prévia — fresh sempre.

Regras de arquitetura que governam esta feature (fontes: `docs/agents/domain_rules.md`, `docs/agents/architecture.md`, `AGENTS.md`):
- Flags condicionais do cmd yt-dlp seguem o padrão env-check + `cmd += [flag]` (`docs/agents/domain_rules.md:57-65`) — estender `download_audio` sem introduzir camadas novas.
- Cookies via env **sem fluxo de upload HTTP** — rota `POST /api/cookies` removida e travada por guard test `test_upload_cookies_route_removed_returns_404` (`tests/test_api.py:671`; `docs/agents/domain_rules.md:54-55`). Esta feature **não** reintroduz upload: cookies permanecem config de servidor.
- Segredos nunca em log: `sanitize_log_text` mascara caminhos/valores de cookies (`app/downloader.py:49-71`); o mesmo princípio se aplica à senha do proxy.
- Stderr técnico nunca vai para a resposta HTTP — cliente recebe mensagem fixa pt-BR (`docs/agents/domain_rules.md:18-19`).
- Suíte atual: 71 testes (`tests/`); toda mudança passa por `pytest`.

## AS IS — Estado atual

```mermaid
flowchart LR
  SPA["SPA index.html"] -->|"POST /api/convert"| Conv["convert_video (app/main.py:124)"]
  Conv -->|"asyncio background"| DL["download_audio (app/downloader.py:73)"]
  DL --> Build["cmd builder fixo (downloader.py:79-115)"]
  Build -->|"se arquivo existe"| Cookies["--cookies via BAIXA_COOKIES_FILE (downloader.py:103-108)"]
  Build -->|"se BAIXA_PROXY_URL setada"| Proxy["--proxy (downloader.py:111-113)"]
  Build -->|"sempre"| XA["--extractor-args fixo player_client=tv,android,web;fetch_pot=always (downloader.py:90)"]
  XA --> YTDLP["subprocesso yt-dlp + ffmpeg"]
  YTDLP -->|"fetch_pot=always"| POT["PO token provider bgutil 127.0.0.1:4416"]
  Cron["cron watchdog 4x/dia (scripts/cookie_watchdog.py)"] -->|"reusa download_audio"| DL
```

Fluxo atual do slice de download: o comando yt-dlp é montado com flags fixas (`extractor-args` imutável em código), cookies e proxy estritamente condicionais por env, e o watchdog de cookies reusa `download_audio` — ou seja, todo teste do watchdog herda a mesma configuração. O proxy US sticky atual passa para conteúdo geral sem cookies, mas música de gravadora falha por DRM (issue yt-dlp #12563).

## TO BE — Estado proposto

```mermaid
flowchart LR
  SPA2["SPA index.html (alterado) - UI-01"] -->|"POST /api/convert"| Conv2["convert_video (inalterado)"]
  Conv2 -->|"asyncio background"| DL2["download_audio (alterado) - RF-06"]
  DL2 --> Build2["cmd builder configuravel (alterado) - RF-06"]
  Build2 -->|"ultimo recurso opcional"| Cookies2["--cookies via env (inalterado) - RF-10"]
  Build2 --> NEW_ProxyComp["padrao de URL do proxy com sessao+pais embutidos no deploy, docs (sem codigo novo) - RF-05"]
  Build2 --> NEW_PlayerClient["player clients selecionaveis via env (novo) - RF-06"]
  Build2 --> NEW_POTConfig["verificacao e documentacao do PO token provider (novo) - RF-07"]
  NEW_ProxyComp -->|"--proxy"| YTDLP2["subprocesso yt-dlp + ffmpeg"]
  NEW_PlayerClient --> YTDLP2
  NEW_POTConfig --> YTDLP2
  NEW_Evidence["evidence/ por tentativa (novo) - RF-01, RF-02, RF-04"]
  SPA2 -.->|"texto informativo cookies, sem formulario - UI-01, RF-10"| Cookies2
```

Nós novos/alterados realizam: RF-05 (documentação do padrão de URL do proxy com sessão fixa + país embutidos no deploy — sem código de composição), RF-06 (seleção de player clients via env, mantendo proxy), RF-07 (PO token provider verificado/atualizado/documentado — sem mudança de código), RF-10/UI-01 (cookies como último recurso opcional — só texto informativo na tela, sem upload), RF-01/RF-02/RF-04 (evidência fresca e datada registrada por tentativa antes e durante cada correção). `convert_video`, os endpoints e o guard test `tests/test_api.py:671` permanecem inalterados (CT-01).

## Scope
- **In**: diagnóstico proxy-only com evidência na VPS (reprodução do erro, verificação de IP/país/rotação do proxy, versões yt-dlp/ffmpeg/Node + atualização se atrasado); tentativas de correção uma de cada vez na ordem fixa (sticky+BR no proxy → player clients alternativos → PO token); configuração padrão + documentação (README/env) — sucesso parcial declarado: conteúdo geral = proxy-only como padrão, música de gravadora = cookies como fallback documentado (RF-08/RF-09); texto informativo sobre cookies na tela; testes novos (seleção de player client; validação de URL do proxy, se helper for adicionado); regressão de busca por nome e colar URL; cookies permanecem como config de servidor.
- **Out**: reintrodução de upload de cookies (UI ou rota `POST /api/cookies`); login Google/YouTube do usuário na tela; anúncios/AdSense; expor senha do proxy ou conteúdo de cookies em log/commit/resposta; mudanças de UI além do texto informativo; alterações no watchdog de cookies (continua operando como está — ver FLEXIBLE para nota operacional); refatorações não relacionadas.

## RIGID (Non-Negotiable)

### Functional Requirements
- RF-01 [Estado]: Quando o diagnóstico iniciar, um download de teste SEM cookies (só proxy) deverá ter sido reproduzido na VPS com o erro exato do yt-dlp registrado **antes** de qualquer correção de código ser aplicada.
  - AC: Existe artefato de evidência com a mensagem de erro completa do yt-dlp (stderr, sanitizado — sem senha do proxy nem conteúdo de cookie) produzido antes do primeiro commit de correção.
- RF-02 [Estado]: Quando o proxy estiver configurado, o diagnóstico deverá ter confirmado que ele está realmente em uso — IP de saída, país desse IP e se o IP muda entre as requisições do mesmo download.
  - AC: Existe artefato de evidência registrando IP de saída via proxy, país do IP e a observação sobre variação (rotaciona ou não) dentro de um único download.
- RF-03 [Condicional]: Quando o yt-dlp da VPS estiver em versão anterior à última estável publicada no PyPI, ele deverá ser atualizado e o teste proxy-only repetido; as versões de yt-dlp, ffmpeg e runtime JS deverão estar documentadas.
  - AC: Existe artefato com as 3 versões (yt-dlp, ffmpeg, Node) da VPS; se o yt-dlp estava atrasado, existe evidência do re-teste pós-atualização.
- RF-04 [Estado]: Quando as correções forem testadas, cada uma deverá ser aplicada e avaliada **uma de cada vez**, na ordem fixa: (1) sessão fixa + país Brasil no proxy (aplicada via configuração da `BAIXA_PROXY_URL` no deploy, sem código — ver RF-05) → (2) player clients alternativos → (3) verificação de PO token (RF-07, sem mudança de código), com evidência registrada por tentativa (configuração testada + resultado exato). [RESOLVED 2026-12-29 — Q-02] Cada tentativa deve ser fresca e datada: a evidência prévia de 2026-12-29 é apenas contexto/background — ondas de DRM podem mudar o resultado entre runs.
  - AC: Existe um artefato de evidência fresco e datado por tentativa, em ordem cronológica compatível com a ordem fixa, cada um identificando a configuração testada e o erro/sucesso exato; nenhuma tentativa combina duas correções não avaliadas individualmente; nenhuma tentativa reaproveita a evidência prévia de 2026-12-29 como resultado próprio.
- RF-05 [Estado]: [RESOLVED 2026-12-29 — Q-04] A composição de sessão fixa/país permanece embutida na própria `BAIXA_PROXY_URL` no deploy (como já opera na VPS, ex. `LOGIN__cr.<pais>;sessid-<id>:SENHA@gw.dataimpulse.com:823`) — **sem código de composição novo em `download_audio`**. O entregável é documentação do padrão de URL (nome, efeito, default) + validação de aceitação da URL, se aplicável.
  - AC: Existe documentação do padrão de URL do proxy DataImpulse (sessão fixa/país embutidos no login) em README/docs; o comando yt-dlp continua recebendo a `BAIXA_PROXY_URL` integral e verbatim (comportamento atual preservado); se um helper de validação de URL for adicionado, um teste automatizado de aceitação passa cobrindo-o — nenhum teste de composição de URL por env vars é exigido.
- RF-06 [Condicional]: Quando um conjunto de player clients for configurado via ambiente, o `--extractor-args` do comando de download deverá usar esse conjunto (mantendo o proxy); sem a variável, o padrão atual (`tv,android,web`) permanece.
  - AC: Teste automatizado passa: com a variável definida, o comando contém `player_client=<valor configurado>`; sem a variável, o comando contém `player_client=tv,android,web` (selection test: falha se o valor configurado não é usado ou se o default é alterado sem a variável).
- RF-07 [Estado]: [RESOLVED 2026-12-29 — Q-03] Quando o diagnóstico atingir a tentativa de PO token, o provider bgutil (127.0.0.1:4416) deverá estar verificado como em execução e atualizado/documentado conforme a doc oficial do plugin. `fetch_pot=always` permanece forçado incondicionalmente em código (`app/downloader.py:87-90`) — esta tentativa é verificação + evidência + documentação, sem mudança de código.
  - AC: Existe evidência fresca do provider respondendo na VPS (porta/versão) + referência à doc oficial do plugin + evidência do resultado proxy-only com o provider ativo; nenhuma alteração de código no `--extractor-args` é feita nesta tentativa e nenhuma env var de PO token é introduzida.
- RF-08 [Condicional]: Quando alguma combinação funcionar sem cookies, ela deverá se tornar a configuração padrão documentada (variáveis de ambiente no README/docs), com cookies rebaixados a último recurso opcional de servidor, e validada pela interface do site na VPS (não só CLI). [RESOLVED 2026-12-29 — Q-01] Escopo do "funcionar": **conteúdo geral** (proxy-only como padrão de produção); música de gravadora segue coberta pelo fallback documentado de cookies (RF-09, DRM issue yt-dlp #12563). [RESOLVED 2026-12-29 — Q-05] A decisão do watchdog de cookies é item explícito do entregável da configuração vencedora: `BAIXA_WATCHDOG_TEST_URL` passa a apontar para conteúdo geral e o watchdog ganha env próprio no `watchdog.env` (sem depender do cookies.txt do app), evitando alertas 4x/dia de cookie morto.
  - AC: Existe evidência de download completo SEM cookies de conteúdo geral pela interface do site em produção, com a configuração vencedora documentada (variáveis + passos de deploy, incluindo o padrão de URL do proxy — RF-05) e os cookies ausentes do caminho padrão; existe evidência da configuração do watchdog aplicada (URL de teste → conteúdo geral + env próprio, sem dependência do cookies.txt do app).
- RF-09 [Condicional]: Quando nenhuma combinação funcionar sem cookies — total (erro persiste em tudo) ou parcial (conteúdo geral passa, música de gravadora segue falhando por DRM, issue yt-dlp #12563) — o resultado deverá ser um relatório final documentando o erro persistente por tentativa e a limitação, com cookies mantidos como fallback documentado de servidor. [RESOLVED 2026-12-29 — Q-01] O caso parcial é o resultado esperado/declarado: conteúdo geral = proxy-only em produção (RF-08); música de gravadora = cookies como fallback documentado, com a limitação DRM explicitamente declarada. [RESOLVED 2026-12-29 — Q-05] No caso parcial, a decisão do watchdog (URL de teste → conteúdo geral + env próprio, sem depender do cookies.txt do app) é item explícito do entregável.
  - AC: Existe relatório final listando cada tentativa com seu erro exato e, no caso parcial, a limitação DRM explicitamente documentada (com referência à issue #12563) e os cookies mantidos como fallback configurável de servidor para música de gravadora; a decisão do watchdog aplicada está registrada no relatório/entregável.
- RF-10 [Indesejado]: O sistema não deverá reintroduzir upload de cookies por UI ou rota HTTP — o guard test `test_upload_cookies_route_removed_returns_404` (`tests/test_api.py:671`) deverá continuar passando e o caminho de cookies deverá permanecer exclusivamente config de servidor (env/arquivo).
  - AC: `POST /api/cookies` retorna 404 (guard test passa) após todas as mudanças; nenhum formulário/endpoint de upload de cookies existe na SPA.
- RF-11 [Estado]: Após as mudanças, os fluxos de busca por nome e colar URL deverão continuar funcionando pela interface do site.
  - AC: Evidência pós-mudança de (a) busca por termo retornando resultados na tela e (b) conversão iniciada por URL colada, ambos pela interface em produção.

### UI Requirements
- UI-01 [Estado]: A tela deverá exibir texto informativo pt-BR sobre cookies como último recurso opcional de servidor, incluindo o aviso para usar conta Google separada, nunca a principal — apenas texto, sem formulário, upload ou campo de entrada.
  - AC: A SPA contém o texto informativo com o aviso de conta separada e não contém nenhum elemento de entrada/envio de cookies.

### Contracts
- CT-01: Superfície HTTP inalterada — `POST /api/convert`, `GET /api/search`, `GET /api/status/{task_id}`, `GET /api/download/{task_id}` mantêm contratos atuais (`docs/agents/api_contracts.md`); `POST /api/cookies` permanece removido (404, guard `tests/test_api.py:671`); nenhum endpoint novo é criado por esta feature.
- CT-02: Contrato de configuração (env). [RESOLVED 2026-12-29 — Q-03/Q-04] Reescrito: (a) a única nova variável é a de conjunto de player clients (RF-06), opt-in, com default idêntico ao comportamento atual (`tv,android,web`), listada na documentação com nome, efeito e default; (b) composição de sessão/país do proxy NÃO é variável — permanece embutida na `BAIXA_PROXY_URL` no deploy, com o padrão de URL documentado (RF-05); (c) PO token NÃO ganha variável — `fetch_pot=always` permanece incondicional em código (RF-07).

### Non-Functional Requirements
- RNF-01: Nenhum segredo (senha do proxy, sessão de proxy, conteúdo ou valores de cookies, tokens) aparece em log, commit ou resposta HTTP durante todo o diagnóstico e correções — evidências usam saída sanitizada.
- RNF-02: [RESOLVED 2026-12-29 — Q-03/Q-04] A suíte pytest passa 100% (71 testes atuais + novos), incluindo ≥ 1 teste novo para seleção de player client via env (RF-06) e, se um helper de validação de URL do proxy for adicionado, ≥ 1 teste de aceitação para ele (RF-05). Não há teste novo de composição de URL (composição é no deploy, não em código) nem de PO token condicional (`fetch_pot=always` é incondicional, RF-07).
- RNF-03: Qualquer configuração declarada como "funcionando" é validada pela interface do site na VPS (fluxo completo até o arquivo baixado), não apenas por CLI.
- RNF-04: Cada tentativa de diagnóstico/correção produz um artefato de evidência distinto em `.spec/features/download-so-com-proxy-sem-cookie/evidence/` (padrão da feature anterior `corrigir-baixa-musicas-na-vps/`), no mínimo 1 por tentativa da ordem fixa do RF-04.

## FLEXIBLE (Implementation Suggestions)
- [RESOLVED 2026-12-29 — Q-04] Composição do proxy sem código novo (via escolhida): sessão/país ficam embutidos diretamente na string de `BAIXA_PROXY_URL` no deploy (ex. sufixo `__cr.<pais>;sessid-<id>` no username conforme doc do provedor); env vars `BAIXA_PROXY_SESSION`/`BAIXA_PROXY_COUNTRY` descartadas. Para RF-06, `BAIXA_PLAYER_CLIENTS` (prefixo `BAIXA_` já usado no repo); default ausente = comportamento atual. Se um helper de validação de URL for adicionado, o teste cobre o helper isolado.
- `BAIXA_PLAYER_CLIENTS` parse simples por vírgula; manter `fetch_pot=always` concatenado no `--extractor-args` junto ao `player_client` escolhido.
- Evidências em `.spec/features/download-so-com-proxy-sem-cookie/evidence/` nomeadas por tentativa (ex. `01-reproducao-proxy-only.md`, `02-verificacao-proxy.md`, `03-versoes.md`, `04-sticky-br.md`, `05-player-clients.md`, `06-po-token.md`, `07-validacao-final.md`), seguindo o padrão da feature anterior.
- Documentação final: README.md (variáveis, defaults, caminho cookies como fallback opcional) + `docs/cookies-watchdog.md` se o papel dos cookies mudar.
- [RESOLVED 2026-12-29 — Q-05] Nota operacional promovida a RIGID (RF-08/RF-09): com proxy-only como padrão, `BAIXA_WATCHDOG_TEST_URL` passa a apontar para conteúdo geral e o watchdog ganha env próprio no `watchdog.env`, sem depender do cookies.txt do app — evita alertas 4x/dia de cookie morto; deve continuar sinalizando falhas relevantes por Telegram.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | Reprodução proxy-only com stderr exato registrada antes de qualquer correção | Sim |
| RF-02 | IP de saída, país e rotação do proxy confirmados em evidência | Sim |
| RF-03 | Versões yt-dlp/ffmpeg/Node documentadas; yt-dlp atualizado + re-teste se atrasado | Sim |
| RF-04 | Uma correção por vez, ordem fixa, evidência fresca e datada por tentativa | Sim |
| RF-05 | Padrão de URL do proxy (sessão/país embutidos no deploy) documentado; sem código de composição; validação testada se aplicável | Sim |
| RF-06 | Player clients selecionáveis via env; default atual preservado; teste passa | Sim |
| RF-07 | PO token provider verificado com evidência + docs; `fetch_pot=always` incondicional; sem mudança de código | Sim |
| RF-08 | Config vencedora vira default documentado para conteúdo geral + validação pela interface sem cookies + decisão do watchdog no entregável | Sim |
| RF-09 | Relatório final por tentativa; limitação DRM documentada; cookies como fallback; decisão do watchdog no entregável | Sim |
| RF-10 | `POST /api/cookies` segue 404 (guard test passa); cookies só via servidor | Sim |
| RF-11 | Busca por nome e colar URL funcionando pela interface pós-mudança | Sim |
| UI-01 | Texto informativo de cookies com aviso de conta separada; sem formulário | Sim |
| CT-01 | Superfície HTTP inalterada; nenhum endpoint novo; guard 404 mantido | Sim |
| CT-02 | Única nova env var: player clients (opt-in, default atual); proxy/PO token sem env var nova, documentados | Sim |
| RNF-01 | Zero segredos em log/commit/resposta em todas as evidências | Sim |
| RNF-02 | pytest 100% com teste novo de player client (+ validação de URL do proxy, se aplicável) | Sim |
| RNF-03 | Validação de config funcionando via interface do site, não só CLI | Sim |
| RNF-04 | ≥ 1 artefato de evidência por tentativa em `evidence/` | Sim |

## Distribution by Repo (if multi-repo)
| Repo | RFs | Contracts |
|------|-----|-----------|
| baixa-youtube (mono-repo; deploy VPS `/opt/projects/baixa-music`) | RF-01 a RF-11 | CT-01, CT-02 |
