# 02 — Verificação do proxy: IP de saída, país e rotação

- **Data (UTC):** 2026-12-29 20:50
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-02, RNF-01, RNF-04
- **Fonte da credencial:** `BAIXA_PROXY_URL` lida do ambiente do processo `baixa-music.service` (nunca impressa integralmente; usuário/senha/sessão mascarados).

## Configuração observada (estrutura, sem segredos)

```text
PROXY_HOST_MASKED: gw.dataimpulse.com:823
URL_CONTAINS_COUNTRY_PARAM: us
URL_CONTAINS_SESSID: True
URL_CONTAINS_FIXED_SESSION_PATTERN: True
```

- A URL já carrega parâmetro de país (`__cr.us`) e identificador de sessão (`sessid...`) no login — valores concretos omitidos por RNF-01.

## IP de saída e país (via proxy)

Comando de verificação (repetido 6 vezes em sequência, 1s de intervalo):

```text
curl -sS --max-time 20 --proxy "$BAIXA_PROXY_URL" https://ipinfo.io/json
```

Resultado sanitizado:

```text
REQ_1: ip=104.4.99.92 country=US region=Ohio city=Canal Winchester org=AS7018 AT&T Enterprises, LLC
REQ_2: ip=104.4.99.92 country=US region=Ohio city=Canal Winchester org=AS7018 AT&T Enterprises, LLC
REQ_3: ip=104.4.99.92 country=US region=Ohio city=Canal Winchester org=AS7018 AT&T Enterprises, LLC
REQ_4: ip=104.4.99.92 country=US region=Ohio city=Canal Winchester org=AS7018 AT&T Enterprises, LLC
REQ_5: ip=104.4.99.92 country=US region=Ohio city=Canal Winchester org=AS7018 AT&T Enterprises, LLC
REQ_6: ip=104.4.99.92 country=US region=Ohio city=Canal Winchester org=AS7018 AT&T Enterprises, LLC
```

- **IP de saída:** `104.4.99.92`
- **País do IP:** `US` (Estados Unidos) — Ohio, Canal Winchester; AS7018 AT&T Enterprises, LLC

## Variação do IP dentro de um único download

Um download proxy-only real (`https://www.youtube.com/watch?v=dQw4w9WgXcQ`, exit 0, 1 arquivo gerado) foi executado com consultas ao `ipinfo.io` via mesmo proxy antes, a cada ~2s durante, e depois do download:

```text
BEFORE_DOWNLOAD: ip=104.4.99.92 country=US
DURING_DOWNLOAD:
  t=0.3s ip=104.4.99.92 country=US
  t=2.59s ip=104.4.99.92 country=US
  t=4.91s ip=104.4.99.92 country=US
  t=7.22s ip=104.4.99.92 country=US
  t=9.64s ip=104.4.99.92 country=US
  t=11.96s ip=104.4.99.92 country=US
  t=14.26s ip=104.4.99.92 country=US
AFTER_DOWNLOAD: ip=104.4.99.92 country=US
DOWNLOAD_EXIT_CODE: 0 files=1
```

## Conclusão

- O proxy está efetivamente em uso: saída por `104.4.99.92`, país `US`.
- O IP **não variou** entre as 6 requisições sequenciais nem durante as 7 amostras de um único download (sticky dentro da sessão configurada).
- Nenhum segredo (usuário, senha ou sessão do proxy) presente neste artefato.
