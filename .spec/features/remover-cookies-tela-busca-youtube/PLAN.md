# Implementation Plan

## Request Summary
- Objective: (A) diagnosticar com evidência real da VPS e corrigir o download quebrado em produção (tarefa `9a3ef711` → `failed`); (B) remover o upload de cookies pela tela (rota, backend do fluxo, UI) mantendo cookies via env; (C) adicionar busca de vídeos por nome no backend via yt-dlp (`ytsearch10:`, extração flat, timeout 30s) com botão "Baixar" reaproveitando o fluxo de conversão existente; (D) testes (busca mockada + 404 da rota de cookies + suite verde); (E) validação local e deploy na VPS.
- Scope: in — fases A/B/C/D/E acima. out — AdSense (já removido no HEAD `005f17d`), login Google/YouTube, player embutido, substituir o campo de URL colada, API key do YouTube, novas dependências de runtime.
- Tier: complete
- Architecture references (PRESENT, citadas e obrigatórias em todas as tarefas): `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md`. Regras: uvicorn exatamente 1 worker (task store `active_downloads` em memória — `AGENTS.md` §3/§4); stderr técnico do yt-dlp NUNCA na resposta HTTP (`AGENTS.md` §3 "Never"; `docs/agents/domain_rules.md` "Erro de download sempre genérico ao cliente"); mensagens ao usuário em pt-BR (`AGENTS.md` §3); subprocesso com args explícitos e `shell=False` (`AGENTS.md` §2; `app/downloader.py:173`); pytest como contrato/gate 2 do `ralph.sh` (`AGENTS.md` §1); flags condicionais só entram no comando quando a condição existe (`docs/agents/domain_rules.md` "Flags condicionais").

## AS IS — Componentes impactados

```mermaid
flowchart LR
  Usuario["Usuário"] -->|"cola URL + formato"| SPA["SPA index.html"]
  SPA -->|"POST /api/convert (JSON)"| Convert["convert_video (app/main.py:115)"]
  Convert -->|"202 + task_id"| SPA
  Convert --> Store[("active_downloads (memória, 1 worker)")]
  Convert -->|"asyncio.create_task"| Worker["_run_download_task (app/main.py:77)"]
  Worker --> DL["download_audio (app/downloader.py:125)"]
  DL -->|"args explícitos, shell=False (downloader.py:173)"| YTDLP["yt-dlp"]
  DL -->|"flag --cookies se arquivo existir (downloader.py:158-163)"| Cookies[("cookies.txt + cookies.txt.valido (VPS)")]
  SPA -->|"polling 1500ms (index.html:199)"| Status["GET /api/status (main.py:139)"]
  SPA -->|"GET /api/download"| Download["download_file (main.py:182)"]
  Usuario -->|"exporta cookies.txt do navegador"| CookiesForm["cookies-form (index.html:113)"]
  CookiesForm -->|"POST /api/cookies (FormData)"| Upload["upload_cookies (main.py:165)"]
  Upload --> Salvar["salvar_cookies (downloader.py:52)"]
  Salvar -->|"gravação atômica + backup .valido"| Cookies
```

Legenda PT-BR: fluxo atual verificado no HEAD `005f17d` — conversão assíncrona (202 → task store em memória → worker → yt-dlp → polling → download único com cleanup) e o fluxo paralelo de upload de cookies (form → rota → validação Netscape → gravação + backup `.valido` → auto-restauração no início de cada `download_audio`). O download de produção está quebrado (tarefa `9a3ef711` → `failed`); não existe busca no sistema (verificado: nenhuma ocorrência de `ytsearch`/`api/search` em `app/`).

## TO BE — Componentes propostos

