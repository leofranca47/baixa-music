# Implementation Plan

## Request Summary
- Objective: inserir a verificação de propriedade do Google AdSense — script oficial no `<head>` da página pública (exatamente 1×) e `ads.txt` servido em `/ads.txt` (200, linha exata), localmente e em produção (`https://baixa.lgfsoft.com.br/ads.txt`). Sem blocos de anúncio visíveis.
- Scope: in — `app/static/ads.txt`, rota `/ads.txt`, script no `<head>` de `app/static/index.html`, testes, pytest full suite, deploy VPS `baixa-vps`. Out — blocos de anúncio (`<ins class="adsbygoogle">`), unidades de anúncio, mudanças em `/api/*`, fluxo de cookies, analytics.
- Tier: standard
- Architecture references: **missing** (decisão do desenvolvedor registrada no SPEC, linha 10 — mesmo critério da feature anterior `corrigir-baixa-musicas-na-vps`). ⚠️ Plano **não** é validado contra árvore de arquitetura — ver `## Open Questions`.

## AS IS — Componentes impactados

```mermaid
flowchart LR
  Browser["Browser"] -->|"GET /"| GetIndex["get_index (app/main.py:68)"]
  GetIndex -->|"lê do disco"| IndexHtml["app/static/index.html"]
  GetIndex -->|"HTMLResponse 200"| Browser
  Browser -->|"GET /static/*"| StaticMount["StaticFiles /static (app/main.py:66)"]
  StaticMount -->|"arquivos"| StaticDir["app/static/"]
```

Legenda PT-BR: estado atual verificado no código — a única página pública é servida por `get_index` (lê `app/static/index.html` do disco a cada request) e estáticos via mount `/static`. Não existe hoje nenhum script AdSense, `ads.txt` ou rota `/ads.txt` (grep por `adsbygoogle|ca-pub|ads.txt`: 0 ocorrências, verificado).

## TO BE — Componentes propostos

```mermaid
flowchart LR
  Browser["Browser"] -->|"GET /"| GetIndex["get_index (app/main.py:68)"]
  GetIndex -->|"lê do disco"| IndexHtml["app/static/index.html (alterado — T03)"]
  GetIndex -->|"HTMLResponse 200"| Browser
  Browser -->|"GET /ads.txt"| NEW_AdsTxtRoute["rota /ads.txt em app/main.py (novo — T02)"]
  NEW_AdsTxtRoute -->|"lê do disco"| NEW_AdsTxtFile["app/static/ads.txt (novo — T01)"]
  NEW_AdsTxtRoute -->|"200 text/plain linha exata"| Browser
  Browser -->|"GET /static/*"| StaticMount["StaticFiles /static (inalterado)"]
```

Legenda PT-BR: T01 cria `app/static/ads.txt` (fonte da verdade versionada); T02 adiciona a rota dedicada `GET /ads.txt` em `app/main.py` servindo esse arquivo como `PlainTextResponse` (rota dedicada não conflita com mount `/static`, rota `/` explícita nem `/api/*`); T03 altera `app/static/index.html` inserindo o script AdSense exatamente 1× como última tag do `<head>`. `get_index` e o mount permanecem inalterados — o HTML é estático e versionado, então a idempotência é garantida por teste (T04), não por lógica em runtime. T06 leva o conjunto à VPS por trás do Caddy.

## Tasks

### T01 — Criar `app/static/ads.txt`
- **Files**: `app/static/ads.txt` (novo)
- **Change**: criar o arquivo com exatamente uma linha: `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0` (com quebra de linha final). Conteúdo versionado no repositório como fonte da verdade.
- **Covers**: RF-01, CT-01
- **Tests**: `tests/test_api.py` — ver T04 (caso `test_ads_txt_endpoint_returns_exact_line`).
- **Risk**: Low — arquivo novo, sem código.
- **Dependencies**: none

