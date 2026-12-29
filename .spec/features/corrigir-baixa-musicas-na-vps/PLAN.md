# Implementation Plan

## Request Summary
- Objective: Diagnosticar com evidência na VPS por que o Baixa Músicas (baixa.lgfsoft.com.br) falha na VPS mas funciona localmente, aplicar a correção conforme a causa raiz (yt-dlp desatualizado, bloqueio de IP, timeout, permissões) e validar sem quebrar o funcionamento local.
- Scope: in — diagnóstico VPS com `--verbose`, tabela de versões, atualização periódica do yt-dlp, cookies/proxy via env, download em background com status consultável, erro amigável pt-BR, logging, testes, validação com 2 URLs. out — proxy pago, alterar `.env` de produção, novos formatos, refatorações não relacionadas.
- Tier: standard
- Architecture references: **missing** — por decisão do desenvolvedor registrada em SPEC (`[RESOLVED 2026-12-29]`); repo não possui AGENTS.md, docs/agents/ nem .github/copilot-instructions.md. Grounding feito por leitura direta de `app/main.py`, `app/downloader.py`, `app/schemas.py`, `app/static/index.html`, `tests/`, `README.md`, `requirements.txt`, `.gitignore`, `pytest.ini`.

## AS IS — Componentes impactados

```mermaid
flowchart LR
  UI["app/static/index.html - fetch await"]
  Convert["convert_video - app/main.py:38"]
  DL["download_audio - app/downloader.py:20"]
  YTDLP["yt-dlp + ffmpeg - subprocesso"]
  Store["active_downloads - app/main.py:14"]
  Download["download_file - app/main.py:74"]

  UI -->|"POST /api/convert"| Convert
  Convert -->|"await bloqueante - main.py:43"| DL
  DL -->|"create_subprocess_exec - downloader.py:43"| YTDLP
  DL -->|"stderr bruto em DownloaderError - downloader.py:51"| Convert
  Convert -->|"HTTP 422 detail com stderr - main.py:49"| UI
  Convert -->|"HTTP 200 apos termino do download"| Store
  Store -->|resposta| UI
  UI -->|"GET /api/download/{task_id}"| Download
  Download -->|"FileResponse + cleanup"| UI
```

Legenda PT-BR: fluxo atual verificado no código — a requisição `POST /api/convert` bloqueia até o yt-dlp terminar (`await download_audio` em app/main.py:43); em falha, o stderr cru do subprocesso vaza para a resposta HTTP (app/main.py:49); o store `active_downloads` (app/main.py:14) é um dicionário em memória sem campo de status; não existe nenhuma leitura de variável de ambiente no código (zero usos de `os.environ`/`getenv`).

## TO BE — Componentes propostos

```mermaid
flowchart LR
  UI2["app/static/index.html (alterado) - T10"]
  Convert2["convert_video (alterado) - T07"]
  Store2["active_downloads + campo status (alterado) - T07"]
  Worker["worker asyncio em background (novo) - T07"]
  Status["GET /api/status (novo) - T08"]
  DL2["download_audio (alterado) - T04, T05"]
  YTDLP2["yt-dlp atualizado na VPS - T03"]
  Log["logging com task_id (novo) - T09"]
  Download2["download_file (inalterado)"]

  UI2 -->|"POST /api/convert"| Convert2
  Convert2 -->|"HTTP 202 com task_id e status_url - CT-01"| UI2
  Convert2 -->|"registra tarefa pending"| Store2
  Convert2 -->|"asyncio.create_task"| Worker
  Worker -->|"atualiza status"| Store2
  Worker -->|"cmd com --cookies e --proxy se env definidas"| DL2
  DL2 -->|"asyncio subprocess"| YTDLP2
  Worker -->|"stderr completo nivel ERROR com task_id"| Log
  UI2 -->|"polling GET /api/status/{task_id}"| Status
  Status -->|"estado e erro amigavel pt-BR - CT-02"| UI2
  UI2 -->|"GET /api/download/{task_id}"| Download2
  Download2 -->|"FileResponse + cleanup - CT-03"| UI2
```

Legenda PT-BR: nós `(novo)`/`(alterado)` produzidos por — T03 (yt-dlp atualizado + mecanismo periódico na VPS), T04 (flag `--cookies` via `BAIXA_COOKIES_FILE` em app/downloader.py), T05 (flag `--proxy` via `BAIXA_PROXY_URL` em app/downloader.py), T06 (schemas de 202/status em app/schemas.py), T07 (`convert_video` → 202 + worker em background + store com status em app/main.py), T08 (endpoint de status em app/main.py), T09 (logging com stderr completo em nível ERROR + task_id), T10 (frontend com polling e mensagem amigável). `download_file` permanece inalterado (CT-03).

