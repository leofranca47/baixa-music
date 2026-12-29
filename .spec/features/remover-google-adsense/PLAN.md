# Implementation Plan

## Request Summary
- Objective: Reverter completamente a feature `verificacao-google-adsense` — remover o script AdSense do `<head>` de `app/static/index.html`, a rota `GET /ads.txt` + constante `ADS_TXT_LINE` + import `PlainTextResponse` de `app/main.py`, o arquivo `app/static/ads.txt`, os 4 testes AdSense + 3 constantes + helper `_extract_body` de `tests/test_api.py`, e o diretório histórico `.spec/features/verificacao-google-adsense/` — com suíte verde (39 testes), grep limpo, caches removidos, evidence final e produção limpa na VPS `baixa-vps`.
- Scope: in — remoção completa + testes + caches + evidence + deploy VPS + smoke tests de produção; out — `docs/` e `AGENTS.md` (não-rastreados), rotas `/api/*`, Caddy, `requirements.txt`, `pytest.ini` (RNF-03: byte-idênticos).
- Tier: standard
- Architecture references (PRESENTES, lidos e citados): `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md`
- Contracts: nenhum emitido — CT-01 é **remoção** de contrato HTTP interno (`GET /ads.txt` → 404), sem interface nova; sem artefato OpenAPI/gRPC/AsyncAPI.

### Regras de arquitetura que governam este plano (fontes nomeadas)
- `AGENTS.md` (raiz): uvicorn **sempre 1 worker** (task store `active_downloads` em memória, `app/main.py:49`) — aplicável ao restart na VPS (T09); todo bug fix/feature passa pelo `pytest` antes de declarar pronto (T07); mensagens do app em pt-BR; mudanças mínimas e cirúrgicas (nenhum refactor paralelo).
- `docs/agents/architecture.md`: SPA servida pelo próprio backend — `get_index` lê `app/static/index.html` do disco a cada request (`app/main.py:82-89`), mount `/static` em `app/main.py:66`; monolito sem camadas de repositório/serviço (remoção é direta nos arquivos, sem superfície indireta).
- `docs/agents/domain_rules.md`: stderr técnico nunca vai para a resposta HTTP; `FRIENDLY_ERROR_MESSAGE` é a única `error_message` de cliente — regra inviolável e **não afetada** por esta remoção (nenhuma rota `/api/*` muda).

## AS IS — Componentes impactados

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

Legenda PT-BR: estado atual verificado no código nesta sessão — a home é servida por `get_index` lendo `app/static/index.html` (script AdSense nas linhas 14-15, confirmado); `GET /ads.txt` é atendido por `get_ads_txt` (rota + `ADS_TXT_LINE` + `PlainTextResponse` confirmados em `app/main.py:7,68-79`); `app/static/ads.txt` existe e está rastreado (conteúdo da linha `google.com, pub-2371359565933407` confirmado); `tests/test_api.py` tem 30 testes (26 + 4 AdSense, constantes nas linhas 30-33 e `_extract_body` nas 36-38 confirmados). O nó Caddy está marcado `?` porque o encaminhamento em produção não é inspecionável neste repositório.

## TO BE — Componentes propostos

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

Legenda PT-BR: T02 altera `app/static/index.html` (remove comentário + script das linhas 14-15 — RF-01, UI-01); T03 remove de `app/main.py` a rota `get_ads_txt`, a constante `ADS_TXT_LINE` e o import `PlainTextResponse` (RF-02, CT-01); T04 remove `app/static/ads.txt` do disco e do índice (RF-03); T05 limpa `tests/test_api.py` (RF-05); T06 deleta o diretório histórico `.spec/features/verificacao-google-adsense/` (RF-08); T09 e T10 executam o deploy na VPS e a verificação de produção (RF-06). `get_index`, mount `/static` e todas as rotas `/api/*` permanecem inalterados.

## Tasks

### T01 — Capturar estado pré-remoção (baseline e snapshot do body)
- **Files**: `.spec/features/remover-google-adsense/evidence/estado-pre-remocao.md` (novo)
- **Change**: Antes de qualquer edição: (a) salvar o trecho `<body>...</html>` atual de `app/static/index.html` (via `html[html.index("<body"):]`) em evidence — insumo da comparação byte-idêntica de UI-01 em T08; (b) rodar `.venv/bin/pytest --collect-only -q` e registrar o total (esperado 43 = 30 `test_api.py` + 13 `test_downloader.py`); (c) registrar o `git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md` atual como baseline de RF-04; (d) registrar `sha256sum requirements.txt pytest.ini` como baseline de RNF-03.
- **Covers**: RF-04, RNF-03, UI-01 (insumo)
- **Tests**: comando `--collect-only` documentado em evidence — nenhuma suíte executada ainda (remoções ainda não começaram)
- **Risk**: Low — apenas leitura e gravação em `.spec/`
- **Dependencies**: none

