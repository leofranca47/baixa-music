# Phases: remover-google-adsense

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/remover-google-adsense/PHASES.md`.

## Phase 1: Remoção local, testes e evidence

Antes de implementar, leia:
1. `.spec/features/remover-google-adsense/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-google-adsense/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Capturar estado pré-remoção (baseline e snapshot do body)
      Arquivos: `.spec/features/remover-google-adsense/evidence/estado-pre-remocao.md`
      Mudança: Antes de qualquer edição, salvar o trecho `<body>...</html>` atual de `app/static/index.html` em evidence (insumo de UI-01); registrar `.venv/bin/pytest --collect-only -q` (esperado 43), o output do `git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md` (baseline de RF-04) e `sha256sum requirements.txt pytest.ini` (baseline de RNF-03).
      Cobre: RF-04, RNF-03, UI-01
      Acceptance criteria: arquivo `evidence/estado-pre-remocao.md` existe e contém o snapshot do `<body>`, a contagem 43 do collect-only, o grep baseline e os hashes de `requirements.txt`/`pytest.ini`
      Testes: `.venv/bin/pytest --collect-only -q` — total 43 (30 test_api + 13 test_downloader) registrado
- [ ] T02 — Remover o script AdSense do head de app/static/index.html
      Arquivos: `app/static/index.html`
      Mudança: Deletar as linhas 14-15 (comentário `<!-- Google AdSense - verificação de propriedade -->` e `<script async src="https://pagead2.googlesyndication.com/...ca-pub-2371359565933407" ...></script>`); o `<head>` termina em `</style>` seguido de `</head>`; nenhum outro byte muda.
      Cobre: RF-01, UI-01, CT-01
      Acceptance criteria: `app/static/index.html` não contém `googlesyndication` nem `ca-pub-2371359565933407`; o trecho `<body>...</html>` é byte-idêntico ao snapshot de T01
      Testes: verificação de grep e comparação de body em T07/T08 — sem teste novo (contagem fixada em 39 por RF-05)
- [ ] T03 — Remover rota GET /ads.txt, constante ADS_TXT_LINE e import PlainTextResponse de app/main.py
      Arquivos: `app/main.py`
      Mudança: Deletar `ADS_TXT_LINE` (linha 68) e o handler `get_ads_txt` com decorator `@app.get("/ads.txt", ...)` (linhas 71-79); remover `PlainTextResponse` do import `from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse` (linha 7); nenhuma outra rota tocada.
      Cobre: RF-02, CT-01
      Acceptance criteria: `app/main.py` não contém `ADS_TXT_LINE`, `get_ads_txt`, `@app.get("/ads.txt")` nem `PlainTextResponse`; `GET /ads.txt` via `ASGITransport` retorna 404
      Testes: check one-off com `AsyncClient(transport=ASGITransport(app=app))` → status 404, corpo `{"detail":"Not Found"}` (verificado em T07)
- [ ] T04 — Deletar app/static/ads.txt do disco e do índice git
      Arquivos: `app/static/ads.txt`
      Mudança: `git rm app/static/ads.txt` (reflete a deleção do arquivo rastreado no índice).
      Cobre: RF-03
      Acceptance criteria: `app/static/ads.txt` não existe no disco e `git ls-files app/static/ads.txt` retorna vazio (`D` no `git status`)
      Testes: `git ls-files app/static/ads.txt` — saída vazia (registrado em T08)
- [ ] T05 — Remover os 4 testes AdSense + 3 constantes + helper _extract_body de tests/test_api.py
      Arquivos: `tests/test_api.py`
      Mudança: Deletar as constantes `ADS_TXT_LINE`, `ADS_SCRIPT_CLIENT`, `PRE_FEATURE_BODY_SHA256` (linhas 30-33), o helper `_extract_body` (linhas 36-38) e os testes `test_ads_txt_endpoint_returns_exact_line`, `test_ads_script_present_once_in_head`, `test_no_visible_ad_blocks`, `test_body_unchanged_by_ads_verification` (linhas 41-95); nenhum outro teste tocado — a garantia de `<body>` inalterado migra para UI-01/T08.
      Cobre: RF-05, UI-01, RNF-01
      Acceptance criteria: `tests/test_api.py` não contém nenhum dos 4 nomes de teste, as 3 constantes nem `_extract_body`; `.venv/bin/pytest tests/test_api.py --collect-only -q` coleta 26 testes
      Testes: `.venv/bin/pytest` — suíte completa com 39 coletados e 0 falhas (executada em T07)