```mermaid
flowchart LR
  Usuario["Usuário"] -->|"digita termo + Buscar/Enter"| BuscaUI["Campo de busca (novo, T10)"]
  BuscaUI -->|"GET /api/search?q= (CT-01)"| SearchRoute["rota /api/search (novo, T09)"]
  SearchRoute --> SearchExec["search_videos (novo, T08)"]
  SearchExec -->|"ytsearch10: único arg + flat, shell=False"| YTDLP["yt-dlp"]
  SearchRoute -->|"≤10 resultados (schemas T07)"| BuscaUI
  Usuario -->|"clica Baixar (UI-04)"| Cards["Cards de resultado (novo, T10)"]
  Cards -->|"POST /api/convert (inalterado, CT-02)"| Convert["convert_video (inalterado)"]
  Usuario -->|"cola URL direto (RF-12)"| SPA["SPA index.html (alterado, T05+T10)"]
  SPA -->|"POST /api/convert"| Convert
  Convert --> Store[("active_downloads (inalterado, RNF-04)")]
  Convert --> Worker["_run_download_task (inalterado)"]
  Worker --> DL["download_audio (alterado, T04)"]
  DL --> CookiesEnv[("cookies via env BAIXA_/YTDLP_ (mantido, RF-05)")]
  DL --> YTDLP
  Removido["POST /api/cookies responde 404 (removido, T03+T06)"]
```

Legenda PT-BR: nós novos produzidos por T07 (schemas de busca), T08 (`search_videos` no downloader), T09 (rota `/api/search` em `main.py`) e T10 (campo de busca, estados e cards na SPA); T03/T04/T05 removem o mecanismo de upload de cookies (rota, `salvar_cookies`, backup `.valido`, restauração, card/JS da SPA) — o núcleo de conversão permanece inalterado com cookies via env preservado (RF-05); T01/T02 restauram o ciclo `pending → processing → completed` em produção com evidência antes da correção; T06/T11 atualizam a suite; T12/T13 validam local e na VPS.

## Tasks

### T01 — Coletar o stderr real da tarefa 9a3ef711 na VPS e nomear a causa raiz
- **Files**: `.spec/features/remover-cookies-tela-busca-youtube/evidence/diagnostico-vps.md` (novo, evidência)
- **Change**: Na VPS `baixa-vps` (`root@2.24.101.80`), coletar o stderr completo da tarefa `9a3ef711-a86e-420e-89d5-b15dba4d9b64` via `journalctl -u baixa-music --no-pager` (o log já passa por `sanitize_log_text`, `app/main.py:92-95`). Checar as 4 hipóteses em ordem: (1) versão do yt-dlp no venv da VPS (`pip show yt-dlp` vs última estável); (2) sessão dos cookies de produção expirada (presença de `SID`/`LOGIN_INFO`/`SAPISID` no `cookies.txt` — padrão `_LOGIN_COOKIES`, `app/downloader.py:16`); (3) health do PO token provider (`curl http://127.0.0.1:4416`); (4) teste manual `yt-dlp` no shell da VPS com `https://www.youtube.com/watch?v=jNQXAC9IVRw` reproduzindo as flags de `download_audio` (`app/downloader.py:134-163`). Documentar trecho real do stderr + causa raiz nomeada, com data. **NENHUMA correção neste passo** (padrão diagnostic-first da feature `corrigir-baixa-musicas-na-vps`: evidência antes de correção).
- **Covers**: RF-01
- **Tests**: evidência textual versionada em `evidence/diagnostico-vps.md` — AC: arquivo cita trecho real do stderr coletado + causa raiz nomeada, com data anterior à correção.
- **Risk**: Low — apenas leitura e documentação; nenhum código alterado.
- **Dependencies**: none

