# Phases: download-so-com-proxy-sem-cookie

Gerado por /plan a partir de PLAN.md — view executável para `./ralph.sh .spec/features/download-so-com-proxy-sem-cookie/PHASES.md`.

## Phase 1: Diagnóstico na VPS — evidência antes de qualquer correção

Antes de implementar, leia:
1. `.spec/features/download-so-com-proxy-sem-cookie/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/download-so-com-proxy-sem-cookie/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T01 — Reprodução proxy-only com stderr exato na VPS
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/01-reproducao-proxy-only.md`
      Mudança: Na VPS (root@2.24.101.80, /opt/projects/baixa-music), executar download de teste SEM cookies (apenas BAIXA_PROXY_URL ativa) para conteúdo geral e música de gravadora; registrar stderr completo sanitizado (sem senha/sessão do proxy nem valores de cookie) no artefato datado, antes de qualquer commit de correção
      Cobre: RF-01, RNF-01, RNF-04
      Acceptance criteria: Artefato datado existe com a mensagem de erro completa do yt-dlp sanitizada (zero segredos), produzido antes do primeiro commit de correção
      Testes: revisão manual do artefato — stderr completo presente, zero segredos, data anterior ao primeiro commit de correção
- [ ] T02 — Verificação do proxy: IP de saída, país, rotação
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/02-verificacao-proxy.md`
      Mudança: Confirmar na VPS que o proxy está em uso: IP de saída via proxy, país do IP e se o IP muda entre requisições do mesmo download (sticky vs rotativo); comandos de verificação com saída sanitizada, sem código
      Cobre: RF-02, RNF-01, RNF-04
      Acceptance criteria: Artefato registra IP de saída via proxy, país do IP e a observação sobre variação dentro de um único download
      Testes: revisão manual do artefato
- [ ] T03 — Versões yt-dlp/ffmpeg/Node + atualização se atrasado
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/03-versoes.md`
      Mudança: Registrar versões de yt-dlp, ffmpeg e Node.js da VPS; comparar o yt-dlp com a última estável do PyPI; se atrasado, atualizar no .venv e repetir o teste proxy-only do T01 com evidência do re-teste
      Cobre: RF-03, RNF-04
      Acceptance criteria: Artefato contém as 3 versões (yt-dlp, ffmpeg, Node); se o yt-dlp estava atrasado, existe evidência do re-teste pós-atualização
      Testes: revisão manual do artefato

## Phase 2: Tentativas de correção — uma por vez, ordem fixa RF-04

Antes de implementar, leia:
1. `.spec/features/download-so-com-proxy-sem-cookie/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/download-so-com-proxy-sem-cookie/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T04 — Tentativa 1: sticky + país Brasil embutidos na BAIXA_PROXY_URL (deploy, sem código)
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/04-sticky-br.md`, deploy VPS (BAIXA_PROXY_URL no drop-in systemd proxy.conf)
      Mudança: Reconfigurar BAIXA_PROXY_URL no deploy embutindo sessão fixa + país Brasil no login (padrão LOGIN__cr.br;sessid.<id>:SENHA@gw.dataimpulse.com:823), sem código de composição (o comando continua recebendo a URL integral e verbatim); testar fresco conteúdo geral + música de gravadora sem cookies; registrar config testada + resultado exato
      Cobre: RF-04 (tentativa 1), RF-05, RNF-01, RNF-04
      Acceptance criteria: Evidência datada identifica a configuração testada e o erro/sucesso exato; nenhuma tentativa combina duas correções não avaliadas individualmente; nenhum código de composição é adicionado a download_audio
      Testes: revisão manual da evidência datada