## Tasks

### T01 — Reproduzir a falha na VPS com --verbose e registrar a causa raiz
- **Files**: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/vps-verbose.md` (novo, evidência)
- **Change**: Na VPS, executar manualmente o mesmo comando que `app/downloader.py:26-40` monta (`<venv python> -m yt_dlp --no-playlist --extract-audio --audio-format mp3 --audio-quality 0 --extractor-args "youtube:player_client=android,web" --retries 3 ...`) acrescentando `--verbose`, com uma URL de teste; capturar a saída completa; conferir logs da aplicação e do servidor web no momento da falha; verificar sinais de bloqueio de IP de datacenter ("Sign in to confirm you're not a bot", HTTP 403), ffmpeg ausente/PATH, permissão de escrita no temp e espaço em disco. Registrar a causa raiz identificada (ou hipóteses ranqueadas) **antes** de qualquer commit de correção.
- **Covers**: RF-01
- **Tests**: evidência textual versionada — AC: arquivo contém a saída `--verbose` completa + causa raiz documentada, criado antes do primeiro commit de correção.
- **Risk**: Medium — exige acesso à VPS; a causa pode ser multifatorial (yt-dlp + bloqueio de IP simultâneos).
- **Dependencies**: none

### T02 — Documentar tabela comparativa de versões VPS vs local
- **Files**: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/versoes-vps-vs-local.md` (novo, evidência)
- **Change**: Coletar na VPS e no ambiente local: `yt-dlp --version`, `ffmpeg -version`, `python --version` (e runtime JavaScript Node/Deno, se presente — extratores atuais dependem dele). Montar tabela comparativa listando cada divergência encontrada e comparar a versão do yt-dlp com a última estável publicada.
- **Covers**: RF-02
- **Tests**: AC documental — a tabela cobre yt-dlp, ffmpeg e Python nos dois ambientes e lista cada divergência.
- **Risk**: Low
- **Dependencies**: none (paralelo com T01)

