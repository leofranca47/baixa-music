# SPEC: corrigir-baixa-musicas-na-vps

## Metadata
- Source: developer description via /plan
- Service: baixa-youtube (FastAPI + yt-dlp + ffmpeg)
- Tier: standard
- Version: 1.1
- Architecture references: missing

## Context
O Baixa Músicas (https://baixa.lgfsoft.com.br/) funciona localmente mas falha na VPS. A aplicação é Python/FastAPI (não Laravel/PHP): `app/main.py` expõe `POST /api/convert` e `GET /api/download/{task_id}`; `app/downloader.py` executa `yt-dlp` via `asyncio.create_subprocess_exec` (`sys.executable -m yt_dlp`, já com `--extractor-args youtube:player_client=android,web`, app/downloader.py:34). Hoje o download roda **dentro** da requisição HTTP (`await download_audio` em app/main.py:43), o stderr bruto do yt-dlp vaza para a resposta (app/main.py:49), e não existe nenhuma variável de ambiente no código (grep: zero usos de `os.environ`/`getenv`). Hipóteses de causa: yt-dlp desatualizado, bloqueio de IP de datacenter pelo YouTube, timeout e permissões — a causa raiz deve ser diagnosticada por evidência antes de qualquer correção.

**[RESOLVED 2026-12-29] Missing architecture guidance source:** por decisão do desenvolvedor (coletada no gate de arquitetura, §4), o pipeline prossegue **sem** referência de arquitetura — `/ai-context` não será executado para esta feature. O repositório não possui AGENTS.md, docs/agents/ nem .github/copilot-instructions.md. Decisão final para esta feature.

## AS IS — Estado atual

```mermaid
flowchart LR
  User["Navegador"] -->|"POST /api/convert"| Convert["convert_video (app/main.py:38)"]
  Convert -->|"await bloqueante"| DL["download_audio (app/downloader.py:20)"]
  DL -->|"asyncio subprocess"| YTDLP["yt-dlp + ffmpeg"]
  YTDLP -->|"stderr bruto"| DL
  DL -->|"retorna só após download completo"| Convert
  Convert -->|"200 + download_url"| User
  User -->|"GET /api/download/{task_id}"| Download["download_file (app/main.py:74)"]
  Download -->|"FileResponse + cleanup"| User
```

Fluxo atual: a requisição de conversão bloqueia até o yt-dlp terminar (falha em VPS derruba a requisição inteira) e o erro técnico cru do subprocesso é devolvido ao cliente.

## TO BE — Estado proposto

```mermaid
flowchart LR
  User["Navegador"] -->|"POST /api/convert"| Convert["convert_video (alterado) - RF-06, CT-01"]
  Convert -->|"202 + task_id imediato"| User
  Convert -->|"enfileira tarefa"| NEW_Store["task store em memoria (novo) - RF-06"]
  NEW_Store --> NEW_Worker["worker asyncio em background (novo) - RF-06"]
  NEW_Worker -->|"asyncio subprocess"| YTDLP["yt-dlp atualizado - RF-03"]
  NEW_Worker -->|"cookies - RF-04 / proxy - RF-05 se definidos"| YTDLP
  NEW_Worker -->|"stderr completo + task_id so no log"| NEW_Log["log estruturado (novo) - RF-07, RNF-02"]
  User -->|"GET /api/status/{task_id} polling"| NEW_Status["status endpoint (novo) - RF-06, CT-02"]
  NEW_Status -->|"estado + erro amigavel pt-BR"| User
  User -->|"GET /api/download/{task_id}"| Download["download_file (inalterado) - CT-03"]
  Download -->|"FileResponse + cleanup"| User
```

Nós novos (`NEW_`) realizam RF-03 (yt-dlp atualizado com mecanismo periódico), RF-04 (`BAIXA_COOKIES_FILE` → `--cookies`), RF-05 (`BAIXA_PROXY_URL` → `--proxy`, desligado por padrão), RF-06 (download fora da requisição HTTP com status consultável), RF-07/UI-01 (erro amigável na tela, erro técnico apenas em log). O endpoint de download permanece com a semântica atual (CT-03).

## Scope
- **In**: diagnóstico com evidência na VPS; comparação de versões; atualização do yt-dlp + mecanismo periódico; suporte a cookies e proxy via env; execução em background com status consultável; erro amigável pt-BR; validação na VPS com 2 URLs; preservação do funcionamento local; documentação das variáveis de ambiente para o Leonardo.
- **Out**: contratação/configuração de proxy pago; alteração do `.env` de produção diretamente pelo agente; novos formatos de áudio; mudanças de UI além do feedback de status/erro; refatorações não relacionadas.

## RIGID (Non-Negotiable)

### Functional Requirements
- RF-01 [Estado]: Quando o download falhar na VPS, o diagnóstico deverá ter reproduzido manualmente o mesmo comando yt-dlp executado pela aplicação (com `--verbose`) e registrado a causa raiz identificada **antes** de qualquer correção de código ser aplicada.
  - AC: Existe evidência capturada (saída `--verbose` completa + causa raiz documentada) produzida antes do primeiro commit de correção.
- RF-02 [Estado]: Quando as versões de yt-dlp, ffmpeg e Python/Node da VPS divergirem das versões locais, as divergências deverão estar documentadas em tabela comparativa VPS vs local.
  - AC: O documento compara yt-dlp, ffmpeg e Python nos dois ambientes e lista cada divergência encontrada.
- RF-03 [Condicional]: Quando o yt-dlp da VPS estiver em versão anterior à última estável publicada, ele deverá ser atualizado e um mecanismo de atualização periódica deverá ser instalado e documentado.
  - AC: `yt-dlp --version` na VPS retorna a última versão estável; existe agendamento periódico de atualização (cron/systemd timer/procedimento documentado com frequência definida).
- RF-04 [Condicional]: Quando a variável de ambiente `BAIXA_COOKIES_FILE` estiver definida, o comando yt-dlp deverá receber `--cookies` com esse caminho; o arquivo de cookies deverá permanecer fora do repositório git.
  - AC: Com a variável definida, o subprocesso contém `--cookies <caminho>`; com a variável ausente, a flag não aparece; o caminho resolvido está fora do repositório.
- RF-05 [Condicional]: Quando a variável de ambiente `BAIXA_PROXY_URL` estiver definida, o yt-dlp deverá executar através desse proxy; quando ausente (padrão), nenhum proxy deverá ser utilizado.
  - AC: Variável ausente → comando sem flag de proxy; variável definida → flag de proxy presente; nenhum proxy pago é contratado ou configurado.
- RF-06 [Evento]: Quando o usuário submeter uma URL em `POST /api/convert`, o sistema deverá aceitar a tarefa imediatamente e executar o download em background (asyncio), expondo status consultável por endpoint.
  - AC: A resposta de `POST /api/convert` retorna antes do término do subprocesso yt-dlp; `GET /api/status/{task_id}` retorna um dos estados `pending`, `processing`, `completed`, `failed`.
- RF-07 [Evento]: Quando um download falhar, a tela deverá exibir exatamente "Não foi possível baixar este vídeo agora. Tente outro link." e o erro técnico completo (stderr do yt-dlp) deverá ser registrado apenas no log.
  - AC: A resposta de status de tarefa falhada contém a mensagem amigável e não contém o stderr; o log contém o stderr completo com o `task_id`.
- RF-08 [Estado]: Após a correção, a validação na VPS deverá ter completado downloads de 2 URLs distintas (1 música + 1 vídeo longo) com arquivo final baixável pela tela.
  - AC: Existe evidência (task_ids/logs/arquivos baixados) das 2 URLs bem-sucedidas na VPS via interface.
- RF-09 [Estado]: Quando as correções forem aplicadas, o funcionamento local deverá permanecer intacto.
  - AC: O fluxo local baixa MP3/M4A/WAV como antes, pelos mesmos endpoints; a suíte pytest atual passa integralmente.
- RF-10 [Indesejado]: O sistema não deverá armazenar cookies, tokens ou segredos no repositório; as novas variáveis de ambiente deverão ser listadas para o Leonardo.
  - AC: Nenhum arquivo tracked no git contém cookies/tokens/segredos (`.gitignore` cobre `cookies.txt`); documento lista `BAIXA_COOKIES_FILE` e `BAIXA_PROXY_URL` com instruções de onde colocar o cookies.txt.

### UI Requirements
- UI-01 [Evento]: Quando um download falhar, a tela deverá exibir a mensagem em pt-BR "Não foi possível baixar este vídeo agora. Tente outro link.", sem stack trace nem erro técnico.
  - AC: Inspeção da tela em falha mostra exatamente a mensagem e nenhum conteúdo de stderr.
- UI-02 [Estado]: Enquanto uma tarefa estiver em andamento, a tela deverá exibir o status atual da tarefa (processando/concluído/falha) consultando o endpoint de status.
  - AC: A tela transiciona de "processando" para "concluído" (com link de download) ou "falha" (com UI-01) sem recarregar a página.

### Contracts
- CT-01: `POST /api/convert` (alterado) — recebe `{url, format}` como hoje; retorna HTTP 202 com `{task_id, status_url}`; não aguarda o término do download.
- CT-02: `GET /api/status/{task_id}` (novo) — retorna HTTP 200 com `{task_id, status: "pending"|"processing"|"completed"|"failed", download_url?: string, error_message?: string}`; `download_url` presente apenas em `completed`; `error_message` (mensagem amigável pt-BR) presente apenas em `failed`; HTTP 404 para task_id desconhecido.
- CT-03: `GET /api/download/{task_id}` (semântica inalterada) — `FileResponse` attachment com media type por formato e cleanup do diretório temporário após o streaming.

### Non-Functional Requirements
- RNF-01: `POST /api/convert` responde em ≤ 2s na VPS, independente da duração do download (incluindo vídeos longos de 10+ minutos).
- RNF-02: O stderr completo do yt-dlp é registrado em log com nível ERROR e identificação do `task_id` em toda falha.
- RNF-03: O arquivo de cookies, quando utilizado, tem permissão 0600, caminho fora do repositório, e seu conteúdo nunca aparece em log nem em resposta HTTP.
- RNF-04: A suíte pytest passa 100% e o `pip-audit` reporta 0 vulnerabilidades conhecidas nas dependências de `requirements.txt`.

## FLEXIBLE (Implementation Suggestions)
- Task store: dicionário em memória como hoje (`active_downloads`), estendido com campo `status`; persistência não é necessária para o escopo.
- Background: `asyncio.create_task` por download ou fila simples com workers; não introduzir Celery/Redis para este escopo.
- Atualização periódica do yt-dlp: cron semanal (`pip install -U yt-dlp` no venv) ou systemd timer; documento o escolhido no README.
- Nomes de env vars sugeridos: `BAIXA_COOKIES_FILE`, `BAIXA_PROXY_URL` (prefixo `BAIXA_` para evitar colisão).
- Logging: módulo `logging` padrão do Python com formato `%(asctime)s %(levelname)s %(task_id)s %(message)s`.
- Cleanup de arquivos antigos: varredura de diretórios temporários órfãos (`baixa_yt_*`) com mais de 24h na inicialização da aplicação.
- Adicionar `cookies.txt` e `*.cookies.txt` ao `.gitignore`.

## Acceptance Criteria Summary
| ID | Criterion | Testable? |
|----|-----------|-----------|
| RF-01 | Saída --verbose + causa raiz capturadas antes da correção | Sim |
| RF-02 | Tabela yt-dlp/ffmpeg/Python VPS vs local com divergências | Sim |
| RF-03 | yt-dlp na última estável + agendamento periódico documentado | Sim |
| RF-04 | `--cookies` via `BAIXA_COOKIES_FILE`; fora do git; ausente se unset | Sim |
| RF-05 | `--proxy` via `BAIXA_PROXY_URL`; desligado por padrão; sem proxy pago | Sim |
| RF-06 | /api/convert responde antes do fim do download; status consultável com 4 estados | Sim |
| RF-07 | Mensagem amigável exata na tela; stderr completo só no log | Sim |
| RF-08 | 2 URLs (música + vídeo longo) baixáveis pela tela na VPS | Sim |
| RF-09 | Fluxo local intacto; pytest atual passa | Sim |
| RF-10 | Zero segredos no git; env vars listadas para o Leonardo | Sim |
| UI-01 | Mensagem pt-BR exata, sem stack trace | Sim |
| UI-02 | Tela mostra status processando→concluído/falha sem reload | Sim |
| CT-01 | 202 + {task_id, status_url} sem aguardar download | Sim |
| CT-02 | Estados/campos do status endpoint conforme contrato | Sim |
| CT-03 | Download endpoint com semântica inalterada | Sim |
| RNF-01 | /api/convert ≤ 2s na VPS para vídeo longo | Sim |
| RNF-02 | Log ERROR com stderr completo + task_id | Sim |
| RNF-03 | Cookies 0600, fora do repo, nunca logado/exposto | Sim |
| RNF-04 | pytest 100% + pip-audit 0 vulnerabilidades | Sim |