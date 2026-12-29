# Evidência T01 — Reprodução da falha na VPS com `--verbose` e causa raiz

- **Data da coleta:** 2026-12-29 (America/Sao_Paulo)
- **Alvo de produção:** `https://baixa.lgfsoft.com.br/` (`2.24.101.80`, host `srv1674031`)
- **Acesso:** SSH direto como `root@2.24.101.80` usando `~/.ssh/id_ed25519_vps` (Host `baixa-vps`)
- **Serviço:** `baixa-music.service` (systemd, ativo) → `uvicorn app.main:app --host 127.0.0.1 --port 9005`; proxy reverso Caddy para `localhost:9005`
- **Diretório da aplicação:** `/opt/projects/baixa-music` (git HEAD `314b913`)
- **URLs de teste:**
  - `https://www.youtube.com/watch?v=jNQXAC9IVRw`
  - `https://www.youtube.com/watch?v=IxXtgJphWS8`
- **Cobre:** RF-01

## 1. Comando que a aplicação monta

Lido de `app/downloader.py` no commit `314b913` (o mesmo que roda na VPS):

```text
/opt/projects/baixa-music/.venv/bin/python -m yt_dlp \
  --no-playlist --extract-audio --audio-format mp3 --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o <temp_dir>/%(title)s.%(ext)s \
  [--cookies /opt/projects/baixa-music/cookies.txt] \
  <url>
```

## 2. Reprodução manual na VPS com `--verbose`

Executado em `root@2.24.101.80`, dentro de `/opt/projects/baixa-music`, com o
mesmo comando acima acrescido de `--verbose` (e do `--cookies` que a aplicação
passa porque o arquivo existe). Antes, a função da própria aplicação foi
chamada para deixar o `cookies.txt` no mesmo estado em que `download_audio()`
o utiliza (restauração do backup `cookies.txt.valido`):

```bash
cd /opt/projects/baixa-music
.venv/bin/python -c "from app.downloader import restaurar_cookies_se_sobrescrito as r; r()"
TMPD=$(mktemp -d /tmp/baixa_vps_diag_XXXX)
timeout 180 .venv/bin/python -m yt_dlp --verbose --no-playlist \
  --extract-audio --audio-format mp3 --audio-quality 0 \
  --extractor-args "youtube:player_client=tv,android,web;fetch_pot=always" \
  --js-runtimes node --retries 3 --fragment-retries 3 --no-warnings \
  -o "$TMPD/%(title)s.%(ext)s" \
  --cookies /opt/projects/baixa-music/cookies.txt \
  "https://www.youtube.com/watch?v=jNQXAC9IVRw"
```

Saída completa (`stdout` + `stderr`):

