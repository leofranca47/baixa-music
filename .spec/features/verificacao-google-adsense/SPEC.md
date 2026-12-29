# SPEC: verificacao-google-adsense

## Metadata
- Source: developer description via /plan (`.spec/features/verificacao-google-adsense/.handoff/description.md`)
- Service: baixa-youtube (FastAPI + frontend estático single-page)
- Tier: standard
- Version: 1.1
- Architecture references: missing

> [RESOLVED 2026-12-29] Developer decided at the architecture gate to proceed without architecture guidance — no /ai-context run. Repo has no AGENTS.md, docs/agents/, or .github/copilot-instructions.md. Same decision as the previous feature (corrigir-baixa-musicas-na-vps). Final for this feature.

## Context
O site público do Baixa YouTube é uma única página servida por `GET /` (`app/main.py:68-75`, verificado), que lê `app/static/index.html` (verificado) e o retorna como `HTMLResponse` — este arquivo é o "layout principal" e a única página pública do app. Arquivos estáticos são expostos via mount `/static` (`app/main.py:66`, verificado). Não existe hoje nenhum código AdSense no repositório (grep por `adsbygoogle|ca-pub|ads.txt`: 0 ocorrências).

O objetivo é inserir a **verificação de propriedade** do Google AdSense: (a) o script oficial no `<head>` da página pública e (b) o arquivo `ads.txt` acessível na raiz pública. Sem blocos de anúncio visíveis — apenas verificação. Como o app aceita upload de cookies (`POST /api/cookies`, verificado em `app/main.py:165-175`) e o HTML é lido do disco a cada request, a inserção do script deve ser idempotente (nunca duplicar). Em produção (VPS `baixa-vps`, uvicorn atrás de Caddy), `/ads.txt` deve responder `200` em `https://baixa.lgfsoft.com.br/ads.txt`.

## AS IS — Estado atual

```mermaid
flowchart LR
  Browser["Browser"] -->|"GET /"| GetIndex["get_index<br/>(app/main.py:68)"]
  GetIndex -->|"lê do disco"| IndexHtml["app/static/index.html"]
  GetIndex -->|"HTMLResponse 200"| Browser
  Browser -->|"GET /static/*"| StaticMount["StaticFiles /static<br/>(app/main.py:66)"]
  StaticMount -->|"arquivos"| StaticDir["app/static/"]
```

Diagrama do estado atual: o frontend é uma única página pública (`GET /`), servida por `get_index` a partir de `app/static/index.html`; não há nenhum script AdSense no `<head>` nem rota/arquivo `ads.txt`. Todos os nós foram verificados no código em `app/main.py`.

## TO BE — Estado proposto

```mermaid
flowchart LR
  Browser["Browser"] -->|"GET /"| GetIndex["get_index<br/>(alterado: serve HTML com script)"]
  GetIndex -->|"lê do disco"| IndexHtml["app/static/index.html<br/>(alterado: script AdSense no head, 1x)"]
  GetIndex -->|"HTMLResponse 200"| Browser
  Browser -->|"GET /ads.txt"| NEW_AdsTxt["ads.txt route/handler (novo)"]
  NEW_AdsTxt -->|"200 text/plain<br/>linha exata"| Browser
  Browser -->|"GET /static/*"| StaticMount["StaticFiles /static"]
```

`app/static/index.html` é alterado para incluir o script AdSense exatamente uma vez no `<head>` (realiza UI-01, UI-02, RF-03). O handler `GET /ads.txt` é novo e responde `200 text/plain` com a linha exata tanto local quanto atrás do Caddy na VPS (realiza RF-01, RF-02, RF-04, CT-01). A decisão entre rota FastAPI dedicada vs. mount é sugestão de implementação (FLEXIBLE).

## Scope
- **In**: script de verificação AdSense no `<head>` de `app/static/index.html` (exatamente 1×); `ads.txt` servido em `/ads.txt` (200, linha exata); ausência de blocos de anúncio visíveis; idempotência da inserção; deploy na VPS `baixa-vps` para expor `https://baixa.lgfsoft.com.br/ads.txt`; testes + lista de arquivos alterados.
- **Out**: blocos de anúncio visíveis (`<ins class="adsbygoogle">`), unidades de anúncio, monetização efetiva, alterações nos endpoints `/api/*`, mudanças no fluxo de upload de cookies, analytics adicionais.

## RIGID (Non-Negotiable)

### Functional Requirements
- RF-01 [State-Driven]: Quando o `ads.txt` existir na raiz pública, o sistema deverá servi-lo com a linha exata `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0`.
  - AC: `GET /ads.txt` retorna status `200` e corpo contendo exatamente a linha `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0` (com quebra de linha final opcional).
- RF-02 [State-Driven]: Quando o servidor estiver em execução (local ou VPS atrás do Caddy), o sistema deverá expor `/ads.txt` como rota pública sem autenticação.
  - AC: Requisição `GET /ads.txt` sem headers de autenticação retorna `200` (não `404`/`401`/`403`) no ambiente local de teste.
