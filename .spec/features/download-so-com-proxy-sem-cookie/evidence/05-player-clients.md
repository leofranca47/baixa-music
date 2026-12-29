# 05 — Tentativa 2: player clients alternativos via BAIXA_PLAYER_CLIENTS (fresca)

- **Data (UTC):** 2026-12-29 20:50–20:54
- **VPS:** `root@2.24.101.80` — `/opt/projects/baixa-music`
- **Cobre:** RF-04 (tentativa 2), RF-06, RNF-01, RNF-04
- **Ordem fixa:** tentativa 2 de 3, executada após a tentativa 1 (`04-sticky-br.md`). Mantido o proxy da configuração vigente (`__cr.br` com sessão fixa, sem alteração) e **sem cookies** (`BAIXA_COOKIES_FILE` apontando para caminho inexistente e `YTDLP_COOKIES_FILE` inexistente).
- **Freshness (Q-02):** conjuntos escolhidos e executados frescos em 2026-12-29, um conjunto por vez; nenhuma linha deste artefato reutiliza a evidência prévia de 2026-12-29 como resultado próprio.

## Código deployado

- `app/downloader.py` do T05 copiado para `/opt/projects/baixa-music/app/downloader.py` e `baixa-music.service` reiniciado (`active`).
- Linha verificada no deploy: `player_clients = os.environ.get("BAIXA_PLAYER_CLIENTS") or "tv,android,web"`.
- O comando montado usa `--extractor-args youtube:player_client=<BAIXA_PLAYER_CLIENTS>;fetch_pot=always`.

## Runs frescos (um conjunto por vez)

### Run 1 — conjunto `web_safari,mweb`

- **Configuração:** `BAIXA_PLAYER_CLIENTS=web_safari,mweb`, proxy BR sticky, sem cookies
- **Início (UTC):** 2026-12-29 20:50:11
- **Conteúdo geral** — `https://www.youtube.com/watch?v=dQw4w9WgXcQ`
  - Resultado: **SUCESSO** (exit 0)
  - Arquivo: `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster).mp3` (6.403.366 bytes)
  - Duração: 175.76s
- **Música de gravadora** — `https://www.youtube.com/watch?v=EFXAWHXU5Rs` (Sony Music BR)
  - Início (UTC): 2026-12-29 20:53:07
  - Resultado: **SUCESSO** (exit 0)
  - Arquivo: `Sem Hora Pra Voltar (Ao Vivo).mp3` (6.394.088 bytes)
  - Duração: 31.19s

### Run 2 — conjunto `android_vr`

- **Configuração:** `BAIXA_PLAYER_CLIENTS=android_vr`, proxy BR sticky, sem cookies
- **Início (UTC):** 2026-12-29 20:53:38
- **Conteúdo geral** — `https://www.youtube.com/watch?v=dQw4w9WgXcQ`
  - Resultado: **FALHA** (exit 1)
  - Erro exato: `ERROR: unable to download video data: HTTP Error 403: Forbidden`
  - Duração: 5.99s
- **Música de gravadora** — `https://www.youtube.com/watch?v=EFXAWHXU5Rs`
  - Início (UTC): 2026-12-29 20:53:44
  - Resultado: **FALHA** (exit 1)
  - Erro exato: `ERROR: unable to download video data: HTTP Error 403: Forbidden`
  - Duração: 8.25s

## Resultado da tentativa 2

- `web_safari,mweb`: sucesso proxy-only tanto para conteúdo geral quanto para música de gravadora nesta rodada fresca.
- `android_vr`: falha `HTTP Error 403: Forbidden` em ambos os casos (sem GVS PO token — compatível com o background).
- Combinação permaneceu isolada: apenas a variável de player clients variou; proxy (tentativa 1) mantido e `fetch_pot=always` inalterado.
- Nenhum segredo (proxy, sessão, senha ou cookies) presente neste artefato.