```text
[cookies] arquivo atual sem sessão logada — restaurado do último upload validado (/opt/projects/baixa-music/cookies.txt.valido)
TMPD=/tmp/baixa_vps_diag_ocPa
EXIT=1
[debug] Command-line config: ['--verbose', '--no-playlist', '--extract-audio', '--audio-format', 'mp3', '--audio-quality', '0', '--extractor-args', 'youtube:player_client=tv,android,web;fetch_pot=always', '--js-runtimes', 'node', '--retries', '3', '--fragment-retries', '3', '--no-warnings', '-o', '/tmp/baixa_vps_diag_ocPa/%(title)s.%(ext)s', '--cookies', '/opt/projects/baixa-music/cookies.txt', 'https://www.youtube.com/watch?v=jNQXAC9IVRw']
[debug] Encodings: locale UTF-8, fs utf-8, pref UTF-8, out utf-8 (No ANSI), error utf-8 (No ANSI), screen utf-8 (No ANSI)
[debug] yt-dlp version stable@2026.10.26 from yt-dlp/yt-dlp [c91f8de0b] (pip)
[debug] Python 3.11.15 (CPython x86_64 64bit) - Linux-6.8.0-147-generic-x86_64-with-glibc2.39 (OpenSSL 3.5.6 7 Apr 2026, glibc 2.39)
[debug] exe versions: ffmpeg 6.1.1 (setts), ffprobe 6.1.1
[debug] Optional libraries: certifi-2026.10.23, sqlite3-3.50.4, yt_dlp_ejs-0.8.0
[debug] JS runtimes: node-20.20.2 (unsupported)
[debug] Proxy map: {}
[debug] Request Handlers: urllib
[debug] Plugin directories: /opt/projects/baixa-music/.venv/lib/python3.11/site-packages/yt_dlp_plugins
[debug] Loaded 1747 extractors
[debug] [youtube] Found YouTube account cookies
[debug] [youtube] [pot:bgutil:script-node] No server_home or script_path passed, defaulting to /root/bgutil-ytdlp-pot-provider/server
[debug] [youtube] [pot:bgutil:script-node] Script path doesn't exist: /root/bgutil-ytdlp-pot-provider/server/build/generate_once.js
[debug] [youtube] [pot:bgutil:script-deno] No server_home or script_path passed, defaulting to /root/bgutil-ytdlp-pot-provider/server
[debug] [youtube] [pot:bgutil:script-deno] Script path doesn't exist: /root/bgutil-ytdlp-pot-provider/server/src/generate_once.ts
[debug] [youtube] [pot] PO Token Providers: bgutil:http-2.0.2 (external), bgutil:script-node-2.0.2 (external, unavailable), bgutil:script-deno-2.0.2 (external, unavailable)
[debug] [youtube] [pot] PO Token Cache Providers: memory
[debug] [youtube] [pot] PO Token Cache Spec Providers: webpo
[debug] [youtube] [jsc] JS Challenge Providers: bun (unavailable), deno (unavailable), node (unavailable), quickjs (unavailable)
[youtube] Extracting URL: https://www.youtube.com/watch?v=jNQXAC9IVRw
[youtube] jNQXAC9IVRw: Downloading webpage
[debug] WARNING: [youtube] The provided YouTube account cookies are no longer valid. They have likely been rotated in the browser as a security measure. For tips on how to effectively export YouTube cookies, refer to  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies .
[youtube] jNQXAC9IVRw: Downloading tv client config
[debug] WARNING: [youtube] The provided YouTube account cookies are no longer valid. They have likely been rotated in the browser as a security measure. For tips on how to effectively export YouTube cookies, refer to  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies .
[debug] [youtube] Unable to determine player JS variant
        player = /s/player/e03ac44d/player_es6_tcl.vflset/en_US/base.js
[debug] [youtube] Forcing "main" player JS variant for player e03ac44d
        original url = /s/player/e03ac44d/player_es6_tcl.vflset/en_US/base.js
[debug] [youtube] [pot:bgutil:http] No base_url provided, defaulting to http://127.0.0.1:4416
[youtube] [pot:bgutil:http] Generating a player PO Token for tv client via bgutil HTTP server
[debug] [youtube] jNQXAC9IVRw: Retrieved a player PO Token for tv client
[youtube] jNQXAC9IVRw: Downloading player e03ac44d-main
[debug] WARNING: [youtube] The provided YouTube account cookies are no longer valid. They have likely been rotated in the browser as a security measure. For tips on how to effectively export YouTube cookies, refer to  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies .
[youtube] jNQXAC9IVRw: Downloading tv player API JSON
[debug] WARNING: [youtube] The provided YouTube account cookies are no longer valid. They have likely been rotated in the browser as a security measure. For tips on how to effectively export YouTube cookies, refer to  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies .
[debug] [youtube] jNQXAC9IVRw: tv player response playability status: LOGIN_REQUIRED
[youtube] jNQXAC9IVRw: Downloading android player API JSON
[debug] WARNING: [youtube] The provided YouTube account cookies are no longer valid. They have likely been rotated in the browser as a security measure. For tips on how to effectively export YouTube cookies, refer to  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies .
[debug] [youtube] jNQXAC9IVRw: android player response playability status: LOGIN_REQUIRED
[youtube] jNQXAC9IVRw: web player response playability status: LOGIN_REQUIRED
[debug] WARNING: [youtube] No title found in player responses; falling back to title from initial data. Other metadata may also be missing
ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips on effectively exporting YouTube cookies
  File "/opt/projects/baixa-music/.venv/lib/python3.11/site-packages/yt_dlp/extractor/common.py", line 764, in extract
    ie_result = self._real_extract(url)
                ^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/projects/baixa-music/.venv/lib/python3.11/site-packages/yt_dlp/extractor/youtube/_video.py", line 4083, in _real_extract
    self.raise_no_formats(reason, expected=True)
    ~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/projects/baixa-music/.venv/lib/python3.11/site-packages/yt_dlp/extractor/common.py", line 1271, in raise_no_formats
    raise ExtractorError(msg, expected=expected, video_id=video_id)

== files ==
total 8
drwx------  2 root root 4096 Dec 29 11:42 .
drwxrwxrwt 17 root root 4096 Dec 29 11:42 ..
```