### T03 — Atualizar yt-dlp na VPS e instalar mecanismo de atualização periódica
- **Files**: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md` (novo, evidência); cron/systemd timer da VPS (fora do repo)
- **Change**: Se T02 mostrar yt-dlp anterior à última estável: `pip install -U yt-dlp` no venv da VPS e confirmar `yt-dlp --version` retorna a última estável. Instalar agendamento periódico (cron semanal, ex. `0 4 * * 0 <venv>/bin/pip install -U yt-dlp`, ou systemd timer) e registrar o mecanismo escolhido e a frequência na evidência (a documentação em README fica em T12). Se já estiver na última estável, apenas registrar a verificação + instalar o mecanismo periódico.
- **Covers**: RF-03
- **Tests**: AC: `yt-dlp --version` na VPS = última estável; evidência contém o agendamento instalado com frequência definida.
- **Risk**: Medium — mudança de ambiente na VPS; rollback via `pip install yt-dlp==<versão anterior>`.
- **Dependencies**: T01, T02

### T04 — Suporte a cookies via BAIXA_COOKIES_FILE
- **Files**: `app/downloader.py`, `.gitignore`
- **Change**: Em `download_audio`, ler `os.environ.get("BAIXA_COOKIES_FILE")`; se definida e o arquivo existir, append `--cookies <caminho>` à lista `cmd` (app/downloader.py:26-40); se ausente, a flag não aparece (fluxo local intacto). Nunca logar nem retornar o conteúdo do arquivo. Adicionar `cookies.txt` e `*.cookies.txt` ao `.gitignore` (hoje não cobre). Exigir permissão 0600 (documentada em T12; o código pode recusar com erro amigável se a permissão estiver aberta).
- **Covers**: RF-04, RF-10 (parcial), RNF-03
- **Tests**: `tests/test_downloader.py` — com a env definida, o comando do subprocesso contém `--cookies <caminho>`; com a env ausente, a flag não aparece.
- **Risk**: Medium — toca a montagem do subprocesso central; regressão no fluxo sem env quebraria o local (RF-09).
- **Dependencies**: T01 (a evidência define se cookies é a correção aplicável)

### T05 — Suporte a proxy via BAIXA_PROXY_URL
- **Files**: `app/downloader.py`
- **Change**: Em `download_audio`, ler `os.environ.get("BAIXA_PROXY_URL")`; se definida, append `--proxy <url>` ao `cmd`; se ausente (padrão), nenhum proxy é utilizado. Nenhum proxy é contratado ou configurado — apenas o suporte, desligado por padrão.
- **Covers**: RF-05
- **Tests**: `tests/test_downloader.py` — env ausente → comando sem flag de proxy; env definida → flag `--proxy <url>` presente.
- **Risk**: Low
- **Dependencies**: T04 (mesmo arquivo, mesma função — executar em sequência)

### T06 — Schemas de resposta 202 e status de tarefa
- **Files**: `app/schemas.py`
- **Change**: Novo enum `TaskStatus` (`pending`, `processing`, `completed`, `failed`); novo `ConvertAcceptedResponse {task_id: str, status_url: str}` (retorno do `POST /api/convert` — CT-01); novo `TaskStatusResponse {task_id: str, status: TaskStatus, download_url: str | None, error_message: str | None}` (CT-02). Manter `ConvertRequest` e `AudioFormat` inalterados; ajustar `ConvertResponse` (vira obsoleto para o convert — remover ou manter conforme uso).
- **Covers**: CT-01, CT-02, RF-06
- **Tests**: `tests/test_api.py` — validação pydantic dos novos schemas (estados aceitos, `download_url` apenas em `completed`, `error_message` apenas em `failed`).
- **Risk**: Low
- **Dependencies**: none (implementação; ordenado após o diagnóstico por exigência RF-01)

### T07 — Download em background com task store de status
- **Files**: `app/main.py`
- **Change**: Reescrever `convert_video` (app/main.py:37-66): gerar `task_id`, registrar `active_downloads[task_id] = {"status": "pending", ...}`, disparar o pipeline via `asyncio.create_task` (worker que chama `download_audio`, transiciona `pending → processing → completed/failed`, grava `file_path`/`temp_dir`/erro amigável no store) e retornar **HTTP 202** com `ConvertAcceptedResponse` (`task_id` + `status_url=/api/status/{task_id}`) imediatamente — resposta em ≤ 2s independente da duração do download (RNF-01). Sem Celery/Redis (FLEXIBLE: `asyncio.create_task` por download).
- **Covers**: RF-06, CT-01, RNF-01, RF-09 (mesmos endpoints, fluxo local preservado)
- **Tests**: `tests/test_api.py` — POST retorna 202 antes do término do subprocesso (mock de `download_audio` lento); status transiciona pelos estados.
- **Risk**: High — muda o contrato do endpoint central; frontend (T10) e testes existentes (T11) dependem da mudança.
- **Dependencies**: T06

### T08 — Endpoint GET /api/status/{task_id}
- **Files**: `app/main.py`
- **Change**: Novo handler `GET /api/status/{task_id}`: HTTP 404 para task_id desconhecido; HTTP 200 com `TaskStatusResponse` — em `completed`, `download_url = /api/download/{task_id}`; em `failed`, `error_message` = exatamente `"Não foi possível baixar este vídeo agora. Tente outro link."` (nunca o stderr); nos demais, apenas `task_id` + `status`.
- **Covers**: RF-06, CT-02, RF-07 (parcial)
- **Tests**: `tests/test_api.py` — 200 com cada estado; 404 para task_id desconhecido; resposta de falha contém a mensagem amigável e não contém stderr.
- **Risk**: Medium
- **Dependencies**: T07 (mesmo arquivo, depende do store de status)

### T09 — Logging estruturado: stderr completo em log, nunca na resposta
- **Files**: `app/main.py`, `app/downloader.py`
- **Change**: Configurar `logging` padrão do Python (formato `%(asctime)s %(levelname)s %(task_id)s %(message)s`, via `LoggerAdapter`/filter — FLEXIBLE). O worker registra em nível **ERROR** o stderr completo do yt-dlp com o `task_id` em toda falha (RNF-02). Remover o vazamento de stderr/erro técnico das respostas HTTP (app/main.py:49 e 51 — `detail=str(e)`): erros retornados ao cliente passam a ser a mensagem amigável genérica. Garantir que o caminho/conteúdo do arquivo de cookies nunca aparece em log (RNF-03).
- **Covers**: RF-07, RNF-02, RNF-03 (parcial)
- **Tests**: `tests/test_api.py` — resposta de falha sem stderr; `caplog` contém o stderr completo com o `task_id`.
- **Risk**: Medium — altera tratamento de erro de dois arquivos.
- **Dependencies**: T07, T08

### T10 — Frontend: polling de status e mensagem amigável exata
- **Files**: `app/static/index.html`
- **Change**: Reescrever o handler de submit (index.html:179-218): após o 202, guardar `task_id`/`status_url` e fazer polling de `GET /api/status/{task_id}` (intervalo 1–2s) **sem recarregar a página**; transições "processando" → "concluído" (link de download + auto-download, reusando `showStatus('success', ...)`) ou "falha" com o texto exato `"Não foi possível baixar este vídeo agora. Tente outro link."` e nenhum stack trace/erro técnico (UI-01). Remover a leitura de `title`/`download_url` da resposta do convert (não existem mais no 202).
- **Covers**: UI-01, UI-02, RF-07
- **Tests**: validação manual na tela (AC UI-01/UI-02) + inspeção do HTML confirma a string exata da mensagem.
- **Risk**: Medium — único arquivo de UI; regressão visual possível.
- **Dependencies**: T08, T09

### T11 — Atualizar e expandir a suíte de testes
- **Files**: `tests/test_api.py`, `tests/test_downloader.py`
- **Change**: Adaptar os testes quebrados pela mudança de contrato: `test_convert_success` (200 → 202 + polling de status), `test_convert_yt_dlp_failure` (422 com stderr → 202 + status `failed` com mensagem amigável). Novos casos: status 404, transição `pending → processing → completed/failed`, flags `--cookies`/`--proxy` condicionais às env vars (T04/T05), log ERROR com stderr + task_id (T09), cleanup de diretórios órfãos `baixa_yt_*` > 24h na inicialização (FLEXIBLE, se implementado). Suíte 100% verde.
- **Covers**: RF-09, RNF-04, RF-04, RF-05, RF-06, RF-07
- **Tests**: `pytest` — 100% dos testes passando.
- **Risk**: Medium — testes existentes codificam o contrato antigo.
- **Dependencies**: T04, T05, T06, T07, T08, T09

### T12 — Segurança e documentação para o Leonardo
- **Files**: `README.md`
- **Change**: README — nova seção "Variáveis de ambiente": `BAIXA_COOKIES_FILE` (onde o Leonardo deve colocar o cookies.txt — fora do repositório, permissão 0600, como exportar do navegador) e `BAIXA_PROXY_URL` (desligado por padrão; proxy pago só com aprovação); seção do mecanismo de atualização periódica do yt-dlp instalado em T03 (comando + frequência); resumo do que exige ação manual do Leonardo. Verificar que nenhum arquivo tracked contém cookies/tokens/segredos.
- **Covers**: RF-10, RF-03 (documentação), RNF-03 (documentação)
- **Tests**: `git ls-files | grep -iE 'cookies|token|secret'` retorna vazio.
- **Risk**: Low
- **Dependencies**: T03, T04, T05

### T13 — Validação final: VPS (2 URLs) + local + auditoria
- **Files**: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/validacao-final.md` (novo, evidência)
- **Change**: Deploy na VPS e restart do serviço. Pela interface, testar 2 URLs distintas (1 música + 1 vídeo longo de 10+ min) até o arquivo final ser baixável pela tela; registrar task_ids/logs/arquivos. Validar localmente o fluxo MP3/M4A/WAV pelos mesmos endpoints (RF-09). Rodar `pytest` (100%) e `pip-audit` (0 vulnerabilidades — RNF-04). Limpar caches/reiniciar o necessário.
- **Covers**: RF-08, RF-09, RNF-01, RNF-04
- **Tests**: evidência em `evidence/validacao-final.md` com as 2 URLs bem-sucedidas; `pytest` verde; `pip-audit` limpo.
- **Risk**: Medium — se a causa raiz for bloqueio de IP não resolvido por cookies, nova iteração de diagnóstico é necessária (voltar a T01 com a evidência complementar).
- **Dependencies**: T03, T04, T05, T06, T07, T08, T09, T10, T11, T12