- [ ] T06 — Deletar o diretório histórico .spec/features/verificacao-google-adsense/
      Arquivos: `.spec/features/verificacao-google-adsense/` (deletado — 4 arquivos rastreados)
      Mudança: `git rm -r .spec/features/verificacao-google-adsense/` (housekeeping, decisão 2026-12-29; histórico preservado no git).
      Cobre: RF-08
      Acceptance criteria: o diretório não existe no disco e `git ls-files .spec/features/verificacao-google-adsense/` retorna vazio
      Testes: `git ls-files .spec/features/verificacao-google-adsense/` — saída vazia (registrado em T08)
- [ ] T07 — Verificação de resíduos, suíte verde e limpeza de caches
      Arquivos: nenhum arquivo de aplicação (verificação apenas; outputs gravados em T08)
      Mudança: (a) `git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md` → 0 linhas; (b) check one-off CT-01: `GET /ads.txt` via ASGITransport → 404 e `GET /` → 200 sem `googlesyndication`/`ca-pub-2371359565933407`; (c) `.venv/bin/pytest` → 39 coletados, 0 falhas/erros/pulos; (d) `sha256sum requirements.txt pytest.ini` idêntico ao baseline T01; (e) remover `.pytest_cache/`, `app/__pycache__/`, `tests/__pycache__/` após a última execução.
      Cobre: RF-04, RF-01, RF-02, CT-01, RNF-01, RNF-02, RNF-03
      Acceptance criteria: grep retorna 0 linhas; suíte finaliza 39/39; hashes de `requirements.txt`/`pytest.ini` idênticos ao baseline; os 3 diretórios de cache ausentes no estado final
      Testes: `.venv/bin/pytest` — 39 passed, 0 failed, 0 errors, 0 skipped
- [ ] T08 — Evidence final: lista de arquivos alterados/removidos + comparação do body
      Arquivos: `.spec/features/remover-google-adsense/evidence/validacao-final.md`
      Mudança: Gravar (a) `git status --porcelain` completo — exatamente `M app/main.py`, `M app/static/index.html`, `M tests/test_api.py`, `D app/static/ads.txt`, `D` nos 4 arquivos de `.spec/features/verificacao-google-adsense/` e nada mais; (b) comparação direta do trecho `<body>...</html>` pós-T02 contra o snapshot de T01 (byte-idêntica); (c) outputs do grep limpo e suíte 39/39 de T07; (d) ausência de elemento `<ins>`; (e) hashes de `requirements.txt`/`pytest.ini`.
      Cobre: RF-07, UI-01, RF-04, RNF-01, RNF-03
      Acceptance criteria: o evidence lista cada arquivo alterado/removido e corresponde exatamente ao `git status --porcelain` real; a comparação do `<body>` resulta em strings idênticas
      Testes: congruência evidence ↔ `git status --porcelain` é a própria AC verificável

## Phase 2: Deploy VPS e verificação de produção

Antes de implementar, leia:
1. `.spec/features/remover-google-adsense/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-google-adsense/PLAN.md` — decomposição completa, dependências e riscos
3. `AGENTS.md` — regra Never: uvicorn sempre 1 worker (task store em memória)

- [ ] T09 — Deploy na VPS baixa-vps: git pull + restart uvicorn (1 worker)
      Arquivos: nenhum arquivo do repo — operação remota em `/opt/projects/baixa-music` (VPS `root@2.24.101.80`)
      Mudança: Após commit/push local: SSH em `baixa-vps`, `cd /opt/projects/baixa-music`, `git pull`; restart do serviço uvicorn via systemd unit existente — obrigatoriamente **1 worker**; confirmar via `systemctl status`/journal que subiu sem erro e com 1 worker.
      Cobre: RF-06
      Acceptance criteria: `git pull` na VPS aplicou o commit da remoção; serviço uvicorn ativo com 1 worker (journal sem erro de import); `systemctl status` mostra running
      Testes: `systemctl status` + linhas de startup no journal; smoke tests HTTP em T10
- [ ] T10 — Smoke tests de produção (https://baixa.lgfsoft.com.br)
      Arquivos: nenhum — verificação via `curl`; resultado registrado em `.spec/features/remover-google-adsense/evidence/validacao-final.md`
      Mudança: (a) `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` → 404; (b) `curl -s https://baixa.lgfsoft.com.br/ | grep -ciE "googlesyndication|ca-pub-2371359565933407"` → 0; (c) `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/` → 200; (d) na VPS: `test ! -f /opt/projects/baixa-music/app/static/ads.txt` → verdadeiro. Se (a) não der 404, inspecionar o Caddyfile por regra seletiva (risco R3 do PLAN).
      Cobre: RF-06, CT-01
      Acceptance criteria: `/ads.txt` responde 404 em produção; corpo da home não contém `googlesyndication` nem `ca-pub-2371359565933407`; home responde 200; `ads.txt` ausente em `/opt/projects/baixa-music/app/static/`
      Testes: os próprios comandos `curl`/`test` acima — ACs binárias do SPEC