### T02 — Aplicar a correção da causa raiz e validar o download na VPS
- **Files**: condicional à evidência de T01: venv da VPS (yt-dlp) e/ou `cookies.txt` de produção (reexport manual do Leonardo) e/ou docker PO token (`brainicism/bgutil-ytdlp-pot-provider`, `127.0.0.1:4416`); código do repo SOMENTE se a causa for flag/extractor-args (`app/downloader.py:145`, seguindo o padrão de flags condicionais de `docs/agents/domain_rules.md`)
- **Change**: Aplicar a correção conforme a causa raiz de T01: (a) yt-dlp desatualizado → `pip install -U yt-dlp` no venv da VPS; (b) sessão Google dos cookies expirada → Leonardo reexporta cookies logado e substitui manualmente o `cookies.txt` (config de servidor, sem rota de upload — coerente com RF-05/RF-06); (c) PO token server fora do ar → subir o docker do provider em `127.0.0.1:4416`; (d) mudança do player do YouTube → ajustar `--extractor-args` em `app/downloader.py:145` + suite pytest verde. Reiniciar o serviço systemd `baixa-music` (**exatamente 1 worker** — task store em memória, `AGENTS.md` §3/§4). Validar: `POST /api/convert` com `https://www.youtube.com/watch?v=jNQXAC9IVRw` na VPS retorna 202 e a tarefa chega a `completed` com `download_url` não-nulo, arquivo de áudio válido.
- **Covers**: RF-02, RNF-04
- **Tests**: validação manual na VPS registrada em `evidence/diagnostico-vps.md` (seção pós-correção); `pytest` verde se houver mudança de código.
- **Risk**: Medium — produção; se a causa for multifatorial, uma correção única pode não bastar (voltar a T01 com evidência complementar).
- **Dependencies**: T01

### T03 — Remover a rota POST /api/cookies do backend
- **Files**: `app/main.py`
- **Change**: Remover `upload_cookies` (`app/main.py:165-175`) e os imports que só servem a ela: `File`, `UploadFile` (`main.py:6`), `salvar_cookies` e `MAX_COOKIES_SIZE` (`main.py:17-24`). Nenhuma rota substitui a removida — chamadas a `POST /api/cookies` passam a cair no 404 padrão do FastAPI (RF-03/CT-05). Nada mais em `main.py` muda (rotas `/`, `/api/convert`, `/api/status`, `/api/download` intocadas — `docs/agents/architecture.md` layer responsibilities).
- **Covers**: RF-03
- **Tests**: `tests/test_api.py` — teste novo de T06 afirma 404 sem gravar arquivo.
- **Risk**: Low — remoção isolada, coberta por teste novo.
- **Dependencies**: T02 (produção sã antes de mexer no código)

### T04 — Remover salvar/restaurar cookies do downloader, preservando cookies via env
- **Files**: `app/downloader.py`
- **Change**: Remover `salvar_cookies` (`downloader.py:52-83`), `_caminho_backup_cookies` (`:29-31`), `restaurar_cookies_se_sobrescrito` (`:32-50`) e a chamada a ela no início de `download_audio` (`:131`). **MANTER**: `YTDLP_COOKIES_FILE` (`:13`), precedência de `BAIXA_COOKIES_FILE` (`:158-163`), flag condicional `--cookies` só quando o arquivo existe (`docs/agents/domain_rules.md` "Flags condicionais"), `_cookies_tem_login` (`:18-25`, ainda usada nos hints de stderr) e `sanitize_log_text` (`:101`). Ajustar os hints de bot-check (`:183-194`) para não instruírem reenvio pela tela (texto log-only, pt-BR — RN: stderr técnico nunca vai à resposta HTTP).
- **Covers**: RF-04, RF-05
- **Tests**: `tests/test_downloader.py:183,215,302` (cookies via env) continuam passando **inalterados** — mesma semântica.
- **Risk**: Medium — risco de remover demais e quebrar o suporte via env; mitigado pelos testes existentes de env que não mudam.
- **Dependencies**: T03 (mesmo fluxo de import; `main.py` deixa de importar `salvar_cookies`)