## Execution Phases
| Phase | Tasks | Parallel-safe? |
|-------|-------|----------------|
| 1 — Diagnóstico na VPS (evidência antes da correção) | T01, T02 | Sim |
| 2 — Ambiente VPS: yt-dlp atualizado + atualização periódica | T03 | Não (condicional à evidência de T01/T02) |
| 3 — Flags condicionais no subprocesso: cookies e proxy | T04, T05 | Não (mesmo arquivo app/downloader.py) |
| 4 — Execução em background, status e logging | T06, T07, T08, T09 | Não (cadeia schemas → main.py) |
| 5 — Frontend: polling e mensagem amigável | T10 | Não |
| 6 — Testes e documentação | T11, T12 | Sim (arquivos distintos) |
| 7 — Validação final VPS + local | T13 | Não (depende de tudo) |

## Risks
| Risk | Blast radius | Mitigation | Rollback |
|------|-------------|------------|----------|
| Causa raiz multifatorial (yt-dlp velho + bloqueio de IP) — correção única insuficiente | Falha persiste na validação T13 | Ordenação diagnostic-first (RF-01/RF-02 antes de qualquer fix); T04/T05 preparam cookies+proxy como segunda linha | Voltar a T01 com evidência complementar |
| Mudança de contrato `POST /api/convert` (200 síncrono → 202 assíncrono) | Frontend e testes existentes param de funcionar | T06–T10 na mesma cadeia sequencial (Phase 4→5); T11 adapta a suíte | `git revert` dos commits de app/ restaura o fluxo síncrono |
| Task store em memória perdida em restart / quebrada com múltiplos workers uvicorn | Tarefas em andamento somem; status 404 pós-restart | Documentar deploy single-worker na VPS (T12); store é FLEXIBLE e aceita evolução futura | Fluxo antigo síncrono não usava status; impacto limitado a tarefas em voo |
| Vazamento de stderr/cookies em resposta ou log | Exposição de detalhes internos do servidor na web | T09 remove `detail=str(e)` (main.py:49,51); RNF-03 exige cookies 0600, fora do repo, nunca logados; T12 verifica tracked files | Remoção das linhas de logging de stderr se necessário |
| Atualização do yt-dlp na VPS quebra dependência local divergente | Ambiente VPS diverge do local (RF-02) | T02 tabela comparativa antes de T03; requirements.txt fixa `yt-dlp>=2026.10.26` | `pip install yt-dlp==<versão anterior>` na VPS |