- RF-03 [Unwanted]: Quando o HTML público for servido, o sistema não deverá conter o script AdSense duplicado — exatamente uma ocorrência.
  - AC: `GET /` retorna HTML em que a substring `adsbygoogle.js?client=ca-pub-2371359565933407` ocorre exatamente 1 vez.
- RF-04 [Event-Driven]: Quando o deploy for executado na VPS `baixa-vps` (app em `/opt/projects/baixa-music`, uvicorn atrás de Caddy), o sistema deverá servir `ads.txt` em produção.
  - AC: Após o deploy, `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` retorna `200` e o corpo contém a linha exata de RF-01.

### UI Requirements
- UI-01 [State-Driven]: Quando a página pública for renderizada, o `<head>` deverá conter o script AdSense exato: `<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2371359565933407" crossorigin="anonymous"></script>` (literal do `app/static/index.html`, verificado como ausente hoje — inserção nova).
  - AC: O HTML servido por `GET /` contém essa tag exata (com `async` e `crossorigin="anonymous"`) dentro de `<head>...</head>`.
- UI-02 [Unwanted]: Quando a página pública for renderizada, o sistema não deverá exibir nenhum bloco de anúncio visível.
  - AC: O HTML servido por `GET /` não contém nenhuma tag `<ins` com classe `adsbygoogle` nem nenhum container de anúncio visível; nenhum elemento novo visível é adicionado ao `<body>` (diff do `<body>` é vazio).

### Contracts
- CT-01: `GET /ads.txt` → `200`, `Content-Type: text/plain; charset=utf-8`, corpo com a linha exata `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0`. Sem autenticação. Válido em dev local e em produção atrás do Caddy.
- CT-02: `GET /` → `200`, `text/html`, `<head>` contendo o script AdSense exatamente 1× (atributos `async`, `src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2371359565933407"`, `crossorigin="anonymous"`).

### Non-Functional Requirements
- RNF-01: O script AdSense deverá ser carregado com o atributo `async`, de forma a não bloquear a renderização da página (nenhum recurso síncrono novo no `<head>`).
  - AC: A tag script contém o atributo `async` e o `<body>` do HTML não sofre alteração de conteúdo.
- RNF-02: Após as mudanças, a suíte pytest existente (39 testes, verificado em `tests/test_api.py` + `tests/test_downloader.py`) deverá passar integralmente, junto com os novos testes desta feature.
  - AC: `pytest` encerra com exit code `0` e nenhum teste preexistente falha (contagem de falhas = 0).

## FLEXIBLE (Implementation Suggestions)
- Expor `/ads.txt` como rota FastAPI dedicada (ex.: `@app.get("/ads.txt")` retornando `PlainTextResponse` lendo o arquivo de `app/static/ads.txt`, ou conteúdo inline) — rota dedicada tem precedência sobre mounts e funciona identicamente atrás do Caddy; alternativa: `StaticFiles` mount na raiz com `html=False`, exigindo cuidado para não capturar `/` e `/api/*` (a rota `/` já é explícita em `app/main.py:68`).
- Criar o arquivo físico `app/static/ads.txt` (fonte da verdade) + rota fina que o sirva, mantendo o conteúdo versionado no repositório.
- Inserir o script como última tag do `<head>` em `app/static/index.html`, após o `<style>`, com comentário HTML `<!-- Google AdSense - verificação de propriedade -->` para rastreabilidade.
- Idempotência: como o HTML é estático e versionado, garantir por teste (contar ocorrências da substring) em vez de lógica em runtime.
- Novos testes em `tests/test_api.py`: `test_get_root_serves_html` (existente, verificado em `tests/test_api.py:23`) pode ser estendido, ou adicionar `test_ads_script_present_once_in_head`, `test_ads_txt_endpoint_returns_exact_line`, `test_no_visible_ad_blocks`.
- Deploy VPS: mesmo fluxo da feature anterior (`corrigir-baixa-musicas-na-vps`) — pull na VPS, restart do uvicorn; `curl` de verificação como smoke test pós-deploy.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | `GET /ads.txt` → 200 com linha exata | Sim |
| RF-02 | `/ads.txt` público sem autenticação (local) | Sim |
| RF-03 | Script AdSense ocorre exatamente 1× no HTML servido | Sim |
| RF-04 | Produção: `https://baixa.lgfsoft.com.br/ads.txt` → 200 pós-deploy | Sim |
| UI-01 | Script exato (`ca-pub-2371359565933407`, `crossorigin="anonymous"`, `async`) dentro do `<head>` | Sim |
| UI-02 | Nenhum bloco de anúncio visível / `<body>` inalterado | Sim |
| CT-01 | Contrato `GET /ads.txt` (200, text/plain, linha exata) | Sim |
| CT-02 | Contrato `GET /` (script 1× no head) | Sim |
| RNF-01 | Script `async`, sem bloqueio de renderização | Sim |
| RNF-02 | pytest exit 0, 0 falhas (39 testes preexistentes + novos) | Sim |

## Distribution by Repo (if multi-repo)
Single repo (baixa-youtube) — não aplicável; deploy na VPS `baixa-vps` é parte do fluxo de release, não um repo separado.