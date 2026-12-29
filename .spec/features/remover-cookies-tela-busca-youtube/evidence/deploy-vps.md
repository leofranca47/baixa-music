# Deploy VPS + limpeza de artefatos + evidência final — T13

- **Data:** 2026-12-29 (horário da VPS `-03:00`, execução entre 13:20 e 13:24)
- **VPS:** `baixa-vps` (`root@2.24.101.80`, hostname `srv1674031`)
- **Serviço:** `baixa-music` (`/opt/projects/baixa-music`, uvicorn `127.0.0.1:9005`, systemd `baixa-music.service`)
- **Covers:** RF-02, RF-06, RNF-04, RNF-05

## 1. Inventário dos artefatos de upload (antes)

Comando (somente metadados, sem conteúdo/valores de cookies):

```sh
cd /opt/projects/baixa-music && ls -la cookies.txt cookies.txt.valido cookies.txt.tmp 2>&1
```

Resultado antes do deploy (2026-12-29 13:20 `-03:00`):

| Artefato | Existia? | Detalhe |
|---|---|---|
| `cookies.txt` | Sim | `-rw------- root root 24785 Dec 29 13:01` — config de servidor consumida via env (`YTDLP_COOKIES_FILE` default) |
| `cookies.txt.valido` | Sim | `-rw------- root root 3063 Dec 29 12:07` — backup do mecanismo de upload removido |
| `cookies.txt.tmp` | Não | `No such file or directory` |

## 2. Limpeza dos artefatos de upload (RF-06)

- Apagado **somente** `/opt/projects/baixa-music/cookies.txt.valido`.
- `cookies.txt` vigente **não foi apagado** — permanece no disco como configuração de servidor (RF-05/RF-06).

Após a limpeza:

```
$ ls -la /opt/projects/baixa-music/cookies.txt*
-rw------- 1 root root 24785 Dec 29 13:01 /opt/projects/baixa-music/cookies.txt
=== cookies.txt.valido / cookies.txt.tmp ===
ls: cannot access 'cookies.txt.valido': No such file or directory
ls: cannot access 'cookies.txt.tmp': No such file or directory
```

## 3. Deploy do código

- Push local `main`: `005f17d..b113aa8` → `origin/main` (`git@github.com:leofranca47/baixa-music.git`).
- Na VPS:

```sh
cd /opt/projects/baixa-music
git pull --ff-only origin main   # bdb04f9..b113aa8 (fast-forward)
git log --oneline -1             # b113aa8 feat(phase-8): Suite verde + validação manual local
git status --short               # (limpo)
systemctl restart baixa-music
```

- **Arquivos alterados no deploy** (`git diff --name-only bdb04f9..b113aa8`):
  - `app/downloader.py`
  - `app/main.py`
  - `app/schemas.py`
  - `app/static/index.html`
  - `tests/test_api.py`
  - `tests/test_downloader.py`
  - `.spec/features/remover-cookies-tela-busca-youtube/SPEC.md`, `PLAN.md`, `PHASES.md`, `openapi.yaml`, `evidence/diagnostico-vps.md`, `evidence/validacao-local.md`
  - `.spec/features/remover-google-adsense/evidence/validacao-final.md`

- **Serviço e workers (RNF-04):**
  - `systemctl is-active baixa-music` → `active`
  - Unit `/etc/systemd/system/baixa-music.service`:
    `ExecStart=/opt/projects/baixa-music/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 9005` (sem `--workers` → **exatamente 1 worker**)
  - Processos `uvicorn app.main:app` após restart: **1 único processo** (`MainPID` `2293268`).

## 4. Validação em produção (2026-12-29 13:23–13:24 `-03:00`)

Observação operacional: a primeira tentativa de validação logo após o restart (13:20) retornou `failed` com `Sign in to confirm you’re not a bot` — o `cookies.txt` vigente havia perdido a sessão logada (estado detectado no `journalctl`). Foi reexportado manualmente um `cookies.txt` de navegador logado e substituído `/opt/projects/baixa-music/cookies.txt` (`root:root`, modo `600`, sem registrar valores), seguido de `systemctl restart baixa-music`. A sessão foi confirmada logada antes da troca (`"LOGGED_IN":true`). As validações abaixo foram executadas com a sessão válida.

### 4.1 `POST /api/cookies` → 404 (RF-03/CT-05)

```
$ curl -s -o ... -w "HTTP %{http_code}\n" -X POST -F "file=@requirements.txt" http://127.0.0.1:9005/api/cookies
HTTP 404
{"detail":"Not Found"}
```

- Nenhum arquivo criado em disco (`cookies.txt*` inalterado; `.tmp`/`.valido` ausentes).
- Também validado no domínio público: `POST https://baixa.lgfsoft.com.br/api/cookies` → **HTTP 404**.