### T02 — Adicionar rota `GET /ads.txt` em `app/main.py`
- **Files**: `app/main.py`
- **Change**: adicionar handler assíncrono `@app.get("/ads.txt")` que lê `app/static/ads.txt` (caminho via `STATIC_DIR`, já definido em `app/main.py:63`) e retorna `PlainTextResponse` com a linha exata (a rota serve o arquivo lido do disco; fallback opcional para a linha inline se o arquivo sumir — decisão FLEXIBLE). Sem autenticação. Importar `PlainTextResponse` de `fastapi.responses` (já importam `FileResponse, HTMLResponse` em `app/main.py:7`). Posicionar a rota em qualquer ponto do módulo — a rota `/` é explícita e o mount é `/static`, sem captura de `/ads.txt`.
- **Covers**: RF-01, RF-02, CT-01
- **Tests**: `tests/test_api.py` — ver T04.
- **Risk**: Low — rota nova e isolada; nenhum endpoint existente é tocado.
- **Dependencies**: T01

### T03 — Inserir script AdSense no `<head>` de `app/static/index.html`
- **Files**: `app/static/index.html`
- **Change**: inserir exatamente uma vez, como última tag do `<head>` (após o `</style>` da linha 13), o bloco: `<!-- Google AdSense - verificação de propriedade -->` seguido de `<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2371359565933407" crossorigin="anonymous"></script>`. Nenhuma alteração no `<body>` (diff do `<body>` vazio — UI-02/RNF-01). Sem nenhuma tag `<ins class="adsbygoogle">`.
- **Covers**: RF-03, UI-01, UI-02, RNF-01, CT-02
- **Tests**: `tests/test_api.py` — ver T04.
- **Risk**: Low — HTML estático versionado; idempotência garantida por teste, não por lógica runtime.
- **Dependencies**: none

### T04 — Novos testes de verificação AdSense
- **Files**: `tests/test_api.py`
- **Change**: adicionar 4 testes seguindo as convenções existentes (`@pytest.mark.anyio`, `AsyncClient(transport=ASGITransport(app=app))` — padrão de `test_get_root_serves_html` em `tests/test_api.py:22-28`):
  - `test_ads_txt_endpoint_returns_exact_line` — `GET /ads.txt` → 200, `text/plain` no content-type, corpo contendo exatamente `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0` (RF-01, RF-02, CT-01; requisição sem headers de autenticação);
  - `test_ads_script_present_once_in_head` — `GET /` → HTML em que a substring `adsbygoogle.js?client=ca-pub-2371359565933407` ocorre exatamente 1 vez e a tag com `async` e `crossorigin="anonymous"` está dentro de `<head>...</head>` (RF-03, UI-01, CT-02);
  - `test_no_visible_ad_blocks` — `GET /` → HTML não contém `<ins` com classe `adsbygoogle` (UI-02);
  - `test_body_unchanged_by_ads_verification` — comparar o `<body>` do HTML servido contra o estado pré-feature (fixture/constante do `<body>` atual) para garantir diff vazio (UI-02, RNF-01).
- **Covers**: RF-01, RF-02, RF-03, UI-01, UI-02, CT-01, CT-02, RNF-01
- **Tests**: `tests/test_api.py` — estes são os testes.
- **Risk**: Low — testes novos, nenhum teste preexistente alterado (extensões apenas aditivas).
- **Dependencies**: T02, T03

### T05 — Rodar suíte pytest completa + listar arquivos alterados
- **Files**: nenhum (validação); relatório no retorno da sessão.
- **Change**: executar `pytest` no repo — exit code `0`, 39 testes preexistentes (`tests/test_api.py` + `tests/test_downloader.py`) + 4 novos = 43 passando, 0 falhas. Em seguida, produzir a lista de arquivos alterados (`git status --short` / `git diff --stat`) e reportá-la — requisito explícito da descrição original ("ao final, rode os testes e liste os arquivos alterados").
- **Covers**: RNF-02, RF-03 (validação indireta da idempotência via T04)
- **Tests**: execução da suíte completa.
- **Risk**: Low — se algum teste preexistente falhar, corrigir antes de prosseguir (não prosseguir para deploy).
- **Dependencies**: T04

