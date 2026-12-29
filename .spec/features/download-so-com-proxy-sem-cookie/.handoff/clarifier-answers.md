# Clarifier answers — download-so-com-proxy-sem-cookie (2026-12-29)

Respostas do desenvolvedor às 5 perguntas da fase analyze (SPEC v1.0).

## Q-01 — Critério de sucesso: SUCESSO PARCIAL (declarado explicitamente)

- Conteúdo geral = proxy-only vira o **padrão de produção**
- Música de gravadora = cookies mantidos como **fallback documentado**
  (bloqueio DRM issue yt-dlp #12563 é upstream, oscila por ondas)
- RF-08 AC com escopo limitado a conteúdo geral; RF-09 cobre o caso parcial
  com documentação clara da limitação

## Q-02 — Evidência prévia: TENTATIVAS FRESCAS

- Evidência de 2026-12-29 vale como **contexto/background** apenas
- Cada uma das 3 correções (sticky+BR, player clients, PO token) ganha
  **tentativa fresca com artefato datado** no evidence dir — ondas de DRM
  viram resultados entre runs
- RF-02 (IP/país/rotação do proxy) não tem evidência prévia: fresh sempre

## Q-03 — PO Token no código: MANTER INCONDICIONAL

- `fetch_pot=always` permanece forçado incondicionalmente (como hoje,
  downloader.py:87-90) — sem mudança de código
- RF-07 vira **verificação + evidência + documentação** (confirmar provider
  rodando, versão, doc oficial), não mudança de código
- CT-02(c) sobre env var de PO token: reescrever ou remover

## Q-04 — Composição do proxy: URL EMBUTIDA, SEM CÓDIGO NOVO

- Parâmetros sticky/país seguem embutidos direto na `BAIXA_PROXY_URL` no
  deploy (como já funciona na VPS hoje: `LOGIN__cr.us;sessid.baixa001:SENHA@gw.dataimpulse.com:823`)
- RF-05, CT-02 (item de composição) e RNF-02 reescritos: docs do padrão de
  URL + teste de aceitação/validação da URL (se aplicável), **sem** código
  de composição no `download_audio`

## Q-05 — Watchdog: ITEM EXPLÍCITO NO ENTREGÁVEL

- A decisão do watchdog de cookies (URL de teste passa a conteúdo geral +
  env próprio, sem depender do cookies.txt do app) vira **item explícito**
  do entregável da configuração vencedora (RF-08/RF-09)
- Acoplado a Q-01: se proxy-only vira padrão, watchdog para de testar com
  cookies e para de alertar sobre cookie morto (evita spam 4x/dia)