### 4.2 Busca por termo conhecido (RF-07/RF-08/RF-10)

```
$ curl -s -w "HTTP %{http_code}\n" "http://127.0.0.1:9005/api/search?q=Me%20at%20the%20zoo"
HTTP 200
```

- 10 resultados (`≤10`), todos com os 6 campos obrigatórios não-vazios (`video_id`, `url`, `titulo`, `canal`, `duracao_segundos`, `thumbnail_url`; `visualizacoes` opcional presente).
- Primeiro resultado: `{"video_id":"jNQXAC9IVRw","url":"https://www.youtube.com/watch?v=jNQXAC9IVRw","titulo":"Me at the zoo","canal":"jawed","duracao_segundos":19,"visualizacoes":453062216}`.
- `GET /api/search?q=%20%20` → **HTTP 422** com `detail` pt-BR: `Digite um termo para buscar.`
- Também validado no domínio público: `GET https://baixa.lgfsoft.com.br/api/search?q=Me%20at%20the%20zoo` → **HTTP 200**, 10 resultados.

### 4.3 Download por URL direta `jNQXAC9IVRw` até o fim (RF-02/RF-12)

```
POST /api/convert {"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw","format":"mp3"}
→ HTTP 202
  {"task_id":"4e575240-6682-4a97-83db-1db739beec08","status_url":"/api/status/4e575240-6682-4a97-83db-1db739beec08"}

GET /api/status/4e575240-6682-4a97-83db-1db739beec08 (após ~7s)
→ HTTP 200
  {"task_id":"4e575240-6682-4a97-83db-1db739beec08","status":"completed","download_url":"/api/download/4e575240-6682-4a97-83db-1db739beec08"}

GET /api/download/4e575240-6682-4a97-83db-1db739beec08
→ HTTP 200, content-type audio/mpeg, 230602 bytes
  (arquivo de áudio válido — MPEG ADTS layer III, 64 kbps, 44.1 kHz, estéreo)
```

- Ciclo `pending → processing → completed` concluído com `download_url` não-nulo; arquivo temporário de validação removido.

### 4.4 Inventário depois (RF-06 AC)

```
$ ls -la /opt/projects/baixa-music/cookies.txt*
-rw------- 1 root root 443595 Dec 29 13:23 /opt/projects/baixa-music/cookies.txt
```

- `cookies.txt.valido`: **não existe** no servidor.
- `cookies.txt.tmp`: **não existe** no servidor.
- `cookies.txt` vigente: **permanece** no disco, modo `600`, consumido via env (`BAIXA_COOKIES_FILE` com precedência, senão `YTDLP_COOKIES_FILE` — RF-05), com cookies de sessão (`SID`/`LOGIN_INFO`/`SAPISID`) presentes.
- Nenhum valor de cookie foi registrado em log, evidência ou repositório.

## 5. Ações manuais de deploy / operação para o Leonardo

1. **Cookies de servidor (manual, sem tela de upload):** quando a sessão do YouTube expirar, reexportar um `cookies.txt` (formato Netscape) de navegador logado e substituir manualmente `/opt/projects/baixa-music/cookies.txt` (ou apontar `BAIXA_COOKIES_FILE` para outro caminho). Manter permissão `600` e proprietário `root:root`; não há mais rota `POST /api/cookies` nem backup `.valido`.
2. **Deploy de próximas mudanças:** `cd /opt/projects/baixa-music && git pull --ff-only origin main && systemctl restart baixa-music`; conferir `systemctl is-active baixa-music` e **não** adicionar `--workers` (task store em memória exige 1 worker).
3. **Rollback:** `git reverts`/checkout do commit anterior na VPS + `systemctl restart baixa-music`; se a sessão dos cookies for afetada, reexportar manualmente o `cookies.txt`.
4. **Conferência rápida pós-deploy:** `POST /api/cookies` → 404; `GET /api/search?q=...` → 200; `POST /api/convert` com `https://www.youtube.com/watch?v=jNQXAC9IVRw` → 202 e status `completed` com `download_url`.
5. **Logs:** `journalctl -u baixa-music --no-pager` (stderr técnico só aparece aqui, sanitizado; nunca na resposta HTTP — RNF-02).

## 6. Testes locais (T12/RNF-05)

- Suite local já verde em T12 (`51 passed` registrado em `evidence/validacao-local.md`).
- Nesta fase (sem alteração de código de aplicação), revalidado o subconjunto afetado com o runner do projeto:
  `.venv/bin/pytest tests/ -q -k "cookie or search"` → **25 passed, 26 deselected**.