- [ ] T05 — Env BAIXA_PLAYER_CLIENTS no cmd builder + testes de seleção
      Arquivos: `app/downloader.py`, `tests/test_downloader.py`
      Mudança: No cmd builder de download_audio (downloader.py:79-115), ler BAIXA_PLAYER_CLIENTS do ambiente; se definida, o --extractor-args usa player_client=<valor configurado> mantendo fetch_pot=always concatenado; se ausente, o default atual player_client=tv,android,web permanece idêntico (downloader.py:90); seguir o padrão env-check + cmd += [flag] (docs/agents/domain_rules.md:57-65); --proxy e cookies permanecem como estão
      Cobre: RF-06, CT-02, RNF-02
      Acceptance criteria: Com a variável definida, o comando contém player_client=<valor configurado>; sem a variável, o comando contém player_client=tv,android,web (default preservado); fetch_pot=always permanece em ambos os casos
      Testes: `tests/test_downloader.py` — 2 testes novos: (1) com BAIXA_PLAYER_CLIENTS=web_safari,mweb o comando contém player_client=web_safari,mweb; (2) sem a env o comando contém player_client=tv,android,web
- [ ] T06 — Tentativa 2: player clients alternativos via env (fresca)
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/05-player-clients.md`, env BAIXA_PLAYER_CLIENTS na VPS por tentativa
      Mudança: Com o código do T05 deployado na VPS, testar conjuntos alternativos de player clients via BAIXA_PLAYER_CLIENTS — um conjunto por vez, escolhidos frescos na data (clientes prévios são background apenas, Q-02), mantendo o proxy; registrar config testada + resultado exato por run
      Cobre: RF-04 (tentativa 2), RF-06, RNF-01, RNF-04
      Acceptance criteria: Evidência datada por conjunto testado, em ordem cronológica compatível com a ordem fixa; nenhuma tentativa combina duas correções não avaliadas individualmente nem reaproveita a evidência prévia de 2026-12-29 como resultado próprio
      Testes: revisão manual da evidência datada por conjunto
- [ ] T07 — Tentativa 3: PO token provider verificado + evidência (sem código)
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/06-po-token.md`
      Mudança: Verificar o provider bgutil em execução na VPS (porta 127.0.0.1:4416, versão do container), atualizar se atrasado conforme doc oficial do plugin e referenciá-la; rodar teste proxy-only com o provider ativo e registrar resultado; sem mudança de código — fetch_pot=always permanece forçado incondicionalmente (downloader.py:87-90) e nenhuma env var de PO token é introduzida
      Cobre: RF-07, RF-04 (tentativa 3), RNF-01, RNF-04
      Acceptance criteria: Evidência do provider respondendo (porta/versão) + referência à doc oficial + resultado proxy-only com provider ativo; nenhuma alteração de código no --extractor-args nesta tentativa
      Testes: revisão manual da evidência

## Phase 3: Decisão e deploy da configuração vencedora

