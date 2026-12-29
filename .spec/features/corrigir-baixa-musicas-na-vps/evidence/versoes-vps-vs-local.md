# Evidência T02 — Tabela comparativa de versões VPS vs local

- **Data da coleta:** 2026-12-29
- **Alvo de produção:** `https://baixa.lgfsoft.com.br/` (`2.24.101.80`)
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

Tentativa de coletar as mesmas informações no servidor de produção:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=10 root@2.24.101.80 \
  "cd /opt/projects/baixa-music && \
   .venv/bin/python --version; \
   .venv/bin/python -m yt_dlp --version; \
   ffmpeg -version | head -1; which ffmpeg; \
   node --version; which node; deno --version | head -1"
```

Saída completa:

```text
root@2.24.101.80: Permission denied (publickey,password).
```

O ambiente local de execução desta sessão não tem chave privada autorizada
para `root@2.24.101.80` (apenas chaves GitHub/GitLab em `~/.ssh`, sem agente
SSH). Portanto **as versões instaladas na VPS não puderam ser lidas
diretamente** e ficam registradas como **UNKNOWN (SSH negado)**.

O que **é** verificável sobre a VPS por via pública:

- `GET https://baixa.lgfsoft.com.br/` → `server: uvicorn`, `via: 1.1 Caddy`;
- HTML servido é byte-idêntico ao `app/static/index.html` do repositório
  (`sha256 489893e046b5f78c95282bc729e76c1c4fb708984e9e35321396f879c5d3b81e`);
- `GET /openapi.json` mostra `info.version = 1.0.0`, endpoints `/api/convert`,
  `/api/cookies`, `/api/download/{task_id}` e ausência de `/api/status`;
- a resposta de erro do `POST /api/convert` contém a mensagem do código atual
  ("cookies.txt atual NÃO contém sessão logada").

Ou seja: a VPS executa o código do repositório (commit até `314b913`), cujo
`requirements.txt` fixa `yt-dlp>=2026.10.26` — um **piso**, não a versão
instalada. A versão exata do `yt-dlp`, `ffmpeg` e Python na VPS permanece
**UNKNOWN** até haver acesso SSH.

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
| **yt-dlp** | UNKNOWN (SSH negado); `requirements.txt` do código implantado exige `>=2026.10.26` | `2026.10.26` (`python -m yt_dlp --version` e `.venv/bin/yt-dlp --version`) | **Local está 2 releases atrás da última estável (`2026.12.12`)**. A VPS não pôde ser medida; se instalada com o piso do `requirements.txt` em 2026-11-14, também estaria defasada — a confirmar em T03. |
| **ffmpeg** | UNKNOWN (SSH negado) | `n9.1` (`/usr/bin/ffmpeg`; inclui `ffprobe 9.1`) | Não verificável não havendo acesso SSH. Falha atual da VPS ocorre no extrator (bot-check), antes de usar `ffmpeg`. |
| **Python** | UNKNOWN (SSH negado) | `3.14.10` (venv `.venv/bin/python`) | Não verificável não havendo acesso SSH. |
| **Node.js** | UNKNOWN (SSH negado) | `v26.15.1` (`/home/leofranca47/.local/share/mise/shims/node`) | Não verificável não havendo acesso SSH. O código implantado exige `--js-runtimes node`, então a VPS precisa ter Node no PATH. |
| **Deno** | UNKNOWN (SSH negado) | ausente (`deno: command not found`) | Não verificável não havendo acesso SSH. |

## 5. Divergências encontradas (lista)

1. **yt-dlp local `2026.10.26` < última estável `2026.12.12`** — divergência
   confirmada no ambiente local (2 releases de atraso: `2026.11.23` e
   `2026.12.12`).
2. **VPS não coletada** — `yt-dlp`, `ffmpeg`, Python, Node e Deno na VPS
   permanecem `UNKNOWN` porque `ssh root@2.24.101.80` retornou
   `Permission denied (publickey,password)`.
3. **Evidência indireta de atraso na VPS** — o código em produção corresponde
   ao commit `314b913` (2026-11-14), cujo `requirements.txt` tem apenas
   `yt-dlp>=2026.10.26`; a versão instalada precisa ser confirmada por acesso
   SSH (T03) antes de afirmar divergência de versão na VPS.
4. **Runtime JS** — local tem Node `v26.15.1` e não tem Deno; na VPS é
   `UNKNOWN` (SSH negado), mas o comando do app passa `--js-runtimes node`,
   logo a presença de Node no PATH da VPS é requisito a validar em T03.