### T06 — Deploy na VPS `baixa-vps` + verificação em produção
- **Files**: nenhum arquivo do repo (operação de release na VPS).
- **Change**: mesmo fluxo da feature anterior (`corrigir-baixa-musicas-na-vps`): SSH em `baixa-vps` (root@2.24.101.80, chave configurada), `git pull` em `/opt/projects/baixa-music`, restart do uvicorn (atrás do Caddy). Smoke test pós-deploy: `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` → `200`, e `curl -s https://baixa.lgfsoft.com.br/ads.txt` contém a linha exata; adicionalmente verificar que `https://baixa.lgfsoft.com.br/` serve o HTML com o script 1×.
- **Covers**: RF-04, RF-01 (produção), CT-01 (produção)
- **Tests**: smoke test `curl` em produção (acima).
- **Risk**: Medium — produção; se o Caddy não encaminhar `/ads.txt` ao backend (config de proxy seletivo), o `curl` retornará erro de gateway — mitigação abaixo.
- **Dependencies**: T05

## Execution Phases
| Phase | Tasks | Parallel-safe? |
|-------|-------|----------------|
| 1 — Implementação local + testes | T01, T02, T03, T04, T05 | Não — cadeia com dependências no mesmo arquivo de testes; sequencial |
| 2 — Deploy VPS + verificação produção | T06 | Não — fase única |

(T01 e T03 são paraleláveis entre si, mas tocam a mesma feature mínima e compartilham a suíte — mantidos em uma fase sequencial pela economia de coordenação.)

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| Rota `/ads.txt` não alcançável em produção (Caddy com proxy seletivo que não cobre o path) | RF-04 falha em produção | Verificar config do Caddy na VPS antes do restart; o Caddy já encaminha `/` ao uvicorn, então `/ads.txt` deve seguir o mesmo proxy — confirmar com o smoke test `curl` | `git revert` na VPS + restart do uvicorn; remoção da rota não afeta demais endpoints |
| Script AdSense duplicado no HTML (edição manual repetida) | Viola RF-03/UI-01 | HTML é estático e versionado; teste `test_ads_script_present_once_in_head` falha se contagem ≠ 1 | Remover a ocorrência extra; nenhum estado runtime envolvido |
| Script no `<head>` afetar renderização/carregamento | UX da página pública | Tag com `async` (RNF-01) — não bloqueia render; `<body>` inalterado (teste T04) | Remover a tag do `<head>` |
| Deploy quebra serviço em produção | Site público fora | Deploy é pull + restart (fluxo já validado na feature anterior); testes verdes antes (T05) | `git revert` para commit anterior na VPS + restart |

## Open Questions
- ⚠️ **Architecture references: missing** — o plano foi construído apenas a partir da leitura direta do código (`app/main.py`, `app/static/index.html`, `tests/`), sem árvore de arquitetura (sem `AGENTS.md`, `docs/agents/`, `.github/copilot-instructions.md`). Decisão registrada no SPEC (v1.1, linha 10) e definitiva para esta feature. Plano **não é architecture-validated**.
- (Nenhuma ambiguidade bloqueante — os 4 RFs, 2 UIs, 2 CTs e 2 RNFs do SPEC estão integralmente cobertos por T01–T06.)

## Assumptions
- A rota dedicada `@app.get("/ads.txt")` + arquivo físico `app/static/ads.txt` é a implementação escolhida (sugestão FLEXIBLE do SPEC; rota dedicada tem precedência sobre mounts e funciona identicamente atrás do Caddy). [Verificado: `app/main.py:66` mount é `/static` apenas; `:68` rota `/` explícita — sem conflito]
- `PlainTextResponse` do FastAPI/Starlette usa `media_type="text/plain; charset=utf-8"` por padrão, satisfazendo CT-01. [UNVERIFIED — confirmar no teste T04 via assert do content-type]
- O Caddy na VPS encaminha todo o tráfego do domínio ao uvicorn (mesmo comportamento que serve `/` hoje), logo `/ads.txt` será coberto automaticamente. [UNVERIFIED — o smoke test de T06 valida em produção; inspeção do Caddyfile é a verificação]
- Contagem de testes preexistentes é 39 (SPEC, verificado via `tests/test_api.py` + `tests/test_downloader.py`); após T04 serão 43. [Verificado no SPEC e no grep dos arquivos de teste]
- Fluxo de deploy (pull + restart uvicorn) é o mesmo validado na feature anterior `corrigir-baixa-musicas-na-vps` (git log `6d9f0d6 feat(phase-7): Validação final VPS + local`).