# SPEC: scroll-baixar-para-loading

## Metadata
- Source: developer description via /plan
- Service: baixa-youtube (monolito FastAPI + SPA estática)
- Tier: light
- Version: 1.0
- Architecture references: `AGENTS.md`, `docs/agents/architecture.md`, `docs/agents/domain_rules.md` (current at HEAD 881320b)

## Context
Ao iniciar um download, o card de status/loading (`#status-card`, `app/static/index.html:111`) fica no final da página — abaixo dos resultados de busca e do formulário de conversão. O usuário clica em "Baixar" (resultado de busca) ou "Converter e Baixar" (URL colada) e não vê nenhum feedback, pois o loading aparece fora do viewport. Os dois fluxos convergem na função `startConversion(url)` (`app/static/index.html:380`), que chama `showStatus('loading', ...)` (`index.html:386`) e inicia o POST `/api/convert` + polling 1500ms (`docs/agents/architecture.md`, macro flow de conversão assíncrona).

Regra citada dos references: `app/static/` é a camada dona da SPA e **não possui lógica de negócio** (`docs/agents/architecture.md`, Layer responsibilities) — a mudança é 100% frontend, sem tocar `app/main.py`/`app/downloader.py`/`app/schemas.py`. `AGENTS.md` (seção 2) fixa a SPA como Tailwind CDN + JS vanilla e o gate de validação como `pytest` (51 testes).

## AS IS — Estado atual

```mermaid
flowchart LR
  Usuario((Usuário))
  Usuario -->|clica "Baixar"| BtnBusca["botão Baixar do resultado<br/>index.html:313"]
  Usuario -->|submit "Converter e Baixar"| FormURL["convert-form<br/>index.html:444"]
  BtnBusca -->|chama| StartConversion["startConversion<br/>index.html:380"]
  FormURL -->|chama| StartConversion
  StartConversion -->|POST| APIConvert["POST /api/convert"]
  APIConvert -->|polling 1500ms| StatusCard["status-card fica oculto<br/>no final da página<br/>index.html:111"]
```

Diagrama do estado atual: os dois gatilhos de download (botão "Baixar" da busca e submit do formulário de URL) convergem em `startConversion`, que mostra o `#status-card` no final da página — sem nenhuma rolagem, o card frequentemente fica fora do viewport do usuário.

## TO BE — Estado proposto

```mermaid
flowchart LR
  Usuario((Usuário))
  Usuario -->|clica "Baixar"| BtnBusca["botão Baixar do resultado<br/>index.html:313"]
  Usuario -->|submit "Converter e Baixar"| FormURL["convert-form<br/>index.html:444"]
  BtnBusca -->|chama| StartConversion["startConversion<br/>index.html:380"]
  FormURL -->|chama| StartConversion
  StartConversion --> NEW_ScrollSmooth["rolagem suave da página<br/>scrollIntoView behavior smooth (novo)"]
  NEW_ScrollSmooth -->|torna visível| StatusCard["status-card<br/>index.html:111"]
  StartConversion -->|POST| APIConvert["POST /api/convert"]
  APIConvert -->|polling 1500ms| StatusCard
```

O novo nó `NEW_ScrollSmooth` (rolagem suave até o `#status-card`, ex. `scrollIntoView({behavior:'smooth'})`) é inserido no fluxo de `startConversion`, atendendo RF-01 (clique em "Baixar" da busca) e RF-02 (submit "Converter e Baixar") em um único ponto de convergência. O `#status-card` não é alterado estruturalmente — apenas passa a ser levado ao viewport ao iniciar o download.

## Scope
- **In**: comportamento de rolagem da SPA ao iniciar download (ambos os gatilhos), apenas em `app/static/index.html`.
- **Out**: qualquer mudança em backend (`app/main.py`, `app/downloader.py`, `app/schemas.py`), contratos HTTP, estilos/layout do card de status, novos endpoints.

## RIGID (Non-Negotiable)

### Functional Requirements
- RF-01 [Event-Driven]: Quando o usuário clicar em "Baixar" em um resultado de busca (botão criado em `createResultCard`, `app/static/index.html:313`, verified at app/static/index.html:312-315), o sistema deverá rolar a página, de forma suave, até que o card de status `#status-card` (`app/static/index.html:111`, verified at app/static/index.html:111) esteja visível no viewport.
  - AC: Após o clique em "Baixar", o retângulo delimitador (boundingClientRect) do `#status-card` intersecta o viewport do navegador, com rolagem animada (não instantânea, ex. `scrollIntoView({behavior:'smooth'})`).
- RF-02 [Event-Driven]: Quando o usuário submeter o formulário de URL colada clicando em "Converter e Baixar" (`#btn-text`, `app/static/index.html:106`, verified at app/static/index.html:106; handler `app/static/index.html:444-449`), o sistema deverá rolar a página, de forma suave, até que o card de status `#status-card` esteja visível no viewport.
  - AC: Após o submit válido do `convert-form`, o `#status-card` intersecta o viewport, com a mesma rolagem suave de RF-01.

### Non-Functional Requirements
- RNF-01: A implementação alterará exclusivamente `app/static/index.html` (0 arquivos de backend modificados) e a suíte `pytest` permanecerá 100% verde (51 testes atuais passando).
  - AC: `git diff --name-only` entre a branch base e a de trabalho contém apenas `app/static/index.html`; execução de `pytest` resulta em 51 passed, 0 failed.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | Clique em "Baixar" rola suavemente até `#status-card` visível no viewport | Sim (e2e/inspeção DOM: boundingClientRect intersecta viewport) |
| RF-02 | Submit "Converter e Baixar" rola suavemente até `#status-card` visível no viewport | Sim (e2e/inspeção DOM) |
| RNF-01 | Diff apenas em `app/static/index.html`; pytest 51/51 verde | Sim (`git diff --name-only` + `pytest`) |
