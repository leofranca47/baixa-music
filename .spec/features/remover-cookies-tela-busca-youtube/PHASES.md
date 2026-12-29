# Phases: remover-cookies-tela-busca-youtube

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/remover-cookies-tela-busca-youtube/PHASES.md`.

## Phase 1: Diagnóstico na VPS (evidência antes de qualquer correção)

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Coletar o stderr real da tarefa 9a3ef711 na VPS e nomear a causa raiz
      Arquivos: `.spec/features/remover-cookies-tela-busca-youtube/evidence/diagnostico-vps.md` (novo, evidência)
      Mudança: Na VPS `baixa-vps` (`root@2.24.101.80`), coletar o stderr completo da tarefa `9a3ef711-a86e-420e-89d5-b15dba4d9b64` via `journalctl -u baixa-music --no-pager`. Checar as 4 hipóteses em ordem: versão do yt-dlp no venv (`pip show yt-dlp`), sessão dos cookies de produção (`SID`/`LOGIN_INFO`/`SAPISID`), health do PO token provider (`curl http://127.0.0.1:4416`), teste manual do yt-dlp com `https://www.youtube.com/watch?v=jNQXAC9IVRw` reproduzindo as flags de `download_audio` (`app/downloader.py:134-163`). Documentar trecho real do stderr + causa raiz nomeada, com data. NENHUMA correção neste passo.
      Cobre: RF-01
      Acceptance criteria: `evidence/diagnostico-vps.md` existe, cita trecho real do stderr coletado e nomeia a causa raiz, com data anterior a qualquer correção.
      Testes: evidência textual versionada — nenhuma alteração de código nesta fase.

## Phase 2: Correção do download em produção

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T02 — Aplicar a correção da causa raiz e validar o download na VPS
      Arquivos: condicional à evidência de T01 — venv da VPS (yt-dlp) e/ou `cookies.txt` de produção (reexport manual) e/ou docker PO token (`127.0.0.1:4416`); código do repo somente se a causa for flag/extractor-args (`app/downloader.py:145`)
      Mudança: Aplicar a correção conforme a causa raiz de T01: (a) yt-dlp velho → `pip install -U yt-dlp` no venv da VPS; (b) cookies expirados → Leonardo reexporta logado e substitui manualmente o `cookies.txt` (config de servidor); (c) PO token down → subir o docker do provider; (d) mudança do player → ajustar `--extractor-args` em `app/downloader.py:145` + pytest verde. Reiniciar o systemd `baixa-music` com exatamente 1 worker (task store em memória — `AGENTS.md` §3/§4). Validar `POST /api/convert` com `jNQXAC9IVRw` → 202 → `completed` com `download_url` não-nulo.
      Cobre: RF-02, RNF-04
      Acceptance criteria: na VPS, POST /api/convert com a URL jNQXAC9IVRw retorna 202 e o status da tarefa chega a `completed` com `download_url` não-nulo, registrado em `evidence/diagnostico-vps.md`.
      Testes: validação manual na VPS registrada na evidência; `pytest` verde se houver mudança de código.

## Phase 3: Backend — remoção do upload de cookies

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T03 — Remover a rota POST /api/cookies do backend
      Arquivos: `app/main.py`
      Mudança: Remover `upload_cookies` (`app/main.py:165-175`) e os imports exclusivos dele: `File`, `UploadFile` (`main.py:6`), `salvar_cookies` e `MAX_COOKIES_SIZE` (`main.py:17-24`). Nenhuma rota substitui — `POST /api/cookies` cai no 404 padrão (RF-03/CT-05). Rotas `/`, `/api/convert`, `/api/status`, `/api/download` intocadas.
      Cobre: RF-03
      Acceptance criteria: `grep -rn "api/cookies" app/` não retorna rota; a aplicação sobe sem ImportError; chamada POST /api/cookies responde 404 (teste em T06).
      Testes: `tests/test_api.py` — teste novo de T06 afirma 404 sem gravar arquivo.
- [ ] T04 — Remover salvar/restaurar cookies do downloader, preservando cookies via env
      Arquivos: `app/downloader.py`
      Mudança: Remover `salvar_cookies` (`downloader.py:52-83`), `_caminho_backup_cookies` (`:29-31`), `restaurar_cookies_se_sobrescrito` (`:32-50`) e a chamada em `download_audio` (`:131`). MANTER: `YTDLP_COOKIES_FILE` (`:13`), precedência de `BAIXA_COOKIES_FILE` (`:158-163`), flag `--cookies` condicional, `_cookies_tem_login` (`:18-25`) e `sanitize_log_text` (`:101`). Ajustar hints de bot-check (`:183-194`) para não instruírem reenvio pela tela (log-only, pt-BR).
      Cobre: RF-04, RF-05
      Acceptance criteria: busca por `salvar_cookies` e `restaurar_cookies` em `app/` não retorna função; app sobe sem ImportError; os testes de cookies-via-env (`tests/test_downloader.py:183,215,302`) passam inalterados.
      Testes: `tests/test_downloader.py` — testes existentes de env passam sem edição.

