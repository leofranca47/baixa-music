# Phases: verificacao-google-adsense

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/verificacao-google-adsense/PHASES.md`.

## Phase 1: Implementação local + testes

Antes de implementar, leia:
1. `.spec/features/verificacao-google-adsense/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/verificacao-google-adsense/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Criar `app/static/ads.txt`
      Arquivos: `app/static/ads.txt` (novo)
      Mudança: criar o arquivo com exatamente uma linha: `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0` (com quebra de linha final), versionado no repositório como fonte da verdade.
      Cobre: RF-01, CT-01
      Acceptance criteria: o arquivo `app/static/ads.txt` existe e seu conteúdo é exatamente a linha `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0` (quebra de linha final opcional).
      Testes: `tests/test_api.py` — coberto por `test_ads_txt_endpoint_returns_exact_line` (T04).
- [ ] T02 — Adicionar rota `GET /ads.txt` em `app/main.py`
      Arquivos: `app/main.py`
      Mudança: adicionar handler `@app.get("/ads.txt")` que lê `app/static/ads.txt` via `STATIC_DIR` (definido em `app/main.py:63`) e retorna `PlainTextResponse` com a linha exata, sem autenticação; importar `PlainTextResponse` de `fastapi.responses`.
      Cobre: RF-01, RF-02, CT-01
      Acceptance criteria: `GET /ads.txt` (sem headers de autenticação, via ASGITransport) retorna status 200 com content-type `text/plain` e corpo contendo exatamente a linha `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0`; nenhum endpoint existente é alterado.
      Testes: `tests/test_api.py` — `test_ads_txt_endpoint_returns_exact_line` (T04).
- [ ] T03 — Inserir script AdSense no `<head>` de `app/static/index.html`
      Arquivos: `app/static/index.html`
      Mudança: inserir exatamente 1×, como última tag do `<head>` (após o `</style>` da linha 13), o comentário `<!-- Google AdSense - verificação de propriedade -->` seguido de `<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2371359565933407" crossorigin="anonymous"></script>`; nenhuma alteração no `<body>`; nenhuma tag `<ins class="adsbygoogle">`.
      Cobre: RF-03, UI-01, UI-02, RNF-01, CT-02
      Acceptance criteria: o HTML servido por `GET /` contém a substring `adsbygoogle.js?client=ca-pub-2371359565933407` exatamente 1 vez, dentro de `<head>...</head>`, com atributos `async` e `crossorigin="anonymous"`; o `<body>` permanece idêntico ao estado anterior.
      Testes: `tests/test_api.py` — `test_ads_script_present_once_in_head`, `test_no_visible_ad_blocks`, `test_body_unchanged_by_ads_verification` (T04).
- [ ] T04 — Novos testes de verificação AdSense
      Arquivos: `tests/test_api.py`
      Mudança: adicionar 4 testes seguindo as convenções existentes (`@pytest.mark.anyio`, `AsyncClient(transport=ASGITransport(app=app))`): `test_ads_txt_endpoint_returns_exact_line` (200 + text/plain + linha exata, sem autenticação), `test_ads_script_present_once_in_head` (substring 1× dentro do `<head>`, tag com `async` e `crossorigin`), `test_no_visible_ad_blocks` (nenhum `<ins` com classe `adsbygoogle`), `test_body_unchanged_by_ads_verification` (diff do `<body>` vazio contra fixture do estado atual).
      Cobre: RF-01, RF-02, RF-03, UI-01, UI-02, CT-01, CT-02, RNF-01
      Acceptance criteria: os 4 testes existem em `tests/test_api.py` e passam; nenhum teste preexistente é modificado ou removido.
      Testes: `tests/test_api.py` — os 4 novos testes.
- [ ] T05 — Rodar suíte pytest completa + listar arquivos alterados
      Arquivos: nenhum (validação); relatório no retorno da sessão.
      Mudança: executar `pytest` no repo — exit code 0, 39 testes preexistentes + 4 novos = 43 passando, 0 falhas; produzir a lista de arquivos alterados via `git status --short` / `git diff --stat` e reportá-la.
      Cobre: RNF-02
      Acceptance criteria: `pytest` encerra com exit code 0 e contagem de falhas = 0 (43 testes: 39 preexistentes + 4 novos); a lista de arquivos alterados é reportada.
      Testes: execução da suíte completa `pytest`.

## Phase 2: Deploy VPS + verificação produção

Antes de implementar, leia:
1. `.spec/features/verificacao-google-adsense/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/verificacao-google-adsense/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T06 — Deploy na VPS `baixa-vps` + verificação em produção
      Arquivos: nenhum arquivo do repo (operação de release na VPS)
      Mudança: SSH em `baixa-vps` (root@2.24.101.80), `git pull` em `/opt/projects/baixa-music`, restart do uvicorn (atrás do Caddy); smoke test: `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` → `200`, corpo com a linha exata, e `https://baixa.lgfsoft.com.br/` servindo o HTML com o script 1×.
      Cobre: RF-04, RF-01, CT-01
      Acceptance criteria: após o deploy, `curl -s -o /dev/null -w "%{http_code}" https://baixa.lgfsoft.com.br/ads.txt` retorna `200` e o corpo contém a linha exata `google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0`.
      Testes: smoke test `curl` em produção (`https://baixa.lgfsoft.com.br/ads.txt` e `https://baixa.lgfsoft.com.br/`).