## Open Questions
- ⚠️ **Arquitetura sem referência**: este plano NÃO é validado contra AGENTS.md/docs/agents/.github/copilot-instructions.md — não existem no repo. Decisão do desenvolvedor registrada em SPEC (`[RESOLVED 2026-12-29]`). Grounding alternativo: leitura direta de `app/main.py`, `app/downloader.py`, `app/schemas.py`, `app/static/index.html`, `tests/`, `README.md`, `requirements.txt`, `.gitignore`.
- Como a aplicação roda na VPS (systemd? docker? quantos workers uvicorn?) — [UNVERIFIED]: o store em memória (`active_downloads`) exige **single worker e single processo**. Se a VPS rodar `--workers N` com N>1, o endpoint de status retornará 404 intermitente. A responder em T01 (inspeção do ambiente) antes da Phase 4; se múltiplos workers, fixar deploy em 1 worker ou reabrir o design do store.
- Existe runtime JavaScript (Node/Deno) na VPS? — [UNVERIFIED]: extratores atuais do yt-dlp dependem dele para desafios do player. A verificar em T02; se ausente, incluir instalação no escopo de T03.

## Assumptions
- A VPS executa o mesmo código deste repo com o venv do `requirements.txt` (`yt-dlp>=2026.10.26` como piso) — evidência a confirmar em T01/T02. [UNVERIFIED até Phase 1]
- Store em memória é suficiente (FLEXIBLE do SPEC: "persistência não é necessária para o escopo"); `asyncio.create_task` por download, sem Celery/Redis.
- CT-01/CT-02/CT-03 são contratos HTTP internos da aplicação (consumidos apenas pelo próprio frontend), já especificados em detalhe no SPEC — nenhuma emissão de `openapi.yaml`/`.proto`/`asyncapi.yaml` (decisão do router §7; repo não possui contratos formais existentes).
- Mensagem de erro amigável exata: `"Não foi possível baixar este vídeo agora. Tente outro link."` (RF-07/UI-01) — usada tanto em `error_message` do status (CT-02) quanto na tela.
- `.gitignore` atual (linhas 29-35) cobre áudio/temporários mas NÃO cobre `cookies.txt` — adição feita em T04.