## Phase 4: SPA — remoção da UI de cookies + suite de cookies

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T05 — Remover o card e o JS de cookies da SPA
      Arquivos: `app/static/index.html`
      Mudança: Remover o Cookies Card (`index.html:105-122`: `cookies-form`, `cookies-file`, `cookies-btn`, `cookies-status`) e o bloco JS de upload (`:279-318`). Nenhum texto pedindo cookies ao usuário permanece. O `convert-form` e o ciclo `showStatus`/`setLoading` ficam intocados.
      Cobre: RF-03, UI-01
      Acceptance criteria: `index.html` não contém `cookies-form`/`cookies-file`/`cookies-status` nem texto voltado ao usuário pedindo cookies; contém o campo de URL e o form de conversão intactos.
      Testes: validação manual local (T12) — render sem qualquer UI de cookies.
- [ ] T06 — Suite: remover testes de upload/backup e afirmar 404 em POST /api/cookies
      Arquivos: `tests/test_api.py`
      Mudança: Remover `test_upload_cookies_*` (`:607,629,645`) e `test_download_audio_restores_backup_*`/`test_download_audio_keeps_broken_file_without_backup` (`:657,695`) — cobrem código removido. Adicionar teste: `POST /api/cookies` (FormData) responde 404 e nenhum arquivo é criado em disco. Manter `test_cookies_path_and_content_never_logged_or_returned` (`:561`) e os testes de env do `test_downloader.py`.
      Cobre: RF-03, RF-04, RNF-05
      Acceptance criteria: `pytest tests/` verde; existe ≥1 teste afirmando 404 em POST /api/cookies; nenhum teste referencia `salvar_cookies`.
      Testes: `tests/test_api.py` — novo teste de 404 sem gravação de arquivo.

## Phase 5: Busca — schemas + search_videos no downloader

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos
3. `.spec/features/remover-cookies-tela-busca-youtube/openapi.yaml` — contrato CT-01 (GET /api/search) que esta fase começa a implementar

- [ ] T07 — Schemas de busca: SearchResult e SearchResponse
      Arquivos: `app/schemas.py`
      Mudança: Adicionar `SearchResult` (`video_id`, `url`, `titulo`, `canal`, `duracao_segundos: Optional[int]`, `thumbnail_url`, `visualizacoes: Optional[int] = None`) e `SearchResponse` (`resultados: List[SearchResult]`, 0–10 itens), docstrings citando CT-01/RF-08, seguindo o estilo de `ConvertAcceptedResponse`/`TaskStatusResponse`.
      Cobre: RF-08, CT-01
      Acceptance criteria: `app/schemas.py` expõe `SearchResult` e `SearchResponse` com todos os campos concretos (nenhum tipo genérico); import de `app.schemas` não falha.
      Testes: `tests/test_api.py` — teste de schema no padrão de `test_convert_accepted_response_schema` (`:190`).
- [ ] T08 — search_videos no downloader: ytsearch10 + extração flat + timeout 30s
      Arquivos: `app/downloader.py`
      Mudança: Nova `async def search_videos(termo: str)` seguindo o padrão de `download_audio`: cmd como lista com `ytsearch10:<termo>` como argumento ÚNICO (RF-13), `--flat-playlist` + `--print json`, sem `--extract-audio` (RF-07), `asyncio.create_subprocess_exec` com `shell=False` (RNF-01); `SEARCH_TIMEOUT_S = 30` + `asyncio.wait_for` com kill do subprocesso ao expirar (RNF-03); parse do JSON, normalização de duração string (`"3:45"` → segundos), visualizações quando presentes; erro/timeout → `DownloaderError` com stderr. Guarda extra: termo > 200 chars → erro amigável pt-BR.
      Cobre: RF-07, RF-08, RF-13, RNF-01, RNF-03
      Acceptance criteria: `search_videos` existe em `app/downloader.py`; nenhum `shell=True`/`os.system` no repo; o termo entra no argv como um único item; nenhum arquivo de mídia é gravado pela busca.
      Testes: `tests/test_downloader.py` (T11) — argv capturado contém `ytsearch10:` único + flag flat, sem `--extract-audio`; metacaracteres passam intactos.

## Phase 6: Busca — rota GET /api/search

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos
3. `.spec/features/remover-cookies-tela-busca-youtube/openapi.yaml` — contrato CT-01 (GET /api/search) implementado por esta fase

- [ ] T09 — Rota GET /api/search (CT-01)
      Arquivos: `app/main.py`
      Mudança: Rota fina chamando `search_videos` (sem camada de serviço — monolito, `docs/agents/architecture.md`). `q` vazio/somente espaços ou > 200 chars → 422 com `detail` amigável pt-BR; sem resultados → 200 com `{"resultados": []}` (RF-10); timeout → 504 amigável; falha do yt-dlp → 502 amigável com stderr técnico SOMENTE no log via `sanitize_log_text` (RF-09, RNF-02); mensagens em pt-BR (RNF-06). Resposta 200: `SearchResponse` (T07).
      Cobre: RF-09, RF-10, CT-01, RNF-02, RNF-06
      Acceptance criteria: `GET /api/search?q=termo` responde 200 com SearchResponse (≤10 itens); q vazio responde 422 amigável; nenhuma resposta contém stderr técnico; todas as mensagens ao usuário em pt-BR.
      Testes: `tests/test_api.py` (T11) — mock do yt-dlp nos 4 casos (sucesso, vazio, falha, timeout).