### T02 — Remover o script AdSense do head de app/static/index.html
- **Files**: `app/static/index.html`
- **Change**: Deletar as linhas 14-15 (`<!-- Google AdSense - verificação de propriedade -->` e `<script async src="https://pagead2.googlesyndication.com/...ca-pub-2371359565933407" crossorigin="anonymous"></script>`). O `<head>` passa a terminar em `</style>` seguido direto de `</head>`. Nenhum outro byte do arquivo muda — o trecho `<body>...</html>` fica byte-idêntico (UI-01, comparado em T08).
- **Covers**: RF-01, UI-01, CT-01 (home limpa)
- **Tests**: verificação em T07 (grep limpo) — suíte final em T07/T08; `GET /` sem `googlesyndication` confirmado via check one-off em T07 (não pode haver teste novo: contagem fixada em 39 por RF-05)
- **Risk**: Low — remoção de 2 linhas isoladas no `<head>`; rollback via `git checkout -- app/static/index.html`
- **Dependencies**: T01 (snapshot do body deve existir antes da edição)

### T03 — Remover rota GET /ads.txt, constante ADS_TXT_LINE e import PlainTextResponse de app/main.py
- **Files**: `app/main.py`
- **Change**: Deletar o bloco `ADS_TXT_LINE = ...` (`app/main.py:68`) e o handler `get_ads_txt` com o decorator `@app.get("/ads.txt", ...)` (`app/main.py:71-79`); remover `PlainTextResponse` do import de `fastapi.responses` (`app/main.py:7` — única ocorrência do símbolo no módulo após a remoção, verificado), deixando `from fastapi.responses import FileResponse, HTMLResponse`. Nenhuma outra rota, handler ou constante é tocada (mudança mínima — `AGENTS.md`).
- **Covers**: RF-02, CT-01
- **Tests**: check one-off em T07: `python -c` com `AsyncClient(transport=ASGITransport(app=app))` → `GET /ads.txt` retorna 404 com corpo `{"detail":"Not Found"}` (CT-01); suíte final 39/39 em T07
- **Risk**: Medium — edita o módulo central do monolito; mitigada pela suíte existente que cobre todas as rotas `/api/*` e `GET /`; rollback via `git checkout -- app/main.py`
- **Dependencies**: none

### T04 — Deletar app/static/ads.txt do disco e do índice git
- **Files**: `app/static/ads.txt` (deletado)
- **Change**: `git rm app/static/ads.txt` (não apenas deletar do disco — reflete a deleção do arquivo rastreado no índice, conforme sugestão FLEXIBLE do SPEC). Confirmação: `git ls-files app/static/ads.txt` vazio e `git status --porcelain` mostra `D  app/static/ads.txt`.
- **Covers**: RF-03
- **Tests**: `git status --porcelain` + `git ls-files` documentados em T08 (evidence final)
- **Risk**: Low — arquivo estático isolado, sem importadores (a rota que o lia é removida em T03); rollback via `git checkout HEAD -- app/static/ads.txt`
- **Dependencies**: T03 (a rota que lê o arquivo deve ser removida junto; ordem interna da fase já garante sequência)

### T05 — Remover os 4 testes AdSense + 3 constantes + helper _extract_body de tests/test_api.py
- **Files**: `tests/test_api.py`
- **Change**: Deletar as constantes `ADS_TXT_LINE`, `ADS_SCRIPT_CLIENT`, `PRE_FEATURE_BODY_SHA256` (linhas 30-33) e o helper `_extract_body` (linhas 36-38, usado apenas pelo teste removido — verificado); deletar os testes `test_ads_txt_endpoint_returns_exact_line`, `test_ads_script_present_once_in_head`, `test_no_visible_ad_blocks`, `test_body_unchanged_by_ads_verification` (linhas 41-95 com decorators `@pytest.mark.anyio`). Nenhum outro teste é tocado — o arquivo passa de 30 para 26 testes. A garantia de `<body>` inalterado migra para UI-01/T08 (comparação direta antes/depois em evidence).
- **Covers**: RF-05, UI-01 (migração da garantia), RNF-01 (insumo)
- **Tests**: `.venv/bin/pytest tests/test_api.py --collect-only -q` → 26 testes; suíte completa em T07 → 39 coletados, 0 falhas
- **Risk**: Low — remoção autônoma de bloco contíguo; rollback via `git checkout -- tests/test_api.py`
- **Dependencies**: T03 (com a rota removida, os testes antigos falhariam de qualquer forma; remover juntos mantém a suíte verde)

