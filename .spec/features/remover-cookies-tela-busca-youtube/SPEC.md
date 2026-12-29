# SPEC: remover-cookies-tela-busca-youtube

## Metadata
- Source: developer description via /plan (checkpoint §3, 2026-12-29; incidente verificado 2026-12-29)
- Service: baixa-youtube (FastAPI monolito + SPA estática, https://baixa.lgfsoft.com.br/)
- Tier: complete
- Version: 1.1
- Architecture references: `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md` (PRESENT)
- Regras de arquitetura citadas e obrigatorias: uvicorn com exatamente 1 worker (task store `active_downloads` em memória — `AGENTS.md` §3/§4); stderr técnico do yt-dlp NUNCA na resposta HTTP (`AGENTS.md` §3 "Never", `docs/agents/domain_rules.md` "Erro de download sempre genérico ao cliente"); mensagens ao usuário em pt-BR (`AGENTS.md` §3); subprocesso com args explícitos e `shell=False` (`AGENTS.md` §2, `app/downloader.py:173`); pytest como contrato/gate (`AGENTS.md` §1, gate 2 do `ralph.sh`); flags condicionais só entram no comando quando a condição existe (`docs/agents/domain_rules.md` "Flags condicionais").

## Context
O download de áudio do YouTube funciona na VPS sem o usuário enviar cookies, mas em 2026-12-29 o POST /api/convert passou a retornar 202 com a tarefa indo para `failed` (mensagem amigável fixa `FRIENDLY_ERROR_MESSAGE`, `app/main.py:54`). Tarefa de exemplo: `9a3ef711-a86e-420e-89d5-b15dba4d9b64` (vídeo https://www.youtube.com/watch?v=jNQXAC9IVRw). O stderr completo está no log da VPS (`journalctl -u baixa-music`). Causa raiz NÃO diagnosticada; hipóteses: yt-dlp desatualizado, sessão dos cookies da VPS expirada, PO token server (docker `127.0.0.1:4416`) fora do ar, mudança do player do YouTube.

Sobre essa base, três frentes: (A) diagnosticar e corrigir o download quebrado em produção — evidência antes de correção; (B) remover o envio de arquivo de cookies pela tela (rota `POST /api/cookies` em `app/main.py:165`, UI em `app/static/index.html:105-122`, `salvar_cookies`/backup/restauração em `app/downloader.py:29-83`), mantendo o suporte via variável de ambiente (`BAIXA_COOKIES_FILE` com precedência, senão `YTDLP_COOKIES_FILE` — `app/downloader.py:13,158-163`); (C) adicionar busca de vídeos por nome dentro do sistema, executada no backend pelo próprio yt-dlp (`ytsearch10:<termo>` com extração leve, sem chave de API), com botão "Baixar" que reaproveita o fluxo de conversão existente. Repositório no HEAD `005f17d` (AdSense já removido); funcionalidade de busca não existe hoje (verificado: nenhuma ocorrência de `ytsearch`/`api/search` em `app/`).

## AS IS — Estado atual

```mermaid
flowchart LR
  Usuario["Usuário"] -->|"cola URL + formato"| SPA["SPA index.html"]
  SPA -->|"POST /api/convert (JSON)"| Convert["convert_video (main.py:115)"]
  Convert -->|"202 + task_id"| SPA
  Convert --> Store[("active_downloads (memória, 1 worker)")]
  Convert -->|"asyncio.create_task"| Worker["_run_download_task (main.py:77)"]
  Worker --> DL["download_audio (downloader.py:125)"]
  DL -->|"args explícitos, shell=False (downloader.py:173)"| YTDLP["yt-dlp"]
  DL -->|"flag --cookies se arquivo existir"| Cookies[("cookies.txt + cookies.txt.valido (VPS)")]
  SPA -->|"polling 1500ms (index.html:199)"| Status["GET /api/status (main.py:139)"]
  SPA -->|"GET /api/download"| Download["download_file (main.py:182)"]
  Usuario -->|"exporta cookies.txt do navegador"| CookiesForm["cookies-form (index.html:113)"]
  CookiesForm -->|"POST /api/cookies (FormData)"| Upload["upload_cookies (main.py:165)"]
  Upload --> Salvar["salvar_cookies (downloader.py:52)"]
  Salvar -->|"gravação atômica + backup .valido"| Cookies
```

Fluxo atual da fatia touched: conversão assíncrona (202 → task store em memória → worker → yt-dlp → polling → download único com cleanup) e o fluxo paralelo de upload de cookies (form → rota → validação Netscape → gravação + backup `.valido` → auto-restauração). O download de produção está quebrado (tarefa `9a3ef711` → `failed`); não existe busca no sistema.

## TO BE — Estado proposto

```mermaid
flowchart LR
  Usuario["Usuário"] -->|"digita termo + Buscar/Enter"| Busca["Campo de busca (novo) RF-07"]
  Busca -->|"GET /api/search?q=termo (CT-01)"| SearchRoute["rota /api/search (novo) RF-07"]
  SearchRoute --> SearchExec["busca ytsearch10 + extração flat (novo) RF-07"]
  SearchExec -->|"args explícitos, shell=False (RF-13)"| YTDLP["yt-dlp (flat, sem download)"]
  SearchExec -->|"≤10 resultados (RF-08)"| Busca
  Usuario -->|"clica Baixar (UI-04)"| Cards["Cards de resultado (novo) RF-11"]
  Cards -->|"POST /api/convert (CT-02, inalterado)"| Convert["convert_video (main.py:115, inalterado)"]
  Usuario -->|"cola URL direto (RF-12)"| SPA["SPA index.html (alterado)"]
  SPA -->|"POST /api/convert (CT-02)"| Convert
  Convert --> Store[("active_downloads (inalterado, RNF-04)")]
  Convert --> Worker["_run_download_task (inalterado)"]
  Worker --> DL["download_audio (inalterado; --cookies via env preservado RF-05)"]
  DL --> YTDLP2["yt-dlp"]
  DL --> CookiesEnv[("cookies.txt via env (RF-05)")]
  Usuario -.->|"upload de cookies REMOVIDO"| Removed["POST /api/cookies responde 404 (RF-03, RF-04)"]
```

Nós novos (`/api/search`, campo de busca, cards, execução de busca) realizam RF-07 a RF-14 e UI-01 a UI-04; a removida rota de upload (RF-03/RF-04) sai junto com `salvar_cookies`, backup `.valido` e auto-restauração; o núcleo de conversão permanece inalterado (RF-05, RF-12, CT-02 a CT-04), com a correção do incidente (RF-01/RF-02) restaurando o ciclo `pending → processing → completed` em produção.

## Scope
- **In**: (A) diagnóstico com evidência do stderr real + correção do download quebrado em produção; (B) remoção do upload de cookies pela tela (rota, backend do fluxo, UI) mantendo cookies via env; (C) busca por nome no backend via yt-dlp (`ytsearch10:`, extração leve, ≤10 resultados, timeout, mensagens amigáveis pt-BR) com botão "Baixar" reaproveitando o fluxo existente; (D) testes: busca mockada + asserção de ausência da rota de cookies + suite pytest verde; (E) validação local e na VPS.
- **Out**: anúncios/Google AdSense (já removido no HEAD `005f17d`); pedir login do YouTube/Google ao usuário em qualquer momento; embutir player/reproduzir vídeo na página; substituir o campo de colar URL direto; API key do YouTube; novas dependências de runtime além do que já existe.

## RIGID (Non-Negotiable)

### Functional Requirements

**Fase A — Diagnóstico do incidente (executar primeiro)**

- RF-01 [Event-driven]: Quando a implementação desta feature iniciar, o executor deve coletar o stderr completo da tarefa `9a3ef711-a86e-420e-89d5-b15dba4d9b64` (log da VPS via `journalctl -u baixa-music`) e identificar a causa raiz ANTES de aplicar qualquer correção de código.
  - AC: Existe evidência documentada (em `.spec/features/remover-cookies-tela-busca-youtube/`) citando trecho real do stderr coletado e nomeando a causa raiz, com data anterior à correção.
- RF-02 [Event-driven]: Quando a correção da causa raiz for implantada, um download de https://www.youtube.com/watch?v=jNQXAC9IVRw na VPS deve completar o ciclo `pending → processing → completed` com arquivo de áudio válido.
  - AC: POST /api/convert com essa URL na VPS retorna 202 e o status correspondente chega a `completed` com `download_url` não-nulo.

**Fase B — Remoção do upload de cookies pela tela**

- RF-03 [Unwanted]: Quando um cliente HTTP chamar `POST /api/cookies` (hoje `app/main.py:165`), o backend deve responder 404 sem gravar nenhum arquivo.
  - AC: POST /api/cookies contra a nova versão responde 404 e nenhum arquivo é criado em disco.
- RF-04 [State-driven]: Enquanto a nova versão estiver implantada, o backend não deve possuir código exclusivo do fluxo de upload de cookies: rota `upload_cookies` (`app/main.py:165`), `salvar_cookies` (`app/downloader.py:52`), backup `cookies.txt.valido` (`app/downloader.py:29-30`) e `restaurar_cookies_se_sobrescrito` (`app/downloader.py:32`) são removidos.
  - AC: busca por `api/cookies` e `salvar_cookies` em `app/` não retorna rota/função; a aplicação sobe sem ImportError.
- RF-05 [State-driven]: Enquanto o backend rodar, o suporte a cookies via variável de ambiente deve permanecer: `BAIXA_COOKIES_FILE` com precedência, senão `YTDLP_COOKIES_FILE` (`app/downloader.py:13,158-163`), com a flag `--cookies` entrando no comando somente quando o arquivo existe.
  - AC: Os testes existentes de cookies-via-env (`tests/test_downloader.py:183,215,302`) continuam passando com a mesma semântica.
- RF-06 [Event-driven]: Quando a nova versão for implantada, o mecanismo de upload de cookies deve estar completamente removido (rota `POST /api/cookies`, validação, backup `cookies.txt.valido` e restauração automática), e o arquivo de backup `cookies.txt.valido` deve ser apagado do servidor na implantação. O `cookies.txt` vigente NÃO é apagado — é promovido a configuração de servidor, mantido manualmente pelo Leonardo daí em diante (cookies via env é config que fica, alinhado com o princípio da descrição original). **[RESOLVED 2026-12-29]** — Mantido o `cookies.txt` vigente em produção; a limpeza se restringe ao mecanismo de upload e ao backup `cookies.txt.valido`.
  - AC: Inventário dos artefatos de upload (`cookies.txt`, `cookies.txt.valido`, `cookies.txt.tmp`) no servidor é produzido; após a implantação, `cookies.txt.valido` não existe mais no servidor, o código do mecanismo de upload está ausente (RF-04) e o `cookies.txt` vigente permanece no disco, consumido via env (RF-05).

**Fase C — Busca de vídeos por nome**

- RF-07 [Event-driven]: Quando o usuário submeter um termo de busca, o backend deve executar o yt-dlp em subprocesso com o prefixo de busca do próprio yt-dlp (`ytsearch10:<termo>`) usando extração leve (`--flat-playlist` / `extract_flat`), sem baixar áudio nem vídeo.
  - AC: O comando capturado contém `ytsearch10:` como argumento único e uma flag de extração flat; não contém `--extract-audio`; nenhum arquivo de mídia é gravado em disco.
- RF-08 [State-driven]: Enquanto houver resultados, a resposta da busca deve conter no máximo 10 itens, cada um com id do vídeo, URL, título, canal, duração e URL de miniatura; visualizações somente quando o yt-dlp as fornecer.
  - AC: Resposta para termo popular tem ≤10 itens; todo item possui os 6 campos obrigatórios não-vazios (visualizações opcional).
- RF-09 [Conditional]: Se a busca falhar (erro do yt-dlp) ou exceder o timeout do backend, o sistema deve responder erro amigável em pt-BR ao cliente e registrar o stderr técnico apenas no log, sanitizado.
  - AC: Com yt-dlp falhando (mock), a resposta é erro amigável pt-BR sem qualquer stderr; o stderr completo aparece no log.
- RF-10 [State-driven]: Enquanto a busca não retornar resultados, o sistema deve responder lista vazia (HTTP 200) e a tela deve exibir estado "nenhum resultado".
  - AC: Termo sem correspondência → resposta 200 com lista vazia; a tela exibe o estado vazio (UI-03).
- RF-11 [Event-driven]: Quando o usuário clicar em "Baixar" em um resultado, o frontend deve chamar o POST /api/convert existente com a URL do vídeo escolhido, reaproveitando todo o fluxo atual (202, polling, mensagem amigável).
  - AC: Clicar "Baixar" em um resultado dispara POST /api/convert com `{url: <url do resultado>}`; o comportamento de polling/status é idêntico ao do fluxo de URL colada.
- RF-12 [State-driven]: Enquanto a tela existir, o campo de colar URL direto deve permanecer funcional; a busca é um caminho adicional, não substituto.
  - AC: Colar URL direto e baixar até o fim funciona após a mudança (validação manual local e VPS).
- RF-13 [Unwanted]: Quando o termo de busca for processado, o sistema jamais deve montar comando de shell com texto do usuário — o termo deve ser passado como argumento separado ao subprocesso (padrão `asyncio.create_subprocess_exec`, `shell=False`, `app/downloader.py:173`).
  - AC: Termo contendo metacaracteres (ex.: `; rm -rf`, `$(...)`, crases) é passado intacto como um único argumento; nenhum comando além do yt-dlp é executado.
- RF-14 [Unwanted]: Quando os resultados forem exibidos, o sistema não deve embutir player do YouTube nem reproduzir vídeo na página.
  - AC: O HTML renderizado dos resultados não contém iframe/embed do YouTube nem elementos `<video>`/`<audio>` apontando para o stream.

### UI Requirements

- UI-01 [State-driven]: A tela inicial deve exibir um campo de busca (input de texto + botão "Buscar", acionável também por Enter) e não deve exibir nenhum campo/botão de upload de cookies nem texto que peça cookies ao usuário (hoje `app/static/index.html:105-122`).
  - AC: `index.html` não contém `cookies-form`/`cookies-file`/`cookies-status` nem menção a cookies voltada ao usuário; contém campo de busca com botão.
- UI-02 [State-driven]: Cada resultado deve ser exibido em lista/card com miniatura, título, canal e duração (e visualizações quando disponível).
  - AC: Render de uma resposta com N itens (N ≤ 10) mostra N cards, cada um com `<img>` de miniatura, título, canal e duração.
- UI-03 [Event-driven]: Quando a busca estiver em andamento, a tela deve exibir estado carregando; quando terminar sem resultados, estado "nenhum resultado"; quando falhar, mensagem de erro amigável em pt-BR.
  - AC: Os três estados (carregando/vazio/erro) são visualmente distinguíveis e exercitáveis.
- UI-04 [Event-driven]: Quando um resultado for exibido, ele deve ter um botão "Baixar" que inicia o fluxo de download existente com o formato selecionado na tela.
  - AC: Todo card tem botão "Baixar"; o clique conduz ao mesmo fluxo de status/conclusão da conversão de URL colada.
- UI-05 [State-driven]: Enquanto a interface existir, nenhum momento deve pedir login do YouTube/Google ao usuário.
  - AC: Nenhuma string/mecanismo de login Google/YouTube existe no frontend.

### Contracts

- CT-01: `GET /api/search?q=<termo>` (novo) — busca síncrona por nome.
  - 200: `{"resultados": [{"video_id": str, "url": str, "titulo": str, "canal": str, "duracao_segundos": int|null, "thumbnail_url": str, "visualizacoes": int|null}, ...]}` com 0 a 10 itens.
  - 422: termo vazio/somente espaços (`detail` amigável pt-BR).
  - 504: busca excedeu o timeout do backend de 30s (`detail` amigável pt-BR).
  - 502: yt-dlp falhou (`detail` amigável pt-BR; stderr técnico somente no log sanitizado).
- CT-02: `POST /api/convert` (existente, inalterado) — 202 `ConvertAcceptedResponse {task_id, status_url}` (`app/main.py:115`).
- CT-03: `GET /api/status/{task_id}` (existente, inalterado) — 200 `TaskStatusResponse` (`app/main.py:139`).
- CT-04: `GET /api/download/{task_id}` (existente, inalterado) — FileResponse attachment + cleanup (`app/main.py:182`).
- CT-05: `POST /api/cookies` — contrato REMOVIDO: qualquer chamada responde 404 (RF-03).

### Non-Functional Requirements

- RNF-01: Todo subprocesso yt-dlp (busca e download) executa com args explícitos e `shell=False` (`asyncio.create_subprocess_exec`, `app/downloader.py:173`).
  - AC: Revisão de código confirma 0 usos de `shell=True`/`os.system`; testes capturam o argv completo.
- RNF-02: stderr técnico, caminhos e valores de cookies nunca aparecem na resposta HTTP; textos logados passam por `sanitize_log_text` (`app/downloader.py:101`) — regra "Never" do `AGENTS.md` §3.
  - AC: Testes de API no padrão dos existentes (`tests/test_api.py:445,520,561`) estendidos para /api/search passam: stderr ausente da resposta, presente no log sanitizado.
- RNF-03: A busca deve ter timeout de **30 segundos** no backend e responder erro amigável em pt-BR ao excedê-lo, sem travar o event loop. **[RESOLVED 2026-12-29]** — Timeout quantificado em 30s (decisão do desenvolvedor).
  - AC: Com yt-dlp demorando além de 30s (mock), a resposta chega em < 32s com erro amigável pt-BR (HTTP 504, CT-01) e o event loop permanece responsivo.
- RNF-04: uvicorn permanece com exatamente 1 worker (task store em memória — `AGENTS.md` §3/§4).
  - AC: Nenhuma mudança de configuração de workers; comando de deploy verificado manualmente.
- RNF-05: Suite pytest (43 testes hoje) passa integralmente após a mudança, incluindo novos testes de busca (com mock do yt-dlp) e de ausência da rota /api/cookies.
  - AC: `pytest` verde com ≥1 teste de busca mockada e ≥1 teste afirmando 404 em POST /api/cookies.
- RNF-06: Mensagens exibidas ao usuário são em pt-BR (padrão do app: `FRIENDLY_ERROR_MESSAGE`, `app/main.py:54`).
  - AC: Nenhuma mensagem nova exibida ao usuário contém texto técnico ou em outro idioma.

## FLEXIBLE (Implementation Suggestions)
- Nova função de busca em `app/downloader.py` (ex.: `search_videos(termo)`) seguindo o padrão de `download_audio`: montar cmd como lista, flags condicionais só quando aplicável, `DownloaderError` com stderr; rota fina em `app/main.py` (padrão controller → sem camada de serviço, monolito atual).
- Schemas Pydantic novos em `app/schemas.py` (`SearchRequest`/`SearchResponse`/`SearchResult`), seguindo `ConvertRequest`/`TaskStatusResponse` com validadores e docstrings citando CT-01.
- Coleta do resultado da busca: `--flat-playlist --print json` (ou `dump json`) com saída parseada; alternativa `-J`. Duração pode chegar como string (`"3:45"`) — normalizar para segundos no backend.
- Timeout: `asyncio.wait_for` em torno do `communicate()` com constante nomeada (ex.: `SEARCH_TIMEOUT_S = 30`, conforme RNF-03 resolvido).
- Implementação do timeout de busca via `asyncio.timeout` e cancelamento do subprocesso ao expirar; termo de busca limitado em tamanho (ex.: ≤200 chars) como guarda extra contra abuso.
- Frontend: reutilizar o padrão de cards Tailwind existente e o ciclo `showStatus`/`setLoading` de `index.html`; buscar com `fetch('/api/search?q=' + encodeURIComponent(termo))`.
- OpenAPI: FastAPI já expõe `/openapi.json` e `/docs` automaticamente; emitir `openapi.yaml` versionado no repo é opcional (só se o Leonardo quiser contrato formal publicado).
- Remoção dos testes de upload de cookies (`tests/test_api.py:607,629,645`) e de restauração de backup (`tests/test_api.py:657,695`), substituídos pelo teste de 404 da rota; manter os testes de cookies-via-env do `test_downloader.py`.
- Diagnóstico do incidente: além do `journalctl -u baixa-music`, checar versão do yt-dlp na VPS (`pip show yt-dlp`), health do PO token provider (`curl 127.0.0.1:4416`), presença de login no `cookies.txt` (`SID`/`LOGIN_INFO`/`SAPISID` — padrão `_LOGIN_COOKIES`, `app/downloader.py:16`) e teste manual do yt-dlp no shell da VPS com o vídeo `jNQXAC9IVRw`.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | Evidência do stderr real (journalctl) + causa raiz nomeada antes da correção | Sim |
| RF-02 | Download do vídeo jNQXAC9IVRw completa na VPS (`completed` + `download_url`) | Sim |
| RF-03 | POST /api/cookies → 404, sem gravar arquivo | Sim |
| RF-04 | Rota/`salvar_cookies`/backup/restauração ausentes do código; app sobe | Sim |
| RF-05 | Testes cookies-via-env passam com a mesma semântica | Sim |
| RF-06 | `cookies.txt.valido` apagado na implantação; mecanismo de upload removido; `cookies.txt` vigente mantido | Sim |
| RF-07 | Comando contém `ytsearch10:` único + flag flat; sem `--extract-audio`; sem arquivo gravado | Sim |
| RF-08 | ≤10 itens com 6 campos obrigatórios não-vazios | Sim |
| RF-09 | Falha/timeout → erro amigável pt-BR; stderr só no log sanitizado | Sim |
| RF-10 | Sem resultados → 200 lista vazia + estado vazio na tela | Sim |
| RF-11 | "Baixar" dispara POST /api/convert com a URL do resultado | Sim |
| RF-12 | Colar URL direto continua funcionando | Sim |
| RF-13 | Termo com metacaracteres passa intacto como argumento único, shell=False | Sim |
| RF-14 | Nenhum iframe/player/`<video>` na renderização dos resultados | Sim |
| UI-01 | Campo de busca presente; zero UI/texto de cookies ao usuário | Sim |
| UI-02 | N cards com miniatura, título, canal, duração | Sim |
| UI-03 | Estados carregando/vazio/erro distinguíveis | Sim |
| UI-04 | Botão "Baixar" por card → fluxo existente | Sim |
| UI-05 | Nenhum pedido de login Google/YouTube | Sim |
| RNF-01 | 0 `shell=True`/`os.system`; argv capturável em testes | Sim |
| RNF-02 | Stderr/caminhos/valores fora da resposta HTTP; log sanitizado | Sim |
| RNF-03 | Timeout de 30s; resposta < 32s com erro amigável pt-BR; event loop livre | Sim |
| RNF-04 | 1 worker uvicorn preservado | Sim |
| RNF-05 | pytest verde + teste busca mockada + teste 404 cookies | Sim |
| RNF-06 | Mensagens ao usuário em pt-BR | Sim |

## Distribution by Repo (single repo)
| Repo | RFs | Contracts |
|------|-----|-----------|
| baixa-youtube (este repo; deploy VPS serviço `baixa-music`) | RF-01 a RF-14 (backend `app/`, frontend `app/static/index.html`, testes `tests/`) | CT-01 (novo), CT-02 a CT-04 (inalterados), CT-05 (removido) |

Nota de deploy: fase A (RF-01/RF-02) exige acesso à VPS (`journalctl -u baixa-music`, restart do serviço); o passo final deve listar arquivos alterados e ações manuais de deploy para o Leonardo (validação exigida na descrição).