## Phase 7: Busca — frontend + testes mockados

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T10 — Frontend de busca: campo, estados, cards e botão Baixar
      Arquivos: `app/static/index.html`
      Mudança: Adicionar campo de busca (input + botão "Buscar", acionável por Enter — UI-01) chamando `fetch('/api/search?q=' + encodeURIComponent(termo))`. Estados distinguíveis (UI-03): carregando, "Nenhum resultado", erro amigável pt-BR. Cards (UI-02): N ≤ 10, cada um com `<img>` de miniatura, título, canal, duração (e visualizações quando houver). Botão "Baixar" por card (UI-04) executa o mesmo fluxo do form atual: `POST /api/convert` com `{url, format}` e reaproveita `showStatus`/polling (RF-11). Sem iframe/embed e sem `<video>`/`<audio>` (RF-14); sem login Google/YouTube (UI-05). Campo de colar URL direto permanece (RF-12).
      Cobre: RF-11, RF-12, RF-14, UI-01 a UI-05
      Acceptance criteria: `index.html` contém campo de busca com botão; render de N itens mostra N cards com miniatura/título/canal/duração e botão Baixar cada; HTML renderizado não contém iframe do YouTube nem `<video>`/`<audio>`; form de URL colada segue presente e funcional.
      Testes: validação manual local (T12) — buscar termo, baixar resultado até o fim pelo fluxo existente.
- [ ] T11 — Testes de busca com mock do yt-dlp
      Arquivos: `tests/test_api.py` (+ `tests/test_downloader.py` para o argv)
      Mudança: Testes com mock (padrão `unittest.mock.patch`/`AsyncMock`): sucesso (200, ≤10 itens, 6 campos obrigatórios não-vazios, RF-08); sem correspondência (200 lista vazia, RF-10); yt-dlp falhando (502 amigável, sem stderr na resposta, stderr completo no log via `caplog`, RF-09/RNF-02); timeout (504, resposta < 32s, RNF-03); metacaracteres (`; rm -rf`, `$(...)`) intactos como argumento único (RF-13/RNF-01); termo vazio (422).
      Cobre: RF-07 a RF-13 (ACs), RNF-01, RNF-02, RNF-03, RNF-05
      Acceptance criteria: `pytest tests/` verde com ≥1 teste de busca mockada e ≥1 teste de 404 em POST /api/cookies; teste de vazamento confirma ausência de stderr nas respostas.
      Testes: `pytest` — suite completa verde.

## Phase 8: Suite verde + validação manual local

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T12 — Suite pytest verde + validação manual local
      Arquivos: nenhum (validação; evidência opcional em `evidence/validacao-local.md`)
      Mudança: Rodar `pytest` completo — verde incluindo os novos testes de busca e o 404 da rota de cookies (RNF-05). Validação manual local com `uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` com 1 worker (RNF-04): buscar termo conhecido com resultados (miniatura/duração), baixar um resultado até o fim, colar URL direta até o fim (RF-12), conferir ausência de UI de cookies e POST /api/cookies → 404.
      Cobre: RNF-04, RNF-05, RF-12, RF-14
      Acceptance criteria: `pytest` sai 0; checklist manual local registrado (busca, download de resultado, URL colada, 404 de cookies, ausência de UI de cookies).
      Testes: saída do `pytest` + checklist manual.

## Phase 9: Deploy VPS + limpeza de artefatos + evidência final

Antes de implementar, leia:
1. `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/remover-cookies-tela-busca-youtube/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T13 — Deploy na VPS: limpeza de artefatos, validação final e evidência
      Arquivos: `.spec/features/remover-cookies-tela-busca-youtube/evidence/deploy-vps.md` (novo, evidência); VPS `/opt/projects/baixa-music`
      Mudança: (1) inventário dos artefatos de upload (`cookies.txt`, `cookies.txt.valido`, `cookies.txt.tmp`) — RF-06; (2) apagar SOMENTE `cookies.txt.valido` (o `cookies.txt` vigente PERMANECE como config de servidor via env — RF-05/RF-06); (3) deploy (git pull + restart do systemd `baixa-music` com exatamente 1 worker — RNF-04); (4) validar em produção: download de jNQXAC9IVRw → `completed` com `download_url` (RF-02), busca por termo conhecido com resultados, colar URL direta até o fim, POST /api/cookies → 404; (5) documentar arquivos alterados e ações manuais de deploy para o Leonardo.
      Cobre: RF-02, RF-06, RNF-04, RNF-05
      Acceptance criteria: `evidence/deploy-vps.md` contém o inventário antes/depois, `cookies.txt.valido` não existe mais na VPS, `cookies.txt` vigente permanece no disco, e as validações de produção (download completed, busca, URL colada, 404 cookies) estão registradas com data.
      Testes: evidência em `evidence/deploy-vps.md`; `pytest` local verde (T12).