# SPEC: remover-google-adsense

## Metadata
- Source: developer description via /plan (`.spec/features/remover-google-adsense/.handoff/description.md`)
- Service: baixa-youtube (monolito FastAPI + SPA estática em `app/static/`)
- Tier: standard
- Version: 1.1
- Architecture references: `AGENTS.md` (raiz do repo), `docs/agents/architecture.md`, `docs/agents/domain_rules.md`

## Context

O projeto `baixa-youtube` recebeu, na feature anterior (`verificacao-google-adsense`), a verificação de propriedade do Google AdSense: (a) o script `ca-pub-2371359565933407` como última tag do `<head>` de `app/static/index.html` (linhas 14-15 — comentário + `<script async src="https://pagead2.googlesyndication.com/...">`, verificado), (b) o arquivo `app/static/ads.txt` (rastreado pelo git; 1 linha `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0`, verificado) e (c) a rota `GET /ads.txt` em `app/main.py:71-79` com a constante `ADS_TXT_LINE` (`app/main.py:68`) e fallback inline (verificados). A suíte atual tem 43 testes coletados (`.venv/bin/pytest --collect-only -q`), dos quais 4 testes + 3 constantes + o helper `_extract_body` foram adicionados especificamente pela feature AdSense (`tests/test_api.py:30-95`; confirmado em `.spec/features/verificacao-google-adsense/PLAN.md` T04, linhas 65-69).

O objetivo é reverter completamente essa inserção: zero resíduos em arquivos rastreados, suíte verde, caches limpos, lista de arquivos alterados/removidos e **produção limpa** (VPS `baixa-vps`, app em `/opt/projects/baixa-music`, atrás do Caddy em `https://baixa.lgfsoft.com.br`).

**Implicação do pin `PRE_FEATURE_BODY_SHA256`** (`tests/test_api.py:33,95`): o pin protege o trecho `<body>...</html>` — o script AdSense está **apenas no `<head>`**, então o hash continuaria válido após a remoção. Porém, o teste `test_body_unchanged_by_ads_verification`, a constante e o helper `_extract_body` (usado só nesse teste, verificado) são artefatos da feature AdSense, cobertos pelo AC "remover/ajustar os testes AdSense" → todos removidos. A garantia de `<body>` inalterado migra para UI-01 (comparação direta antes/depois).

**Convenções de arquitetura citadas dos references** (obrigatórias neste SPEC): `AGENTS.md` — uvicorn **sempre 1 worker** (task store `active_downloads` em memória; `app/main.py:49`), aplicável ao restart na VPS; todo bug fix/feature passa pelo `pytest` antes de declarar pronto; mensagens do app em pt-BR; mudanças mínimas e cirúrgicas. `docs/agents/architecture.md` — SPA servida pelo próprio backend (`get_index` lê `app/static/index.html` do disco a cada request, `app/main.py:82-85`; mount `/static` em `app/main.py:66`); sem camadas de repositório/serviço. `docs/agents/domain_rules.md` — stderr técnico nunca vai para a resposta HTTP (não afetado, mas inviolável durante esta mudança).

**Discrepância de evidência (resolvida em 2026-12-29)**: a sonda inicial listou apenas `app/main.py`, `app/static/index.html` e `tests/test_api.py` como rastreados com referências AdSense, mas `git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|googlesyndication"` confirmava **4 arquivos rastreados adicionais** em `.spec/features/verificacao-google-adsense/` (`SPEC.md`, `PLAN.md`, `PHASES.md`, `.handoff/description.md`) — histórico de planejamento da feature que **inseriu** o AdSense. **Decisão do desenvolvedor**: (1) o escopo do grep de resíduos é **apenas arquivos de código** (`app/`, `tests/`, `README.md`); `.spec/` fica **excluído** do escopo como histórico de planejamento (ver RF-04); (2) o diretório `.spec/features/verificacao-google-adsense/` é **deletado inteiramente** (4 arquivos rastreados) como housekeeping — ver RF-08; histórico preservado no git. Nota: `docs/` e `AGENTS.md` (que mencionam `ads.txt` em `docs/agents/architecture.md:19,33`, `docs/agents/api_contracts.md:12`, `docs/agents/project_overview.md:20`) são **não-rastreados** (`git status` → `?? docs/`), fora do escopo literal do grep; `README.md` não tem referências (verificado).

## AS IS — Estado atual