### T06 — Deletar o diretório histórico .spec/features/verificacao-google-adsense/
- **Files**: `.spec/features/verificacao-google-adsense/` (deletado — 4 arquivos rastreados: `SPEC.md`, `PLAN.md`, `PHASES.md`, `.handoff/description.md`)
- **Change**: `git rm -r .spec/features/verificacao-google-adsense/` — housekeeping da decisão 2026-12-29; histórico preservado no git (nada é perdido permanentemente). Confirmar: diretório ausente no disco e `git ls-files .spec/features/verificacao-google-adsense/` vazio.
- **Covers**: RF-08
- **Tests**: `git ls-files` + ausência no disco documentados em T08 (evidence final)
- **Risk**: Low — diretório de planejamento, sem consumidor em código; rollback via `git checkout HEAD -- .spec/features/verificacao-google-adsense/`
- **Dependencies**: none

### T07 — Verificação de resíduos, suíte verde e limpeza de caches
- **Files**: nenhum arquivo de aplicação — verificação apenas (evidence gravado em T08)
- **Change**: Executar na ordem: (a) `git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md` → deve retornar 0 linhas (RF-04; baseline de T01 tinha ~10); (b) check one-off CT-01: `GET /ads.txt` via `ASGITransport` → 404 `{"detail":"Not Found"}` e `GET /` → 200 sem `googlesyndication`/`ca-pub-2371359565933407`; (c) `.venv/bin/pytest` → **39 testes coletados, 0 falhas, 0 erros, 0 pulados** (RNF-01); (d) `sha256sum requirements.txt pytest.ini` idêntico ao baseline de T01 (RNF-03); (e) após a última execução da suíte, remover `.pytest_cache/`, `app/__pycache__/`, `tests/__pycache__/` (RNF-02 — todos existem hoje, verificado).
- **Covers**: RF-04, RNF-01, RNF-02, RNF-03, RF-01 (verificação), RF-02 (verificação), CT-01 (verificação)
- **Tests**: `.venv/bin/pytest` (39/39) é o próprio teste; outputs do grep e checks registrados em T08
- **Risk**: Low — somente leitura e limpeza de caches não-rastreados; se a contagem não for 39, parar e investigar drift antes do evidence (risco de contagem tratado em Risks)
- **Dependencies**: T02, T03, T04, T05, T06

### T08 — Evidence final: lista de arquivos alterados/removidos + comparação do body
- **Files**: `.spec/features/remover-google-adsense/evidence/validacao-final.md` (novo)
- **Change**: Gravar (a) `git status --porcelain` completo da mudança — deve conter exatamente: `M app/main.py`, `M app/static/index.html`, `M tests/test_api.py`, `D app/static/ads.txt`, `D .spec/features/verificacao-google-adsense/...` (4 arquivos) — nenhuma outra entrada (RF-07); (b) comparação direta do trecho `<body>...</html>` pós-remoção (T02) contra o snapshot de T01 — byte-idêntica (UI-01); (c) outputs do grep limpo e da suíte 39/39 de T07 (RF-04, RNF-01); (d) registro de que nenhum elemento `<ins>` existe no HTML (UI-01); (e) hashes de `requirements.txt`/`pytest.ini` (RNF-03). Formato: mesmo padrão de evidence das features anteriores.
- **Covers**: RF-07, UI-01, RF-04 (registro), RNF-01 (registro), RNF-03 (registro)
- **Tests**: congruência entre o evidence e o `git status --porcelain` real é a própria AC verificável
- **Risk**: Low — apenas documentação
- **Dependencies**: T07

### T09 — Deploy na VPS baixa-vps: git pull + restart uvicorn (1 worker)
- **Files**: nenhum arquivo do repo — operação remota em `/opt/projects/baixa-music` (VPS `root@2.24.101.80`)
- **Change**: Após commit/push da mudança local: SSH em `baixa-vps`, `cd /opt/projects/baixa-music`, `git pull`; restart do serviço uvicorn **via systemd unit existente** — obrigatoriamente **1 worker** (task store `active_downloads` é em memória, `app/main.py:49`; `AGENTS.md`: múltiplos workers quebram o endpoint de status). Confirmar com `systemctl status`/journal que subiu com 1 worker e sem erro de import (a remoção de `PlainTextResponse` seria pega aqui se algo fugisse).
- **Covers**: RF-06 (metade operacional)
- **Tests**: `systemctl status` + linhas de startup no journal; smoke tests HTTP em T10
- **Risk**: Medium — mudança em produção; mitigada: a suíte 39/39 (T07) validou o código antes; rollback: `git revert` do commit + `git pull` + restart na VPS
- **Dependencies**: T08 (evidence local completo antes de tocar produção)

