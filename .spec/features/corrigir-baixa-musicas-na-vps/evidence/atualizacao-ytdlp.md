# Evidência T03 — Atualização do yt-dlp na VPS e mecanismo de atualização periódica

- **Data da execução:** 2026-12-29 (America/Sao_Paulo)
- **Alvo de produção:** `https://baixa.lgfsoft.com.br/` (`2.24.101.80`, host `srv1674031`)
- **Acesso:** SSH como `root@2.24.101.80` (Host `baixa-vps`, `~/.ssh/id_ed25519_vps`)
- **Aplicação na VPS:** `/opt/projects/baixa-music` (venv em `/opt/projects/baixa-music/.venv`)
- **Serviço:** `baixa-music.service` (systemd, ativo)
- **Cobre:** RF-03

## 1. Estado anterior (T02) vs última estável

| Item | Versão | Fonte |
|---|---|---|
| yt-dlp no venv da VPS (antes) | `2026.10.26` | `evidence/versoes-vps-vs-local.md` |
| Última estável publicada no PyPI | `2026.12.12` | `https://pypi.org/pypi/yt-dlp/json` (consultado em 2026-12-29) |
| `/usr/bin/yt-dlp` (pacote apt do sistema, não usado pelo app) | `2024.04.09` | `evidence/versoes-vps-vs-local.md` |

Conforme T02, o venv estava 2 releases atrasado em relação à última estável
(`2026.11.23` e `2026.12.12` ausentes), portanto a atualização foi aplicada.

## 2. Atualização executada na VPS

Comando:

```bash
cd /opt/projects/baixa-music
.venv/bin/pip install -U yt-dlp
```

Saída:

```text
Requirement already satisfied: yt-dlp in ./.venv/lib/python3.11/site-packages (2026.10.26)
Collecting yt-dlp
  Downloading yt_dlp-2026.12.12-py3-none-any.whl.metadata (185 kB)
     ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 185.4/185.4 kB 20.8 MB/s eta 0:00:00
Downloading yt_dlp-2026.12.12-py3-none-any.whl (3.2 MB)
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 3.2/3.2 MB 69.0 MB/s eta 0:00:00
Installing collected packages: yt-dlp
  Attempting uninstall: yt-dlp
    Found existing installation: yt-dlp 2026.10.26
    Uninstalling yt-dlp-2026.10.26:
      Successfully uninstalled yt-dlp-2026.10.26
Successfully installed yt-dlp-2026.12.12
```

## 3. Verificação pós-atualização

```text
$ .venv/bin/python -m yt_dlp --version
2026.12.12

$ .venv/bin/yt-dlp --version
2026.12.12

$ .venv/bin/python -c "import yt_dlp; print(yt_dlp.version.__version__)"
2026.12.12

$ .venv/bin/python -m pip show yt-dlp | grep -E "^(Name|Version):"
Name: yt-dlp
Version: 2026.12.12

$ .venv/bin/python -m pip check
No broken requirements found.

$ systemctl is-active baixa-music
active
```

O comando que a aplicação executa (`sys.executable -m yt_dlp`) usa o mesmo
interpretador do venv e passou a reportar `2026.12.12`; não é necessário
reiniciar o serviço porque cada download inicia um novo subprocesso Python.

### `yt-dlp` no PATH do sistema

O antigo binário `/usr/bin/yt-dlp` (`2024.04.09`, pacote apt) permanece
instalado e não é gerenciado pelo pip; ele é anterior e fica no PATH padrão de
shells manuais. Para que `yt-dlp --version` também retorne a versão atualizada
em qualquer shell da VPS (e não polua diagnósticos futuros), foi criado um link
em `/usr/local/bin` (que precede `/usr/bin` no PATH), apontando para o binário
do venv:

```bash
ln -sfn /opt/projects/baixa-music/.venv/bin/yt-dlp /usr/local/bin/yt-dlp
```

Verificação:

```text
$ command -v yt-dlp
/usr/local/bin/yt-dlp

$ yt-dlp --version
2026.12.12

$ ls -la /usr/local/bin/yt-dlp
lrwxrwxrwx 1 root root 42 Dec 29 11:46 /usr/local/bin/yt-dlp -> /opt/projects/baixa-music/.venv/bin/yt-dlp
```

## 4. Mecanismo de atualização periódica instalado

**Mecanismo escolhido:** cron do sistema (`/etc/cron.d`).
**Frequência:** semanal — **todo domingo às 04:00** (servidor em
`America/Sao_Paulo`), expressão cron `0 4 * * 0`.

### Script `/usr/local/bin/baixa-update-ytdlp` (modo `0755`)

```bash
#!/usr/bin/env bash
# Atualiza o yt-dlp no venv usado pelo baixa-music e registra o resultado.
set -euo pipefail

VENV="/opt/projects/baixa-music/.venv"
LOG="/var/log/baixa-ytdlp-update.log"
LOCK="/var/lock/baixa-ytdlp-update.lock"

exec 9>"$LOCK"
flock -n 9 || exit 0

{
  echo "=== $(date -Is) atualizando yt-dlp em $VENV ==="
  "$VENV/bin/pip" install --upgrade --quiet yt-dlp
  echo "yt-dlp --version: $("$VENV/bin/python" -m yt_dlp --version)"
  echo "=== concluido em $(date -Is) ==="
} >> "$LOG" 2>&1
```

### Agendamento `/etc/cron.d/baixa-ytdlp-update` (modo `0644`)

```cron
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Atualizacao semanal do yt-dlp no venv do baixa-music (domingo 04:00)
0 4 * * 0 root /usr/local/bin/baixa-update-ytdlp
```

Observações:

- O serviço `cron` está `active` e `enabled` na VPS (`systemctl is-active cron` → `active`).
- O `flock` evita execuções simultâneas.
- O log fica em `/var/log/baixa-ytdlp-update.log`.
- A atualização é feita no venv da aplicação; o link `/usr/local/bin/yt-dlp`
  aponta para esse mesmo venv e acompanha a atualização automaticamente.

### Teste manual do mecanismo

O script foi executado manualmente logo após a instalação:

```bash
/usr/local/bin/baixa-update-ytdlp
```

Conteúdo de `/var/log/baixa-ytdlp-update.log`:

```text
=== 2026-12-29T11:45:40-03:00 atualizando yt-dlp em /opt/projects/baixa-music/.venv ===

[notice] A new release of pip is available: 24.0 -> 26.3.1
[notice] To update, run: /opt/projects/baixa-music/.venv/bin/python3.11 -m pip install --upgrade pip
yt-dlp --version: 2026.12.12
=== concluido em 2026-12-29T11:45:41-03:00 ===
```

## 5. Rollback

Em caso de regressão causada pela nova versão:

```bash
/opt/projects/baixa-music/.venv/bin/pip install "yt-dlp==2026.10.26"
```

## 6. Aceitação (RF-03)

- [x] `yt-dlp --version` na VPS retorna a última versão estável publicada: `2026.12.12`.
- [x] Mecanismo de atualização periódica instalado e ativo: cron semanal
      (`/etc/cron.d/baixa-ytdlp-update`, domingo 04:00) executando
      `/usr/local/bin/baixa-update-ytdlp`.
- [x] Agendamento, script, frequência e log registrados nesta evidência.