```mermaid
flowchart LR
  Browser["Navegador"] -->|"GET /"| GetIndex["get_index<br/>(app/main.py:82)"]
  GetIndex -->|"lê do disco"| IndexHtml["app/static/index.html<br/>script AdSense no head (linhas 14-15)"]
  Browser -->|"GET /ads.txt 200"| AdsRoute["get_ads_txt<br/>(app/main.py:71-79)"]
  AdsRoute -->|"lê se existir"| AdsFile["app/static/ads.txt<br/>(app/main.py:73)"]
  AdsRoute -->|"senão"| Fallback["fallback ADS_TXT_LINE<br/>(app/main.py:68)"]
  Browser -->|"GET /static/*"| Mount["mount /static<br/>(app/main.py:66)"]
  Caddy["Caddy (VPS baixa-vps)<br/>baixa.lgfsoft.com.br?"] -->|"proxy /"| GetIndex
  Caddy -->|"proxy /ads.txt"| AdsRoute
```

Diagrama do estado atual verificado no código: a home é servida por `get_index` a partir de `app/static/index.html` com o script AdSense no `<head>`; `GET /ads.txt` é atendido por `get_ads_txt` lendo `app/static/ads.txt` com fallback para a constante `ADS_TXT_LINE`. O comportamento em produção (Caddy → uvicorn na VPS `baixa-vps`) vem do AC-7 confirmado e do PLAN da feature anterior; o encaminhamento do Caddy para `/ads.txt` não foi inspecionado neste repositório (marcado com `?`).

## TO BE — Estado proposto

```mermaid
flowchart LR
  Browser["Navegador"] -->|"GET /"| GetIndex["get_index (inalterado)"]
  GetIndex -->|"lê do disco"| IndexHtml["app/static/index.html<br/>head sem script AdSense (alterado — RF-01, UI-01)"]
  Browser -->|"GET /ads.txt 404"| REMOVED_Route["rota get_ads_txt removida<br/>de app/main.py (removido — RF-02, CT-01)"]
  REMOVED_File["app/static/ads.txt<br/>(removido — RF-03)"]
  Browser -->|"GET /static/*"| Mount["mount /static (inalterado)"]
  Caddy["Caddy (VPS baixa-vps)<br/>baixa.lgfsoft.com.br (alterado — RF-06)"]
  Caddy -->|"proxy / (sem mudança de config)"| GetIndex
  Caddy -->|"/ads.txt → 404 do app"| REMOVED_Route
```

Diagrama do estado proposto: o `<head>` de `app/static/index.html` fica sem o script AdSense (realiza RF-01, UI-01); a rota `GET /ads.txt`, a constante `ADS_TXT_LINE` e o arquivo `app/static/ads.txt` são removidos (realizam RF-02, RF-03, CT-01); em produção o 404 de `/ads.txt` passa a vir do próprio app através do Caddy existente, sem mudança de configuração (realiza RF-06). `get_index`, o mount `/static` e todas as rotas `/api/*` permanecem inalterados.

## Scope
- **In**: remover script AdSense de `app/static/index.html` (linhas 14-15); remover rota `GET /ads.txt`, constante `ADS_TXT_LINE` e import `PlainTextResponse` agora não utilizado de `app/main.py`; deletar `app/static/ads.txt` (rastreado); remover/ajustar os 4 testes AdSense + constantes + helper em `tests/test_api.py`; grep limpo em arquivos rastreados; suíte pytest verde; limpeza de caches (`.pytest_cache/`, `__pycache__`); lista final de arquivos alterados/removidos; deploy na VPS `baixa-vps` (git pull em `/opt/projects/baixa-music`, restart uvicorn 1 worker, smoke tests em `https://baixa.lgfsoft.com.br`).
- **Out**: `.phases/` (logs do ralph, não-rastreados); `docs/` e `AGENTS.md` (não-rastreados — regeneração via /ai-context é sugestão FLEXIBLE); qualquer mudança nas rotas `/api/*`, fluxo de cookies, schemas, `requirements.txt`, `pytest.ini`, configuração do Caddy; blocos de anúncio `<ins class="adsbygoogle">` (nunca existiram).

## RIGID (Non-Negotiable)

### Functional Requirements
- RF-01 [Unwanted]: Quando o HTML da home for servido por `GET /`, o sistema não deve conter nenhuma referência ao AdSense no `<head>` — nem a tag `<script>` de `pagead2.googlesyndication.com`, nem o comentário de verificação, nem o identificador `ca-pub-2371359565933407`.
  - AC: `app/static/index.html` não contém as linhas do comentário `<!-- Google AdSense - verificação de propriedade -->` nem do script (linhas atuais 14-15, verificadas); o `<head>` termina em `</style>` seguido de `</head>`; requisição `GET /` retorna 200 cujo corpo não contém `googlesyndication` nem `ca-pub-2371359565933407`.