### T05 — Remover o card e o JS de cookies da SPA
- **Files**: `app/static/index.html`
- **Change**: Remover o Cookies Card (`index.html:105-122`: `cookies-form`, `cookies-file`, `cookies-btn`, `cookies-status`) e todo o bloco JS de upload (`:279-318`). Nenhum texto pedindo cookies ao usuário permanece (UI-01). O form de conversão (`convert-form`, `:32-79`) e o ciclo `showStatus`/`setLoading` ficam intocados.
- **Covers**: RF-03 (superfície de tela), UI-01
- **Tests**: validação manual local (T12): `index.html` sem `cookies-form`/`cookies-file`/`cookies-status` nem menção a cookies voltada ao usuário.
- **Risk**: Low — remoção de HTML/JS isolada.
- **Dependencies**: T03 (rota já removida — o JS chamaria 404)

### T06 — Suite: remover testes de upload/backup e afirmar 404 em POST /api/cookies
- **Files**: `tests/test_api.py`
- **Change**: Remover `test_upload_cookies_valid_saves_file` (`:607`), `test_upload_cookies_without_login_is_rejected` (`:629`), `test_upload_cookies_invalid_format` (`:645`), `test_download_audio_restores_backup_when_overwritten` (`:657`) e `test_download_audio_keeps_broken_file_without_backup` (`:695`) — cobrem código removido em T03/T04. Adicionar teste: `POST /api/cookies` (FormData com arquivo) responde 404 e nenhum arquivo é criado em disco (RF-03 AC). Manter `test_cookies_path_and_content_never_logged_or_returned` (`:561`) e todos os testes de cookies-via-env do `test_downloader.py` (RNF-05, RF-05).
- **Covers**: RF-03, RF-04 (AC de ausência), RNF-05 (parcial)
- **Tests**: `pytest tests/` verde após a mudança.
- **Risk**: Low
- **Dependencies**: T03, T04, T05

### T07 — Schemas de busca: SearchResult e SearchResponse
- **Files**: `app/schemas.py`
- **Change**: Adicionar `SearchResult` (`video_id: str`, `url: str`, `titulo: str`, `canal: str`, `duracao_segundos: Optional[int]`, `thumbnail_url: str`, `visualizacoes: Optional[int] = None`) e `SearchResponse` (`resultados: List[SearchResult]`, 0–10 itens), com docstrings citando CT-01/RF-08, seguindo o estilo de `ConvertAcceptedResponse`/`TaskStatusResponse` (`app/schemas.py:34-53`). Sem schema genérico — todos os campos concretos.
- **Covers**: RF-08, CT-01
- **Tests**: `tests/test_api.py` — teste de schema no padrão de `test_convert_accepted_response_schema` (`:190`): objeto válido com 6 campos obrigatórios não-vazios; validação de limite no consumidor (T11).
- **Risk**: Low
- **Dependencies**: none

### T08 — search_videos no downloader: ytsearch10 + extração flat + timeout 30s
- **Files**: `app/downloader.py`
- **Change**: Nova `async def search_videos(termo: str) -> List[Dict[str, Any]]` seguindo o padrão de `download_audio`: cmd como **lista** de args com `ytsearch10:<termo>` como **argumento único** (RF-13 — jamais montar shell com texto do usuário), flags `--flat-playlist` + `--print json` (extração leve, sem `--extract-audio`, sem gravação de mídia — RF-07), `--no-warnings`; execução via `asyncio.create_subprocess_exec` com `shell=False` (RNF-01, `app/downloader.py:173`); constante `SEARCH_TIMEOUT_S = 30` com `asyncio.wait_for` em torno do `communicate()` + cancelamento/kill do subprocesso ao expirar (RNF-03, sem travar o event loop); parse do JSON de saída, normalização de duração string (`"3:45"` → 225 segundos) eViews quando presentes; erro/timeout → `DownloaderError` com stderr técnico. Guarda extra: rejeitar termo > 200 chars com erro amigável pt-BR (FLEXIBLE).
- **Covers**: RF-07, RF-08, RF-13, RNF-01, RNF-03
- **Tests**: `tests/test_downloader.py` (T11) — argv capturado contém `ytsearch10:` único + flag flat, sem `--extract-audio`; metacaracteres (`; rm -rf`, `$(...)`, crases) passam intactos como argumento único.
- **Risk**: Medium — subprocesso zumbi em timeout se o kill falhar; mitigação: kill + `await process.wait()` no handler de `TimeoutError`.
- **Dependencies**: none (paralelo a T07 — arquivos diferentes)