Antes de implementar, leia:
1. `.spec/features/download-so-com-proxy-sem-cookie/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/download-so-com-proxy-sem-cookie/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T08 — Relatório final: resultado por tentativa + decisão do watchdog
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/relatorio-final.md`
      Mudança: Consolidar o resultado de cada tentativa (T04, T06, T07) com seu erro/sucesso exato; declarar o caso parcial esperado (conteúdo geral = proxy-only, música de gravadora = bloqueio DRM issue yt-dlp #12563 com cookies como fallback documentado); registrar como item explícito a decisão do watchdog (BAIXA_WATCHDOG_TEST_URL → conteúdo geral + env próprio no watchdog.env, sem depender do cookies.txt do app)
      Cobre: RF-08, RF-09
      Acceptance criteria: Relatório lista cada tentativa com seu erro exato, documenta a limitação DRM com referência à issue #12563 e registra a decisão do watchdog aplicada
      Testes: revisão manual do relatório
- [ ] T09 — Deploy: proxy-only padrão para conteúdo geral + watchdog reconfigurado
      Arquivos: deploy VPS (envs do drop-in systemd proxy.conf + watchdog.env), `.spec/features/download-so-com-proxy-sem-cookie/evidence/07-validacao-final.md`
      Mudança: Aplicar a configuração vencedora na VPS: cookies fora do caminho padrão (deploy sem BAIXA_COOKIES_FILE no fluxo padrão — fallback opcional documentado), proxy-only como padrão para conteúdo geral; reconfigurar o watchdog (BAIXA_WATCHDOG_TEST_URL → conteúdo geral, watchdog.env com env próprio sem depender do cookies.txt do app); reiniciar uvicorn com 1 worker; sem mudança de código
      Cobre: RF-08, RF-10, Q-05
      Acceptance criteria: Evidência da configuração aplicada (variáveis + passos) e do ciclo do watchdog observado sem alerta de cookie morto; cookies ausentes do caminho padrão
      Testes: revisão manual + evidência da config aplicada na VPS

## Phase 4: UI e documentação

Antes de implementar, leia:
1. `.spec/features/download-so-com-proxy-sem-cookie/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/download-so-com-proxy-sem-cookie/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T10 — UI: texto informativo de cookies (sem formulário)
      Arquivos: `app/static/index.html`, `tests/test_api.py`
      Mudança: Adicionar texto informativo pt-BR na SPA sobre cookies como último recurso opcional de servidor, incluindo o aviso para usar conta Google separada, nunca a principal — apenas texto, sem formulário, campo de entrada, upload ou endpoint
      Cobre: UI-01, RF-10
      Acceptance criteria: A SPA contém o texto informativo com o aviso de conta separada e não contém nenhum elemento de entrada/envio de cookies
      Testes: `tests/test_api.py` — teste novo: GET / retorna página contendo o texto informativo e sem elemento de upload/input de cookies
- [ ] T11 — Docs: README (env vars, padrão de URL do proxy, cookies fallback) + cookies-watchdog
      Arquivos: `README.md`, `docs/cookies-watchdog.md`
      Mudança: README — documentar BAIXA_PLAYER_CLIENTS (nome, efeito, default tv,android,web), o padrão de URL do BAIXA_PROXY_URL (sessão fixa + país embutidos no login, composição no deploy sem código) e cookies como fallback opcional de servidor; corrigir a linha stale :47 (cita POST /api/cookies removido); docs/cookies-watchdog.md — nova configuração do watchdog (URL de teste → conteúdo geral, env próprio, papel dos cookies como fallback)
      Cobre: RF-05, RF-08, RF-09, CT-02
      Acceptance criteria: README documenta a única nova env var (BAIXA_PLAYER_CLIENTS, opt-in, default idêntico ao atual) e o padrão de URL do proxy; linha stale :47 corrigida; docs/cookies-watchdog.md reflete a reconfiguração do watchdog
      Testes: revisão manual de docs (tarefa documental, sem teste automatizado)

## Phase 5: Validação final

Antes de implementar, leia:
1. `.spec/features/download-so-com-proxy-sem-cookie/SPEC.md` — requisitos RIGID que esta fase cobre
2. `.spec/features/download-so-com-proxy-sem-cookie/PLAN.md` — decomposição completa, dependências e riscos

- [ ] T12 — Validação final pela interface do site em produção
      Arquivos: `.spec/features/download-so-com-proxy-sem-cookie/evidence/07-validacao-final.md`
      Mudança: Validar pela interface do site em produção (não só CLI): (a) download completo de conteúdo geral SEM cookies com a configuração vencedora; (b) busca por termo retornando resultados na tela; (c) conversão iniciada por URL colada; (d) música de gravadora conforme o fallback documentado; registrar passos e resultados no artefato
      Cobre: RF-08, RF-11, RNF-03
      Acceptance criteria: Evidência pós-mudança dos 4 fluxos pela interface em produção, incluindo download completo de conteúdo geral sem cookies com a configuração vencedora documentada
      Testes: manual via interface em produção — evidência no artefato
- [ ] T13 — Suíte pytest 100% + guard test mantido
      Arquivos: `tests/` (execução; nenhum arquivo novo além dos criados em T05/T10)
      Mudança: Rodar a suíte completa (71 testes atuais + novos de T05/T10); confirmar que o guard test_upload_cookies_route_removed_returns_404 (tests/test_api.py:671) passa e que nenhum endpoint novo foi criado; registrar a contagem final no entregável
      Cobre: RNF-02, RF-10, CT-01, CT-02
      Acceptance criteria: pytest 100% verde (71 + novos, incluindo ≥ 1 teste de seleção de player client e o teste do texto da SPA); POST /api/cookies retorna 404; nenhum endpoint novo criado
      Testes: `.venv/bin/pytest` — suíte 100% verde