- RF-02 [Unwanted]: Quando o app FastAPI receber uma requisição para `GET /ads.txt`, o sistema deve responder 404 (rota removida), sem deixar resíduo da rota em `app/main.py`.
  - AC: `app/main.py` não contém `ADS_TXT_LINE`, nem o handler `get_ads_txt`, nem o decorator `@app.get("/ads.txt")` (blocos atuais `app/main.py:68-79`, verificados); `PlainTextResponse` é removido do import de `fastapi.responses` (`app/main.py:7` — única ocorrência no módulo após a remoção, verificada); requisição `GET /ads.txt` via `ASGITransport` retorna status 404.
- RF-03 [Unwanted]: O sistema não deve manter o arquivo `app/static/ads.txt` no working tree nem no índice do git.
  - AC: o caminho `app/static/ads.txt` não existe no disco e `git ls-files app/static/ads.txt` retorna vazio (deleção refletida como `D` no `git status`).
- RF-04 [State-Driven]: Quando a verificação de resíduos for executada, os arquivos rastreados do projeto devem estar livres de qualquer referência ao AdSense.
  - AC: `git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md` retorna 0 linhas. **[RESOLVED 2026-12-29]** — Escopo do grep definido como arquivos de código apenas (`app/`, `tests/`, `README.md`); `.spec/` excluído do escopo como histórico de planejamento. A AC anterior bloqueada (grep limpo sobre TODO o repositório rastreado) foi substituída por esta decisão + RF-08 (deleção do diretório histórico `.spec/features/verificacao-google-adsense/`), fechando o marcador de clarificação pendente da v1.0.
- RF-05 [State-Driven]: Quando a suíte de testes for executada após a remoção, os testes AdSense devem estar removidos e a suíte verde.
  - AC: `tests/test_api.py` não contém os testes `test_ads_txt_endpoint_returns_exact_line`, `test_ads_script_present_once_in_head`, `test_no_visible_ad_blocks`, `test_body_unchanged_by_ads_verification` (linhas atuais 42-95), nem as constantes `ADS_TXT_LINE`, `ADS_SCRIPT_CLIENT`, `PRE_FEATURE_BODY_SHA256` (linhas 30-33), nem o helper `_extract_body` (linhas 36-38 — usado apenas pelo teste removido, verificado); `.venv/bin/pytest` finaliza com 39 testes coletados (43 − 4 removidos) e 0 falhas/0 erros.
- RF-06 [Event-Driven]: Quando o deploy for executado na VPS `baixa-vps` (app em `/opt/projects/baixa-music`), a produção `https://baixa.lgfsoft.com.br` deve ficar livre do AdSense.
  - AC: após git pull + restart do uvicorn (1 worker) na VPS, `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` retorna `404` e `curl -s https://baixa.lgfsoft.com.br/` não contém `googlesyndication` nem `ca-pub-2371359565933407`; o arquivo `ads.txt` não existe em `/opt/projects/baixa-music/app/static/`.
- RF-07 [Event-Driven]: Quando a remoção for concluída, deve ser produzida uma lista final de arquivos alterados/removidos.
  - AC: existe um registro (evidence em `.spec/features/remover-google-adsense/evidence/` ou equivalente no handoff) listando cada arquivo alterado ou removido, correspondendo exatamente ao `git status --porcelain` da mudança.
- RF-08 [State-Driven] (decisão 2026-12-29): Quando a limpeza for executada, o diretório histórico da feature que inseriu o AdSense deve ser removido do working tree e do índice do git, como housekeeping.
  - AC: o diretório `.spec/features/verificacao-google-adsense/` não existe no disco e `git ls-files .spec/features/verificacao-google-adsense/` retorna vazio (4 arquivos rastreados deletados: `SPEC.md`, `PLAN.md`, `PHASES.md`, `.handoff/description.md`; histórico preservado no git).

### UI Requirements
- UI-01 [Unwanted]: Quando o usuário abrir a home após a remoção, a página não deve sofrer nenhuma alteração visível nem no `<body>`.
  - AC: o trecho `<body>...</html>` de `app/static/index.html` é byte-idêntico antes e depois da mudança (comparação direta de strings, substituindo a garantia do pin `PRE_FEATURE_BODY_SHA256` removido em RF-05); nenhum elemento de anúncio `<ins ...>` é renderizado.