### T09 — Rota GET /api/search (CT-01)
- **Files**: `app/main.py`
- **Change**: Rota fina (controller → sem camada de serviço, monolito atual — `docs/agents/architecture.md`): `GET /api/search?q=<termo>` chamando `search_videos`. Validações e erros: `q` vazio/somente espaços → 422 com `detail` amigável pt-BR; termo > 200 chars → 422 amigável; sem resultados → 200 com `{"resultados": []}` (RF-10); `DownloaderError` de timeout → 504 amigável (CT-01); `DownloaderError` do yt-dlp → 502 amigável — stderr técnico **somente no log** via `sanitize_log_text` (RF-09, RNF-02 — regra "Never" do `AGENTS.md` §3); todas as mensagens em pt-BR (RNF-06). Resposta 200: `SearchResponse` (T07).
- **Covers**: RF-09, RF-10, CT-01, RNF-02, RNF-06
- **Tests**: `tests/test_api.py` (T11) — mock do yt-dlp nos 4 casos (sucesso, vazio, falha, timeout).
- **Risk**: Medium — novo endpoint público; risco de vazamento de stderr (mitigado por teste de vazamento no padrão de `tests/test_api.py:445,520`).
- **Dependencies**: T07, T08

### T10 — Frontend de busca: campo, estados, cards e botão Baixar
- **Files**: `app/static/index.html`
- **Change**: Adicionar acima do `convert-form` um campo de busca (input texto + botão "Buscar", acionável por Enter — UI-01) que chama `fetch('/api/search?q=' + encodeURIComponent(termo))` (FLEXIBLE). Estados visuais distinguíveis (UI-03): carregando durante a busca; "Nenhum resultado encontrado" quando a resposta vem vazia; mensagem de erro amigável pt-BR quando a busca falha (422/502/504). Render dos resultados (UI-02): N cards (N ≤ 10) com `<img>` de miniatura, título, canal, duração (e visualizações quando houver), seguindo o padrão Tailwind existente. Cada card com botão "Baixar" (UI-04) que executa o **mesmo** fluxo do form atual: `POST /api/convert` com `{url: <url do resultado>, format: <formato selecionado>}` e reaproveita o ciclo `showStatus`/polling (RF-11). **Sem** iframe/embed do YouTube e sem elementos `<video>`/`<audio>` (RF-14); nenhum login Google/YouTube (UI-05). O campo de colar URL direto permanece intacto (RF-12).
- **Covers**: RF-11, RF-12, RF-14, UI-01 a UI-05
- **Tests**: validação manual local (T12) + verificação de ausência de iframe/player no HTML renderizado.
- **Risk**: Low — frontend isolado, fluxo de conversão intocado.
- **Dependencies**: T09

### T11 — Testes de busca com mock do yt-dlp
- **Files**: `tests/test_api.py` (+ `tests/test_downloader.py` se o argv for testado no nível do downloader)
- **Change**: Testes com mock (padrão dos existentes, `unittest.mock.patch`/`AsyncMock`): (1) sucesso — resposta 200 com ≤10 itens, todo item com os 6 campos obrigatórios não-vazios, `visualizacoes` opcional (RF-08); (2) termo sem correspondência — 200 com lista vazia (RF-10); (3) yt-dlp falhando — 502 com `detail` amigável pt-BR, **sem stderr na resposta** e stderr completo no log sanitizado via `caplog` (RF-09, RNF-02 — padrão de `tests/test_api.py:520`); (4) timeout > 30s — 504 amigável, resposta em < 32s (RNF-03); (5) termo com metacaracteres — passado intacto como argumento único do argv (RF-13, RNF-01); (6) termo vazio — 422 (CT-01); (7) `POST /api/cookies` — 404 sem gravar arquivo (se não coberto em T06).
- **Covers**: RF-07 a RF-13 (ACs), RNF-01, RNF-02, RNF-03, RNF-05
- **Tests**: `pytest tests/` verde com ≥1 teste de busca mockada e ≥1 teste de 404 em `POST /api/cookies`.
- **Risk**: Low
- **Dependencies**: T09, T10