Nenhum arquivo de áudio foi gerado (`TMPD` vazio) e o exit code foi `1`.

## 3. Reprodução da falha via endpoint público de produção

Requisições executadas contra a VPS (mesmo caminho de `download_audio()`):

```bash
curl -sS -m 120 -w '\nHTTP %{http_code} time=%{time_total}s\n' \
  -X POST https://baixa.lgfsoft.com.br/api/convert \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw","format":"mp3"}'
```

```text
{"detail":"Erro ao processar áudio: ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips on effectively exporting YouTube cookies\n\nAviso: o cookies.txt atual NÃO contém sessão logada (faltam SID/LOGIN_INFO) — provavelmente foi exportado de um navegador deslogado. Reexporte logado e substitua o arquivo."}
HTTP 422 time=1.521992s
```

Segunda URL distinta (`IxXtgJphWS8`), mesma falha:

```text
{"detail":"Erro ao processar áudio: ERROR: [youtube] IxXtgJphWS8: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips on effectively exporting YouTube cookies\n\nAviso: o cookies.txt atual NÃO contém sessão logada (faltam SID/LOGIN_INFO) — provavelmente foi exportado de um navegador deslogado. Reexporte logado e substitua o arquivo."}
HTTP 422 time=1.845766s
```

## 4. Logs da aplicação e do servidor web

`journalctl -u baixa-music` no momento das falhas (não há stack trace registrado
pela aplicação; o erro só aparece na resposta HTTP 422):

```text
Dec 29 11:12:06 srv1674031 uvicorn[307636]: [cookies] arquivo atual sem sessão logada — restaurado do último upload validado (/opt/projects/baixa-music/cookies.txt.valido)
Dec 29 11:12:06 srv1674031 uvicorn[307636]: INFO:     187.0.46.80:0 - "GET /api/status/foo HTTP/1.1" 404 Not Found
Dec 29 11:12:06 srv1674031 uvicorn[307636]: INFO:     187.0.46.80:0 - "POST /api/cookies HTTP/1.1" 422 Unprocessable Entity
Dec 29 11:12:09 srv1674031 uvicorn[307636]: INFO:     187.0.46.80:0 - "POST /api/convert HTTP/1.1" 422 Unprocessable Entity
Dec 29 11:17:01 srv1674031 uvicorn[307636]: [cookies] arquivo atual sem sessão logada — restaurado do último upload validado (/opt/projects/baixa-music/cookies.txt.valido)
Dec 29 11:17:01 srv1674031 uvicorn[307636]: INFO:     187.0.46.80:0 - "POST /api/convert HTTP/1.1" 422 Unprocessable Entity
Dec 29 11:42:48 srv1674031 uvicorn[307636]: [cookies] arquivo atual sem sessão logada — restaurado do último upload validado (/opt/projects/baixa-music/cookies.txt.valido)
Dec 29 11:42:48 srv1674031 uvicorn[307636]: INFO:     187.0.46.80:0 - "POST /api/convert HTTP/1.1" 422 Unprocessable Entity
Dec 29 11:42:50 srv1674031 uvicorn[307636]: [cookies] arquivo atual sem sessão logada — restaurado do último upload validado (/opt/projects/baixa-music/cookies.txt.valido)
Dec 29 11:42:50 srv1674031 uvicorn[307636]: INFO:     187.0.46.80:0 - "POST /api/convert HTTP/1.1" 422 Unprocessable Entity
```

Caddy: sem erros de proxy/timeout para `baixa.lgfsoft.com.br` na janela das
falhas (as requisições chegam ao uvicorn e retornam 422 normalmente). O proxy
aponta para `localhost:9005` sem timeouts customizados:

```caddy
baixa.lgfsoft.com.br {
	reverse_proxy localhost:9005 {
		header_up X-Forwarded-Proto https
	}
}
```

## 5. Verificações de ambiente na VPS

