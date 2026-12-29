# Baixa Músicas: baixar só com proxy, sem cookie

Projeto: baixa-youtube (Python), em https://baixa.lgfsoft.com.br/, rodando na
VPS. Situação: o proxy residencial do DataImpulse já está contratado e
configurado (BAIXA_PROXY_URL), mas o download ainda só passa quando o arquivo
de cookies é usado. Objetivo: diagnosticar por que o proxy sozinho não basta
e fazer o download funcionar sem cookie, se for possível. O cookie pode ficar
como último recurso, mas não como caminho padrão.

## Diagnóstico primeiro, com evidência

1. Reproduzir na VPS um download de teste SEM cookies, só com o proxy, e
   registrar o erro exato do yt-dlp (mensagem completa no log, sem expor
   senha do proxy nem conteúdo de cookie).
2. Confirmar que o proxy está realmente sendo usado: IP de saída via proxy,
   país desse IP e se ele muda entre requisições do mesmo download.
3. Verificar versões: yt-dlp, ffmpeg e runtime JS. Atualizar o yt-dlp para a
   versão mais recente se estiver atrasado e repetir o teste.

## Correções a testar, nesta ordem, uma de cada vez

1. Sessão fixa (sticky) + país Brasil no proxy (parâmetros no login,
   conforme documentação DataImpulse).
2. Cliente alternativo do yt-dlp: player clients diferentes (android, ios,
   tv, web_safari) via extractor-args, mantendo o proxy.
3. PO Token: provedor bgutil-ytdlp-pot-provider (já instalado na VPS via
   Docker em 127.0.0.1:4416 — confirmar/atualizar/documentar conforme doc
   oficial do plugin).
4. Se alguma combinação funcionar: configuração padrão + documentar
   README/.env.example as variáveis + cookies apenas como último recurso
   opcional.

## Se nada resolver sem cookie

- Relatório claro: qual erro persiste em cada tentativa e por quê.
- Manter o cookie como caminho (config de servidor), com segurança reforçada
  (arquivo fora do repo, permissão restrita, nunca logar conteúdo) e texto
  na tela avisando para usar conta Google separada, nunca a principal.

## Validação

- Download completo na VPS sem cookies (se funcionar), pela interface do
  site, não só CLI.
- Busca por nome e colar URL continuam funcionando.
- pytest + testes novos (montagem da URL do proxy com sessão/país, escolha
  do player client, presença do PO Token quando configurado).
- Relatório final: diagnóstico, correção que funcionou (ou nenhuma),
  arquivos alterados, passos de deploy (variáveis, PO Token, reinício).

## Fora de escopo

- Anúncios/AdSense.
- Login do YouTube/Google ao usuário na tela.
- Expor senha do proxy ou conteúdo de cookies em log/commit/resposta.

## Decisões do desenvolvedor (checkpoint §3, 2026-12-29)

- Tier: complete (10 ACs confirmadas)
- Cookies na tela: **SÓ TEXTO informativo** — sem reintroduzir upload UI/rota;
  o guard test test_upload_cookies_route_removed_returns_404 (tests/test_api.py:671)
  CONTINUA valendo. Cookies seguem como config de servidor (env/arquivo).
- Evidência prévia de HOJE (2026-12-29) como ponto de partida do diagnóstico:

### Evidência prévia coletada em 2026-12-29

- Proxy US sticky (`LOGIN__cr.us;sessid.baixa001`), SEM cookies:
  conteúdo geral PASSA (Rick Astley 6,4 MB; Big Buck Bunny 10min 18 MB,
  ambos pela interface em produção)
- Sem cookies, música de gravadora (Gustavo Mioto — Sony Music BR) FALHA:
  "This video is DRM protected" / "Requested format is not available"
  (experimento DRM do YouTube, issue yt-dlp #12563 — oscila por ondas;
  atingia até conteúdo geral às 16:42, depois recuou)
- Pool BR sem cookies: bot-check em teste às ~15h (bunny); pool FR idem;
  pool US era o limpo
- PO token provider JÁ instalado e rodando (docker bgutil em
  127.0.0.1:4416, fetch_pot=always forçado no downloader)
- Com proxy + cookies válidos: TUDO passava (DNA, DVD track, geral) às 15:20
- Clientes testados sem sucesso p/ DRM às ~16:45: web_safari e mweb
  (bot-check), android,web (formato), android_vr (403 sem GVS PO token)
- yt-dlp 2026.12.12 era a última do PyPI às 16:50
- Cron yt-dlp semanal (domingo 04:00) + watchdog de cookies a cada 6h
  (Telegram) já operacionais