### T10 — Smoke tests de produção (https://baixa.lgfsoft.com.br)
- **Files**: nenhum — verificação via `curl` contra produção; resultado registrado em `.spec/features/remover-google-adsense/evidence/validacao-final.md`
- **Change**: (a) `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` → **404**; (b) `curl -s https://baixa.lgfsoft.com.br/ | grep -ciE "googlesyndication|ca-pub-2371359565933407"` → **0**; (c) `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/` → 200; (d) na VPS: `test ! -f /opt/projects/baixa-music/app/static/ads.txt` → verdadeiro. Se (a) não der 404, inspecionar o Caddyfile por regra seletiva para `/ads.txt` (não verificável neste repositório — risco R3). Registrar tudo no evidence de T08.
- **Covers**: RF-06, CT-01 (verificação em produção)
- **Tests**: os próprios comandos `curl`/`test` acima — ACs binárias do SPEC
- **Risk**: Medium — dependência do comportamento do Caddy (R3); rollback: sem rollback de aplicação necessário (o lado do app está correto); se houver regra Caddy específica, removê-la no servidor é correção de infra fora do escopo RIGID
- **Dependencies**: T09

## Execution Phases
| Phase | Tasks | Parallel-safe? |
|-------|-------|----------------|
| 1 — Remoção local, testes e evidence | T01, T02, T03, T04, T05, T06, T07, T08 | Parcial — T02–T06 tocam arquivos distintos (paralelos entre si após T01); T07–T08 estritamente sequenciais após todos |
| 2 — Deploy VPS e verificação de produção | T09, T10 | Não — T10 depende do restart de T09 |

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| R1 — Edição acidental além do bloco AdSense em `app/main.py` (módulo central do monolito) | Todas as rotas `/api/*` e `GET /` | Mudança mínima e cirúrgica (`AGENTS.md`); suíte 39/39 em T07 cobre todas as rotas existentes; diff review de 3 hunks isolados | `git checkout -- app/main.py` |
| R2 — Contagem de testes ≠ 39 (drift desde o SPEC) | Suíte/RF-05/RNF-01 | Baseline `--collect-only` em T01 (esperado 43) antes de qualquer edição; se o total diferir, parar e reconciliar antes de prosseguir | n/a (verificação, não mutação) |
| R3 — Caddy com regra seletiva para `/ads.txt` na VPS (não inspecionável neste repo) | Smoke test (a) de T10 pode não dar 404 | SPEC FLEXIBLE prevê: se falhar, inspecionar o Caddyfile na VPS; o lado do app está correto independente disso | Correção de infra no servidor (fora do escopo RIGID); sem rollback de aplicação |
| R4 — Restart do uvicorn com >1 worker na VPS (quebra o endpoint de status — task store em memória) | Produção inteira (`/api/status/*`) | Restart **via systemd unit existente** (já roda 1 worker); `AGENTS.md` marca como "Never"; verificar worker count no journal pós-restart (T09) | Reiniciar via unit correta; código do app intacto |
| R5 — Deleção do diretório histórico `.spec/features/verificacao-google-adsense/` remove planejamento antigo | Consulta a decisões da feature passada | Histórico preservado no git (RF-08); decisão explícita do desenvolvedor 2026-12-29 | `git checkout HEAD -- .spec/features/verificacao-google-adsense/` |
| R6 — Deploy leva produção a estado quebrado | https://baixa.lgfsoft.com.br | Suíte 39/39 verde (T07) + evidence (T08) como gate antes do deploy; smoke tests binários em T10 | Na VPS: `git revert <commit>` + `git pull` + restart do serviço |

## Open Questions
- Nenhuma bloqueante — a discrepância de escopo do grep (RF-04) e a deleção do histórico antigo (RF-08) foram resolvidas por decisão do desenvolvedor em 2026-12-29 e estão consolidadas no SPEC v1.1.

## Assumptions
- O systemd unit na VPS `baixa-vps` já roda uvicorn com 1 worker e restart via `systemctl restart` preserva essa configuração (declarado no handoff/description; **[UNVERIFIED]** neste repositório — confirmar no journal em T09).
- O Caddy na VPS encaminha todo o tráfego de `baixa.lgfsoft.com.br` ao uvicorn sem regra seletiva para `/ads.txt` (SPEC FLEXIBLE; **[UNVERIFIED]** — tratado pelo risco R3 e pelo plano de contingência em T10).
- O commit da mudança local será feito (e push enviado) entre T08 e T09 para que o `git pull` na VPS tenha o que puxar (fluxo da feature anterior; **[UNVERIFIED]** — sem remote inspecionado nesta sessão).
- Baseline atual: 43 testes coletados, 30 em `tests/test_api.py` (contagem `def test_` confirmada nesta sessão) e 13 em `tests/test_downloader.py` (AGENTS.md).
- `PlainTextResponse` não tem outra ocorrência em `app/` além de `main.py:7,71,79` (confirmado via grep nesta sessão).