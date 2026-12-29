# Phases: corrigir-baixa-musicas-na-vps

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/corrigir-baixa-musicas-na-vps/PHASES.md`.

## Phase 1: Diagnóstico na VPS (evidência antes da correção)

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Reproduzir a falha na VPS com --verbose e registrar a causa raiz
      Arquivos: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/vps-verbose.md`
      Mudança: executar manualmente na VPS o mesmo comando que app/downloader.py:26-40 monta, acrescentando `--verbose`, com URL de teste; capturar a saída completa; conferir logs da aplicação e do servidor web; verificar bloqueio de IP de datacenter, ffmpeg/PATH, permissões de escrita e espaço em disco; registrar a causa raiz antes de qualquer commit de correção
      Cobre: RF-01
      Acceptance criteria: o arquivo de evidência contém a saída `--verbose` completa + a causa raiz documentada, criado antes do primeiro commit de correção
      Testes: evidência textual em `evidence/vps-verbose.md`
- [ ] T02 — Documentar tabela comparativa de versões VPS vs local
      Arquivos: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/versoes-vps-vs-local.md`
      Mudança: coletar yt-dlp, ffmpeg e Python (e Node/Deno, se presente) na VPS e local; montar tabela comparativa listando cada divergência e comparar o yt-dlp com a última estável publicada
      Cobre: RF-02
      Acceptance criteria: a tabela cobre yt-dlp, ffmpeg e Python nos dois ambientes e lista cada divergência encontrada
      Testes: evidência documental em `evidence/versoes-vps-vs-local.md`

## Phase 2: Ambiente VPS: yt-dlp atualizado + atualização periódica

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T03 — Atualizar yt-dlp na VPS e instalar mecanismo de atualização periódica
      Arquivos: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md` (cron/systemd timer da VPS, fora do repo)
      Mudança: se T02 mostrar versão anterior à última estável, `pip install -U yt-dlp` no venv da VPS; instalar agendamento periódico (cron semanal ou systemd timer) e registrar o mecanismo escolhido e a frequência na evidência
      Cobre: RF-03
      Acceptance criteria: `yt-dlp --version` na VPS retorna a última versão estável; a evidência contém o agendamento instalado com frequência definida
      Testes: verificação de versão na VPS + evidência em `evidence/atualizacao-ytdlp.md`

## Phase 3: Flags condicionais no subprocesso: cookies e proxy

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T04 — Suporte a cookies via BAIXA_COOKIES_FILE
      Arquivos: `app/downloader.py`, `.gitignore`
      Mudança: em `download_audio`, ler `os.environ.get("BAIXA_COOKIES_FILE")`; se definida e o arquivo existir, append `--cookies <caminho>` ao cmd; se ausente, a flag não aparece; nunca logar nem retornar o conteúdo; adicionar `cookies.txt` e `*.cookies.txt` ao `.gitignore`
      Cobre: RF-04, RF-10, RNF-03
      Acceptance criteria: com a variável definida o subprocesso contém `--cookies <caminho>`; com a variável ausente a flag não aparece; o caminho resolvido está fora do repositório
      Testes: `tests/test_downloader.py` — flag presente/ausente conforme a env var
- [ ] T05 — Suporte a proxy via BAIXA_PROXY_URL
      Arquivos: `app/downloader.py`
      Mudança: em `download_audio`, ler `os.environ.get("BAIXA_PROXY_URL")`; se definida, append `--proxy <url>` ao cmd; se ausente (padrão), nenhum proxy é utilizado; nenhum proxy pago é contratado ou configurado
      Cobre: RF-05
      Acceptance criteria: variável ausente gera comando sem flag de proxy; variável definida gera flag `--proxy <url>` presente
      Testes: `tests/test_downloader.py` — flag de proxy condicional à env var

## Phase 4: Execução em background, status e logging

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T06 — Schemas de resposta 202 e status de tarefa
      Arquivos: `app/schemas.py`
      Mudança: novo enum `TaskStatus` (pending/processing/completed/failed); novo `ConvertAcceptedResponse {task_id, status_url}` (CT-01); novo `TaskStatusResponse {task_id, status, download_url?, error_message?}` (CT-02); manter `ConvertRequest`/`AudioFormat`; ajustar `ConvertResponse` obsoleto
      Cobre: CT-01, CT-02, RF-06
      Acceptance criteria: os schemas validam os 4 estados; `download_url` só em `completed`; `error_message` só em `failed`
      Testes: `tests/test_api.py` — validação pydantic dos novos schemas
- [ ] T07 — Download em background com task store de status
      Arquivos: `app/main.py`
      Mudança: reescrever `convert_video` (main.py:37-66): registrar a tarefa como `pending` em `active_downloads`, disparar o pipeline via `asyncio.create_task` (worker que transiciona pending → processing → completed/failed e grava file_path/temp_dir/erro amigável) e retornar HTTP 202 com `{task_id, status_url}` imediatamente, em ≤ 2s
      Cobre: RF-06, CT-01, RNF-01, RF-09
      Acceptance criteria: a resposta de `POST /api/convert` retorna antes do término do subprocesso yt-dlp, com status 202 e `{task_id, status_url}`
      Testes: `tests/test_api.py` — 202 imediato com mock de download lento + transição de estados
