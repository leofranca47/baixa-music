# Evidência T02 — Tabela comparativa de versões VPS vs local

- **Data da coleta:** 2026-12-29
- **Alvo de produção:** `https://baixa.lgfsoft.com.br/` (`2.24.101.80`, host `srv1674031`, SSH via `id_ed25519_vps`)
- **Cobre:** RF-02

## 1. Coleta no ambiente local

Comandos executados no repositório local:

```bash
cd /home/leofranca47/Projects/baixa-youtube
.venv/bin/python --version
.venv/bin/python -m yt_dlp --version
.venv/bin/yt-dlp --version
ffmpeg -version | head -1
which ffmpeg
node --version
which node
deno --version | head -1
```

Saída:

```text
Python 3.14.10
2026.10.26
2026.10.26
ffmpeg version n9.1 Copyright (c) 2000-2026 the FFmpeg developers
/usr/bin/ffmpeg
v26.15.1
/home/leofranca47/.local/share/mise/shims/node
deno: command not found
```

## 2. Coleta na VPS

Comandos executados em `root@2.24.101.80`:

```bash
cd /opt/projects/baixa-music
.venv/bin/python --version
.venv/bin/python -m yt_dlp --version
.venv/bin/yt-dlp --version
yt-dlp --version                # /usr/bin/yt-dlp do sistema
ffmpeg -version | head -1
which ffmpeg
node --version
which node
deno --version | head -1
.venv/bin/python -m pip show yt-dlp bgutil-ytdlp-pot-provider yt-dlp-ejs
env PATH=/opt/projects/baixa-music/.venv/bin:/usr/bin:/bin bash -c 'command -v yt-dlp; yt-dlp --version'
```

Saída:

```text
Python 3.11.15
2026.10.26
2026.10.26
2024.04.09
ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2023 the FFmpeg developers
/usr/bin/ffmpeg
v20.20.2
/usr/bin/node
bash: line 13: deno: command not found
Name: yt-dlp
Version: 2026.10.26
Name: bgutil-ytdlp-pot-provider
Version: 2.0.2
Name: yt-dlp-ejs
Version: 0.8.0
/opt/projects/baixa-music/.venv/bin/yt-dlp
2026.10.26
```

Observações:

- O `baixa-music.service` usa `PATH=/opt/projects/baixa-music/.venv/bin:/usr/bin:/bin`,
  então `yt-dlp` no PATH do serviço resolve para `.venv/bin/yt-dlp` (`2026.10.26`);
  o `/usr/bin/yt-dlp` (`2024.04.09`) é um pacote antigo do sistema.
- O app executa `.venv/bin/python -m yt_dlp`, ou seja, `2026.10.26`.
- No `--verbose` da VPS o Node `v20.20.2` aparece como
  `JS runtimes: node-20.20.2 (unsupported)` e todos os
  `JS Challenge Providers` ficam `unavailable`.
- O provider bgutil está operacional na VPS: container `bgutil-provider` up em
  `127.0.0.1:4416` (`/ping` → `{"version":"2.0.2"}`). No ambiente local o
  servidor `127.0.0.1:4416` não estava acessível (TransportError no `--verbose`
  local).

## 3. Última versão estável publicada do yt-dlp

Consulta ao PyPI em 2026-12-29:

```bash
curl -sS https://pypi.org/pypi/yt-dlp/json
```

Resultado:

```text
latest: 2026.12.12
upload: 2026-12-13T00:16:42.807052Z
2026.10.26 upload: 2026-10-26T22:25:24.877383Z
2026.11.23 upload: 2026-11-23T23:50:00.052942Z
```

Última estável publicada: **`2026.12.12`** (publicada em 2026-12-13 UTC).

## 4. Tabela comparativa

| Componente | VPS (produção) | Local | Divergência |
|---|---|---|---|
| **yt-dlp (venv, usado pelo app)** | `2026.10.26` (`python -m yt_dlp` e `.venv/bin/yt-dlp`) | `2026.10.26` (`python -m yt_dlp` e `.venv/bin/yt-dlp`) | **Ambos estão 2 releases atrás da última estável (`2026.12.12`)** — faltam `2026.11.23` e `2026.12.12`. |
| **yt-dlp (`/usr/bin` do sistema)** | `2024.04.09` | não existe `yt-dlp` global usado (só o do venv) | **Divergência na VPS**: pacote apt antigo muito defasado; não é o executado pelo app/serviço, mas polui o PATH de shells manuais. |
| **ffmpeg** | `6.1.1-3ubuntu5` (`/usr/bin/ffmpeg`; `ffprobe 6.1.1`) | `n9.1` (`/usr/bin/ffmpeg`) | **Divergência**: VPS em 6.1.1, local em n9.1 (2 majors de diferença). |
| **Python** | `3.11.15` (`.venv/bin/python` → cpython 3.11 do uv) | `3.14.10` (`.venv/bin/python`) | **Divergência**: VPS em 3.11, local em 3.14. |
| **Node.js** | `v20.20.2` (`/usr/bin/node`) | `v26.15.1` (`/home/leofranca47/.local/share/mise/shims/node`) | **Divergência crítica**: Node 20 é reportado como `(unsupported)` pelo `yt-dlp-ejs 0.8.0` na VPS; Node 26 é aceito (`JS Challenge Providers: node`). |
| **Deno** | ausente (`command not found`) | ausente (`command not found`) | Sem divergência (ambos sem Deno). |
| **bgutil PO token provider** | container Docker `bgutil-provider` 2.0.2 em `127.0.0.1:4416` (ok) | ausente em `127.0.0.1:4416` (TransportError) | **Divergência**: provider só ativo na VPS. |

## 5. Divergências encontradas (lista)

1. **yt-dlp (venv) desatualizado nos dois ambientes** — VPS e local em
   `2026.10.26`, última estável `2026.12.12` (2 releases de atraso).
2. **yt-dlp do sistema na VPS** — `/usr/bin/yt-dlp` em `2024.04.09`, muito
   antigo (não usado pelo serviço, que resolve `.venv/bin/yt-dlp` 2026.10.26).
3. **ffmpeg** — VPS `6.1.1-3ubuntu5` vs local `n9.1`.
4. **Python** — VPS `3.11.15` vs local `3.14.10`.
5. **Node.js** — VPS `v20.20.2` (unsupported pelo `yt-dlp-ejs 0.8.0`) vs local
   `v26.15.1` (suportado).
6. **bgutil provider** — ativo na VPS (`127.0.0.1:4416`, v2.0.2), ausente no
   local.
7. **Deno** — ausente em ambos (sem divergência).