### Contracts
- CT-01 (remoção de contrato): o endpoint `GET /ads.txt` (antes: 200 `text/plain` com a linha `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0`) é **removido**. Nova resposta: 404 com corpo JSON padrão do FastAPI `{"detail":"Not Found"}` — local (`ASGITransport`) e em produção (`https://baixa.lgfsoft.com.br/ads.txt`). Nenhum outro contrato HTTP do app muda (`GET /`, `GET /static/*`, `POST /api/convert`, `GET /api/status/{task_id}`, `GET /api/download/{task_id}`, `POST /api/cookies` permanecem com contratos atuais).

### Non-Functional Requirements
- RNF-01: A suíte pytest final executa com 100% de aprovação — 39 testes (26 `test_api.py` + 13 `test_downloader.py`), 0 falhas, 0 erros, 0 pulados.
- RNF-02: Após a última execução da suíte, os caches gerados são removidos: `.pytest_cache/`, `app/__pycache__/`, `tests/__pycache__/` ausentes no estado final reportado (todos existem hoje, verificado).
- RNF-03: Nenhuma dependência ou configuração de build/teste muda: `requirements.txt` e `pytest.ini` permanecem byte-idênticos ao estado anterior.

## FLEXIBLE (Implementation Suggestions)
- Deploy na VPS seguindo o fluxo da feature anterior: SSH em `baixa-vps` (root@2.24.101.80, chave configurada), `git pull` em `/opt/projects/baixa-music`, restart do uvicorn **com 1 worker** (task store em memória — `AGENTS.md`); smoke tests via `curl` (RF-06).
- O 404 de `/ads.txt` em produção vem do próprio app; o Caddy encaminha todo o tráfego do domínio ao uvicorn (sem mudança de Caddyfile). Se o smoke test falhar, inspecionar o Caddyfile por regra seletiva para `/ads.txt` (não verificado neste repositório).
- Regenerar os docs de arquitetura não-rastreados (`AGENTS.md`, `docs/agents/*`) via `/ai-context` após a remoção para limpar as menções a `ads.txt` lá existentes (fora do escopo RIGID — não-rastreados).
- Guardar a comparação do `<body>` (UI-01) e o output do grep limpo (RF-04) em `.spec/features/remover-google-adsense/evidence/`, no formato das features anteriores (e.g. `evidence/validacao-final.md`).
- `git rm app/static/ads.txt` (em vez de só deletar) para refletir a deleção do arquivo rastreado no index.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | Script + comentário AdSense removidos do `<head>` de `app/static/index.html`; `GET /` sem `googlesyndication`/`ca-pub-2371359565933407` | Sim |
| RF-02 | Rota `GET /ads.txt` → 404; `ADS_TXT_LINE`, `get_ads_txt` e import `PlainTextResponse` removidos de `app/main.py` | Sim |
| RF-03 | `app/static/ads.txt` deletado do disco e do índice git | Sim |
| RF-04 | `git grep -niE "adsense\|adsbygoogle\|ads\\.txt\|ca-pub\|pub-2371359565933407\|googlesyndication"` limpo em `app`, `tests`, `README.md` (`.spec/` fora do escopo do grep) | Sim |
| RF-05 | 4 testes AdSense + 3 constantes + `_extract_body` removidos; 39 testes, 0 falhas | Sim |
| RF-06 | Produção `https://baixa.lgfsoft.com.br/ads.txt` → 404 e home sem script na VPS `baixa-vps` | Sim |
| RF-07 | Lista final de arquivos alterados/removidos produzida e congruente com `git status` | Sim |
| RF-08 | `.spec/features/verificacao-google-adsense/` deletado (4 arquivos rastreados: SPEC, PLAN, PHASES, description) do disco e do índice git | Sim |
| UI-01 | `<body>...</html>` de `index.html` byte-idêntico antes/depois; zero elementos de anúncio | Sim |
| CT-01 | Contrato `GET /ads.txt` removido (404 `{"detail":"Not Found"}` local e produção); demais contratos inalterados | Sim |
| RNF-01 | Suíte 39/39 verde, 0 falhas/erros/pulos | Sim |
| RNF-02 | `.pytest_cache/`, `app/__pycache__/`, `tests/__pycache__/` removidos no estado final | Sim |
| RNF-03 | `requirements.txt` e `pytest.ini` byte-idênticos | Sim |

## Distribution by Repo (if multi-repo)

N/A — monorepo único (`baixa-youtube`); produção é deploy do mesmo repo na VPS `baixa-vps` (RF-06), não um segundo repositório.