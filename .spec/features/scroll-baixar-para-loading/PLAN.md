# Implementation Plan

## Request Summary
- Objective: Rolar a página suavemente até o `#status-card` quando um download é iniciado, nos dois gatilhos (botão "Baixar" da busca e submit "Converter e Baixar").
- Scope: in — apenas o comportamento de rolagem em `app/static/index.html` (ponto de convergência `startConversion`). out — backend (`app/main.py`, `app/downloader.py`, `app/schemas.py`), contratos HTTP, estilos/layout do card, novos endpoints.
- Tier: light
- Architecture references: `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md` (presentes; `app/static/` é a camada dona da SPA, sem lógica de negócio — mudança 100% frontend; gate de validação = `pytest`, 51 testes, conforme `AGENTS.md` seção 2)

## AS IS — Componentes impactados

```mermaid
flowchart LR
  Usuario((Usuário)) -->|clica "Baixar"| BtnBusca["createResultCard: botão Baixar<br/>app/static/index.html:313"]
  Usuario -->|submit "Converter e Baixar"| FormURL["convert-form handler<br/>app/static/index.html:444-449"]
  BtnBusca -->|chama| StartConversion["startConversion<br/>app/static/index.html:380"]
  FormURL -->|chama| StartConversion
  StartConversion -->|mostra loading| ShowStatus["showStatus 'loading'<br/>app/static/index.html:386"]
  ShowStatus --> StatusCard["#status-card<br/>app/static/index.html:111<br/>oculto no final da página"]
  StartConversion -->|POST| APIConvert["POST /api/convert"]
  APIConvert -->|polling 1500ms| StatusCard
```

Legenda PT-BR: os dois gatilhos de download (botão "Baixar" da busca e submit do formulário de URL) convergem em `startConversion` (`app/static/index.html:380`), que chama `showStatus('loading', ...)` (`:386`). O `#status-card` (`:111`) é exibido no final da página, frequentemente fora do viewport — sem nenhuma rolagem automática.

## TO BE — Componentes propostos

```mermaid
flowchart LR
  Usuario((Usuário)) -->|clica "Baixar"| BtnBusca["createResultCard: botão Baixar<br/>app/static/index.html:313"]
  Usuario -->|submit "Converter e Baixar"| FormURL["convert-form handler<br/>app/static/index.html:444-449"]
  BtnBusca -->|chama| StartConversion["startConversion (alterado)<br/>app/static/index.html:380"]
  FormURL -->|chama| StartConversion
  StartConversion -->|mostra loading| ShowStatus["showStatus 'loading'<br/>app/static/index.html:386"]
  ShowStatus --> NEW_Scroll["scrollIntoView behavior smooth (novo)<br/>T01"]
  NEW_Scroll -->|torna visível no viewport| StatusCard["#status-card<br/>app/static/index.html:111"]
  StartConversion -->|POST| APIConvert["POST /api/convert"]
  APIConvert -->|polling 1500ms| StatusCard
```

Legenda PT-BR: T01 insere o nó `NEW_Scroll` — uma chamada `statusCard.scrollIntoView({ behavior: 'smooth' })` dentro de `startConversion`, imediatamente após `showStatus('loading', ...)` (a ordem importa: `showStatus` remove a classe `hidden` do card, dandolhe layout antes da rolagem). Um único ponto de mudança cobre RF-01 e RF-02 porque ambos os gatilhos convergem em `startConversion`. Nenhum nó de backend é alterado.

## Tasks

### T01 — Rolar suavemente até o `#status-card` em `startConversion`
- **Files**: `app/static/index.html`
- **Change**: Dentro de `async function startConversion(url)` (`:380`), logo após a chamada `showStatus('loading', ...)` (`:386`), adicionar `statusCard.scrollIntoView({ behavior: 'smooth', block: 'start' });` usando a referência existente `statusCard` (`:152`). A chamada deve ficar DEPOIS de `showStatus` (que remove a classe `hidden` — elemento com `display:none` não rola) e ANTES do `fetch('/api/convert')` (`:389`). Não alterar mais nada: um único ponto de convergência cobre os dois gatilhos (botão "Baixar" de `createResultCard:313-315` e handler do `convert-form:444-449`), pois ambos chamam `startConversion`. JS vanilla, sem novas dependências (conforme `AGENTS.md` seção 2: Tailwind CDN + JS vanilla).
- **Covers**: RF-01, RF-02
- **Tests**: nenhum novo — frontend puro sem suite JS (repo não possui testes de frontend); verificação por T02 + inspeção manual (`boundingClientRect` do `#status-card` intersecta o viewport após clique em "Baixar" e após submit válido).
- **Risk**: Low — uma linha de JS vanilla em um único arquivo; o comportamento existe em todos os navegadores evergreen. Único cuidado: ordem `showStatus` → `scrollIntoView` (elemento oculto não rola).
- **Dependencies**: none

### T02 — Gate de validação: diff cirúrgico + pytest 51/51
- **Files**: nenhum arquivo alterado (verificação apenas)
- **Change**: Executar `git diff --name-only` e confirmar que apenas `app/static/index.html` foi modificado (RNF-01); executar `.venv/bin/pytest` (ou `pytest` com venv ativa) e confirmar 51 passed, 0 failed — gate fixado no `AGENTS.md` (seção 2) e usado como gate 2 do `ralph.sh`.
- **Covers**: RNF-01
- **Tests**: `pytest` — 51 testes existentes (`tests/test_api.py` + `tests/test_downloader.py`) permanecem verdes; nenhuma alteração de teste esperada (mudança não toca backend).
- **Risk**: Low — verificação somente-leitura; pytest já é o gate padrão do repo.
- **Dependencies**: T01

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| `scrollIntoView` chamado antes de `showStatus` (card ainda `display:none`) — rolagem silenciosamente não acontece | RF-01/RF-02 não entregues apesar do código "presente" | Posicionar a chamada estritamente após `showStatus('loading', ...)` (`:386`); descrito explicitamente em T01 | Reverter a linha única adicionada em `app/static/index.html` |
| Rolagem dispara quando o card já está visível (fluxo de URL colada — card fica logo abaixo do form) | Leve movimento visual desnecessário | `scrollIntoView` em elemento já visível é praticamente no-op; aceitável | Reverter a linha única |

## Open Questions
- Nenhuma — os dois fluxos de download convergem em `startConversion` (`:380`), ponto único e verificado para o hook de rolagem.

## Assumptions
- `statusCard` (`app/static/index.html:152`) está no mesmo escopo do `<script>` e acessível dentro de `startConversion` (verificado: `const statusCard = document.getElementById('status-card')` na mesma tag `<script>`).
- `scrollIntoView({ behavior: 'smooth' })` atende ao AC de "rolagem animada, não instantânea" dos dois RFs (API padrão de DOM, suportada em todos os navegadores evergreen — [UNVERIFIED] apenas quanto a navegadores legados, fora do escopo do repo).
- Nenhum teste automatizado de frontend existe no repo (51 testes são todos de API/downloader), logo a validação de UI é por inspeção manual + gate pytest.