| Verificação | Resultado na VPS | Evidência |
|---|---|---|
| Bloqueio de IP de datacenter / bot-check | **SIM** — `Sign in to confirm you’re not a bot` em 2 URLs distintas e também via endpoint | Saída `--verbose` + respostas HTTP 422 |
| Cookies de sessão válidos | **NÃO** — `cookies.txt` restaurado do backup `cookies.txt.valido` tem `SID`/`LOGIN_INFO`/`SAPISID`, mas o YouTube responde `The provided YouTube account cookies are no longer valid. They have likely been rotated in the browser as a security measure.`; após o `yt-dlp` o `cookies.txt` volta a ficar sem sessão | Saída `--verbose` e logs `[cookies] ... restaurado` |
| Provider bgutil (PO token) | **OK** — container `bgutil-provider` up em `127.0.0.1:4416`; `/ping` responde `{"version":"2.0.2"}`; `yt-dlp` obteve player PO Token | Saída `--verbose` + `docker ps` |
| `ffmpeg` instalado / no PATH | **SIM** — `/usr/bin/ffmpeg`, `ffmpeg 6.1.1-3ubuntu5`; detectado pelo yt-dlp | `--verbose`: `exe versions: ffmpeg 6.1.1 (setts), ffprobe 6.1.1` |
| Runtime JS (Node) | **Presente, porém não suportado** — `/usr/bin/node` v20.20.2, yt-dlp reporta `JS runtimes: node-20.20.2 (unsupported)` e `JS Challenge Providers: ... node (unavailable)` | Saída `--verbose` |
| Permissão de escrita no diretório temporário | **OK** — `/tmp` `1777 root:root`; teste de escrita como root passou; `mktemp -d /tmp/baixa_vps_diag_XXXX` criou diretório | `stat /tmp` + `write-ok` |
| Espaço em disco | **OK** — `/` com 96G, 49G usados, 48G livres (51%) | `df -h` |
| Logs da aplicação | Lidos via `journalctl -u baixa-music` (seção 4); só registram o 422, sem stderr do yt-dlp | journalctl |
| Logs do servidor web | Lidos via `journalctl -u caddy`; sem erro de proxy para `baixa.lgfsoft.com.br` | journalctl |
| Serviço/workers do uvicorn | `baixa-music.service` ativo (1 processo uvicorn, porta 9005) | `systemctl status` |
| Variáveis de ambiente do serviço | Nenhuma `BAIXA_*`/`YTDLP_*` definida no systemd; apenas `PATH=.venv/bin:/usr/bin:/bin` | `/proc/<pid>/environ` |

## 6. Causa raiz

**Causa raiz primária (confirmada na VPS com `--verbose`):** o servidor está em
IP de datacenter e o YouTube exige autenticação (`LOGIN_REQUIRED` /
`Sign in to confirm you’re not a bot`) nas requisições vindas desse IP. O
`cookies.txt` existente (mesmo restaurado do backup `cookies.txt.valido`, que
possui marcadores de sessão) contém cookies que o YouTube já **rotacionou e
invalidou**:

```text
WARNING: [youtube] The provided YouTube account cookies are no longer valid.
They have likely been rotated in the browser as a security measure.
```

Sem cookies de sessão válidos o bot-check não é contornado — e o erro ocorre
antes de gerar o arquivo, em 2 URLs distintas.

**Causa secundária (confirmada na VPS):** o `yt-dlp` do venv está em
`2026.10.26`, **2 releases atrás da última estável publicada (`2026.12.12`,
PyPI em 2026-12-29)**. Ver `evidence/versoes-vps-vs-local.md`.

**Causa terciária (confirmada na VPS pelo `--verbose`):** o Node.js da VPS é
`v20.20.2`, marcado como `(unsupported)` por `yt-dlp-ejs 0.8.0`; todos os JS
Challenge Providers ficam `unavailable`, o que pode quebrar a resolução de
desafios (nsig/PO token) do player mesmo quando a autenticação passar.

**Descartados:** `ffmpeg`, permissão de escrita em `/tmp`, espaço em
disco, provider bgutil e proxy Caddy estão OK — não são a causa.

## 7. Conclusão para a correção

1. Atualizar `yt-dlp` na VPS para a última estável e criar mecanismo de
   atualização periódica (T03).
2. Garantir `cookies.txt` com sessão logada válida (reexportado logado no
   YouTube), fora do git e com permissão `0600` (T04/T12); o arquivo atual está
   em `0644` e com cookies rotacionados pelo YouTube.
3. Instalar Node.js suportado pelo `yt-dlp-ejs` na VPS (≥ 22, conforme o
   runtime aceito; verificar requisito da versão estável do yt-dlp) — hoje
   `v20.20.2` aparece como `unsupported`.
4. Manter o provider bgutil de PO token em `127.0.0.1:4416` (já operacional).
5. Preparar suporte a proxy (`BAIXA_PROXY_URL`, desligado por padrão) como
   segunda linha caso cookies válidos não resolvam o bot-check de IP de
   datacenter.