### T12 — Suite pytest verde + validação manual local
- **Files**: nenhum (validação; evidência opcional em `evidence/validacao-local.md`)
- **Change**: Rodar `pytest` completo — suite verde incluindo os novos testes de busca e de 404 da rota de cookies (RNF-05). Validação manual local com `uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` (**1 worker** — RNF-04): buscar um termo conhecido e ver resultados com miniatura/duração; escolher um resultado e baixar até o fim pelo fluxo existente; colar URL direta e baixar até o fim (RF-12); conferir ausência de qualquer UI/texto de cookies e `POST /api/cookies` → 404.
- **Covers**: RNF-04, RNF-05, RF-12, RF-14 (checagem de HTML)
- **Tests**: saída do `pytest` + checklist manual registrado.
- **Risk**: Low
- **Dependencies**: T06, T11 (todas as fases de código anteriores)

### T13 — Deploy na VPS: limpeza de artefatos, validação final e evidência
- **Files**: `.spec/features/remover-cookies-tela-busca-youtube/evidence/deploy-vps.md` (novo, evidência); VPS `/opt/projects/baixa-music`
- **Change**: Na VPS: (1) inventário dos artefatos de upload (`cookies.txt`, `cookies.txt.valido`, `cookies.txt.tmp`) — RF-06 AC; (2) apagar **somente** `cookies.txt.valido` (o `cookies.txt` vigente **permanece** no disco como config de servidor, consumido via env — RF-05/RF-06, decisão RESOLVED do SPEC); (3) deploy do código (git pull + restart do systemd `baixa-music` com **exatamente 1 worker** — RNF-04, task store em memória); (4) validar em produção: download de `https://www.youtube.com/watch?v=jNQXAC9IVRw` → `completed` com `download_url` (RF-02), busca por termo conhecido com resultados, colar URL direta até o fim, `POST /api/cookies` → 404; (5) documentar na evidência os arquivos alterados e as ações manuais de deploy para o Leonardo (exigência da descrição original).
- **Covers**: RF-02, RF-06, RNF-04, RNF-05
- **Tests**: evidência em `evidence/deploy-vps.md` com o inventário antes/depois e a validação final; `pytest` local verde (T12).
- **Risk**: Medium — produção atrás do Caddy; rollback = `git revert` na VPS + restart do serviço (+ restaurar `.valido` do backup do deploy se necessário).
- **Dependencies**: T12

## Execution Phases
| Phase | Tasks | Parallel-safe? |
|-------|-------|----------------|
| 1 — Diagnóstico na VPS (evidência antes de qualquer correção) | T01 | Não (bloqueia toda a feature) |
| 2 — Correção do download em produção | T02 | Não |
| 3 — Backend: remoção do upload de cookies | T03, T04 | Não (mesmo par main.py/downloader.py via imports) |
| 4 — SPA: remoção da UI de cookies + suite de cookies | T05, T06 | Sim |
| 5 — Busca: schemas + search_videos no downloader | T07, T08 | Sim |
| 6 — Busca: rota GET /api/search | T09 | Não |
| 7 — Busca: frontend + testes mockados | T10, T11 | Sim |
| 8 — Suite verde + validação manual local | T12 | Não |
| 9 — Deploy VPS + limpeza de artefatos + evidência final | T13 | Não |

