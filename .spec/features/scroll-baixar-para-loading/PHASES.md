# Phases: scroll-baixar-para-loading

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/scroll-baixar-para-loading/PHASES.md`.

## Phase 1: Rolagem suave até o loading ao iniciar download

Antes de implementar, leia:
1. `.spec/features/scroll-baixar-para-loading/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/scroll-baixar-para-loading/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Rolar suavemente até o `#status-card` em `startConversion`
      Arquivos: `app/static/index.html`
      Mudança: Dentro de `startConversion` (`:380`), logo após `showStatus('loading', ...)` (`:386`) e antes do `fetch('/api/convert')` (`:389`), adicionar `statusCard.scrollIntoView({ behavior: 'smooth', block: 'start' });` usando a referência existente `statusCard` (`:152`). A ordem importa: `showStatus` remove a classe `hidden` (elemento `display:none` não rola). Um único ponto de convergência cobre os dois gatilhos (botão "Baixar" de `createResultCard:313-315` e handler `convert-form:444-449`). JS vanilla, sem novas dependências.
      Cobre: RF-01, RF-02
      Acceptance criteria: `app/static/index.html` contém a chamada `statusCard.scrollIntoView({ behavior: 'smooth', ... })` dentro de `startConversion`, posicionada após a chamada de `showStatus('loading', ...)` e antes do `fetch('/api/convert')`; nenhum outro trecho do arquivo é alterado.
      Testes: inspeção manual — após clique em "Baixar" e após submit válido do `convert-form`, o `boundingClientRect` do `#status-card` intersecta o viewport com rolagem animada (repo não possui suite de frontend).
- [ ] T02 — Gate de validação: diff cirúrgico + pytest 51/51
      Arquivos: nenhum arquivo alterado (verificação apenas)
      Mudança: Executar `git diff --name-only` e confirmar que apenas `app/static/index.html` foi modificado; executar `pytest` (venv ativa) e confirmar 51 passed, 0 failed.
      Cobre: RNF-01
      Acceptance criteria: `git diff --name-only` lista exclusivamente `app/static/index.html` (mais os artefatos em `.spec/`); execução de `pytest` resulta em 51 passed, 0 failed.
      Testes: `pytest` — 51 testes existentes (`tests/test_api.py` + `tests/test_downloader.py`) permanecem verdes sem nenhuma alteração de teste.