- [ ] T08 — Endpoint GET /api/status/{task_id}
      Arquivos: `app/main.py`
      Mudança: novo handler: HTTP 404 para task_id desconhecido; HTTP 200 com `{task_id, status, download_url?, error_message?}`; em `failed`, `error_message` = exatamente "Não foi possível baixar este vídeo agora. Tente outro link." (nunca stderr); em `completed`, `download_url = /api/download/{task_id}`
      Cobre: RF-06, CT-02, RF-07
      Acceptance criteria: endpoint retorna um dos estados pending/processing/completed/failed com os campos do contrato CT-02; 404 para task_id desconhecido; resposta de falha sem stderr
      Testes: `tests/test_api.py` — estados, 404 e mensagem amigável
- [ ] T09 — Logging estruturado: stderr completo em log, nunca na resposta
      Arquivos: `app/main.py`, `app/downloader.py`
      Mudança: configurar `logging` com formato `%(asctime)s %(levelname)s %(task_id)s %(message)s`; o worker registra o stderr completo do yt-dlp em nível ERROR com task_id em toda falha; remover o vazamento de erro técnico das respostas HTTP (main.py:49 e 51); conteúdo/caminho de cookies nunca aparece em log
      Cobre: RF-07, RNF-02, RNF-03
      Acceptance criteria: a resposta HTTP de falha não contém stderr; o log contém o stderr completo com o task_id
      Testes: `tests/test_api.py` — resposta sem stderr + `caplog` com stderr completo e task_id

## Phase 5: Frontend: polling e mensagem amigável

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T10 — Frontend: polling de status e mensagem amigável exata
      Arquivos: `app/static/index.html`
      Mudança: reescrever o handler de submit (index.html:179-218): após o 202, fazer polling de `GET /api/status/{task_id}` (1–2s) sem recarregar a página; transições processando → concluído (link de download + auto-download) ou falha com o texto exato "Não foi possível baixar este vídeo agora. Tente outro link." sem stack trace; remover leitura de title/download_url da resposta do convert
      Cobre: UI-01, UI-02, RF-07
      Acceptance criteria: a tela transiciona de "processando" para "concluído" (com link de download) ou "falha" (com a mensagem exata de UI-01) sem recarregar a página e sem exibir stderr
      Testes: validação manual na tela + inspeção do HTML confirma a string exata da mensagem

## Phase 6: Testes e documentação

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T11 — Atualizar e expandir a suíte de testes
      Arquivos: `tests/test_api.py`, `tests/test_downloader.py`
      Mudança: adaptar `test_convert_success` (200 → 202 + polling) e `test_convert_yt_dlp_failure` (422 com stderr → 202 + status failed com mensagem amigável); novos casos: status 404, transição de estados, flags --cookies/--proxy condicionais, log ERROR com stderr + task_id; suíte 100% verde
      Cobre: RF-09, RNF-04, RF-04, RF-05, RF-06, RF-07
      Acceptance criteria: `pytest` executa com 100% de aprovação cobrindo os novos contratos e flags
      Testes: `pytest` — 100% dos testes passando
- [ ] T12 — Segurança e documentação para o Leonardo
      Arquivos: `README.md`
      Mudança: seção "Variáveis de ambiente" documentando `BAIXA_COOKIES_FILE` (onde colocar o cookies.txt, permissão 0600, fora do repo, como exportar do navegador) e `BAIXA_PROXY_URL` (desligado por padrão, proxy pago só com aprovação); documentar o mecanismo de atualização periódica do yt-dlp instalado em T03 com frequência; resumo das ações manuais do Leonardo; verificar nenhum arquivo tracked com segredos
      Cobre: RF-10, RF-03, RNF-03
      Acceptance criteria: README lista as duas variáveis com instruções de onde colocar o cookies.txt; `git ls-files` não retorna cookies/tokens/segredos
      Testes: `git ls-files | grep -iE 'cookies|token|secret'` retorna vazio

## Phase 7: Validação final VPS + local

Antes de implementar, leia:
1. `.spec/features/corrigir-baixa-musicas-na-vps/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/corrigir-baixa-musicas-na-vps/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T13 — Validação final: VPS (2 URLs) + local + auditoria
      Arquivos: `.spec/features/corrigir-baixa-musicas-na-vps/evidence/validacao-final.md`
      Mudança: deploy na VPS e restart do serviço; testar pela interface 2 URLs distintas (1 música + 1 vídeo longo de 10+ min) até o arquivo ser baixável pela tela; registrar task_ids/logs/arquivos; validar localmente MP3/M4A/WAV pelos mesmos endpoints; rodar `pytest` e `pip-audit`; limpar caches e reiniciar o necessário
      Cobre: RF-08, RF-09, RNF-01, RNF-04
      Acceptance criteria: evidência das 2 URLs bem-sucedidas na VPS via interface (task_ids/logs/arquivos baixados); fluxo local intacto; `pytest` 100% e `pip-audit` com 0 vulnerabilidades
      Testes: evidência em `evidence/validacao-final.md` + `pytest` + `pip-audit`