## Contracts emitted
| Artifact | Path | RFs covered | Compatibility |
|---|---|---|---|
| openapi.yaml (OpenAPI 3.1) | `.spec/features/remover-cookies-tela-busca-youtube/openapi.yaml` | CT-01 (novo): RF-07, RF-08, RF-09, RF-10, RNF-03; CT-02/CT-03/CT-04 (inalterados): RF-11, RF-12 | Compatível com a superfície atual do FastAPI (`/openapi.json`); `POST /api/cookies` intencionalmente ausente (CT-05, RF-03) — remoção documentada em `info.description`; nenhum contrato prévio versionado no repo (verificado) |

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| Causa raiz multifatorial na VPS (yt-dlp + cookies + PO token) — correção única insuficiente | Produção inteira (download continua `failed`) | T01 exige evidência + causa nomeada ANTES de T02; 4 hipóteses checadas em ordem | Voltar a T01 com evidência complementar |
| Remover demais no downloader e quebrar cookies via env | Todos os downloads autenticados por cookies | T04 mantém `:13,158-163` intocados; testes `test_downloader.py:183,215,302` não mudam e precisam passar | `git revert` do commit da fase 3 |
| Timeout de busca deixar subprocesso zumbi / travar o event loop | Roda da aplicação inteira (1 worker) | `asyncio.wait_for` + kill + `await process.wait()` (T08); teste de timeout < 32s (T11, RNF-03) | `git revert` das fases 5–7 |
| Vazamento de stderr técnico na resposta de /api/search | Cliente final (regra "Never" do `AGENTS.md` §3) | T09 roteia stderr só ao log via `sanitize_log_text`; teste de vazamento no padrão `tests/test_api.py:520` | Correção pontual na rota |
| Deploy na VPS quebrar produção (remoção de rota + nova rota) | Site público https://baixa.lgfsoft.com.br/ | T12 local verde antes; restart verificado com 1 worker (RNF-04); validação pós-deploy em T13 | `git revert` na VPS + restart; restaurar `cookies.txt.valido` do backup feito no inventário |
| Remoção de `POST /api/cookies` quebrar consumidor externo | Teórico — único consumidor verificado é a própria SPA (`app/static/index.html:305`) | Quebra intencional (CT-05); UI removida junto em T05 | — |

## Open Questions
- Nenhuma questão bloqueante. A causa raiz do incidente de produção é deliberadamente deixada como pergunta aberta até T01 (RF-01 exige evidência antes de correção — hipóteses: yt-dlp desatualizado, sessão Google dos cookies expirada, PO token server `127.0.0.1:4416` fora do ar, mudança do player do YouTube).

## Assumptions
- A VPS `baixa-vps` (`root@2.24.101.80`) roda este repo em `/opt/projects/baixa-music` com venv do `requirements.txt`, serviço systemd `baixa-music` com 1 worker, atrás do Caddy — conforme SPEC/description; confirmação prática ocorre em T01. [UNVERIFIED até Phase 1]
- O PO token provider (docker `brainicism/bgutil-ytdlp-pot-provider`) roda na VPS em `127.0.0.1:4416` — conforme `AGENTS.md` §4; health check em T01. [UNVERIFIED até Phase 1]
- O único consumidor da API é a própria SPA — única referência a `/api/cookies` fora de `tests/` é `app/static/index.html:305` (verificado por grep no HEAD `005f17d`); a remoção da rota não quebra terceiros.
- yt-dlp aceita `ytsearch10:<termo>` com `--flat-playlist` + `--print json` retornando id/url/título/canal/duração/miniatura por entrada (sugestão FLEXIBLE do SPEC); o formato exato da saída é confirmado na implementação de T08 e os testes usam mock, sem depender de rede.
- Duração pode chegar como string (`"3:45"`) na saída flat — normalização para segundos no backend (FLEXIBLE do SPEC).