# Watchdog de cookies do YouTube

O watchdog executa um download de teste a cada **6 horas** (4 vezes ao dia) na
VPS, usando exatamente a mesma configuração do app (`--proxy` e `--cookies`
via variáveis de ambiente do `app/downloader.py`). Quando o download de teste
passa, **nenhuma notificação é enviada**. Quando falha, o stderr do yt-dlp é
classificado em uma de quatro categorias e o operador recebe uma mensagem no
Telegram com diagnóstico e passo a passo.

- Script: `scripts/cookie_watchdog.py` (executável, versionado no repo)
- Modelo de cron: `scripts/baixa-cookie-watchdog.cron`
- Destino na VPS: `/etc/cron.d/baixa-cookie-watchdog` (modo `0644`)
- Segredos: `/opt/projects/baixa-music/watchdog.env` (modo `0600`, fora do repo)
- Log: `/var/log/baixa-cookie-watchdog.log`
- Lock: `/var/lock/baixa-cookie-watchdog.lock` (`flock -n`)

---

## 1. Criar o bot no Telegram (@BotFather)

1. Abra o Telegram e converse com o **@BotFather**.
2. Envie `/newbot`, escolha um nome e um username para o bot (terminado em
   `bot`).
3. O @BotFather devolve o **token** do bot, no formato
   `123456789:AA...`. Esse valor é o `TELEGRAM_BOT_TOKEN` — trate como segredo.
4. Abra uma conversa com o seu bot recém-criado e envie qualquer mensagem
   (ex.: `/start`) para que ele possa te responder.

### Obter o `TELEGRAM_CHAT_ID`

1. Depois de enviar uma mensagem ao bot, abra no navegador:
   `https://api.telegram.org/bot<SEU_TOKEN>/getUpdates`
2. Localize o campo `message.chat.id` na resposta. Esse número é o
   `TELEGRAM_CHAT_ID`.
3. Alternativa: converse com o **@userinfobot** e copie o seu `Id`.

> Não commite token nem chat ID. Eles existem somente no `watchdog.env` da VPS
> (modo `0600`, listado no `.gitignore`).

---

## 2. Variáveis de ambiente (CT-02)

Todas as variáveis são carregadas do arquivo `watchdog.env` pelo cron
(`set -a && . ./watchdog.env && set +a`).

### Novas (watchdog)

| Variável | Obrigatória | Descrição |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Sim (para notificar) | Token do bot criado no @BotFather. Segredo — nunca logado nem commitado. |
| `TELEGRAM_CHAT_ID` | Sim (para notificar) | ID do chat que recebe as notificações. Segredo — nunca logado nem commitado. |
| `BAIXA_WATCHDOG_TEST_URL` | Sim | URL do vídeo pequeno e conhecido usado no download de teste (ex.: vídeo oficial curto <60s). Pode ser sobrescrita com `--url <url>`. Sem ela o watchdog sai com código 2. |

### Reutilizadas do app

| Variável | Descrição |
|---|---|
| `BAIXA_PROXY_URL` | URL do proxy usada pelo yt-dlp (`--proxy <url>`). Use a mesma do `baixa-music.service`. Opcional: quando ausente, nenhum proxy é passado. |
| `BAIXA_COOKIES_FILE` | Caminho do `cookies.txt` (formato Netscape) exportado de sessão logada. Ex.: `/opt/projects/baixa-music/cookies.txt` (modo `0600`). |
| `YTDLP_COOKIES_FILE` | Fallback de caminho de cookies usado quando `BAIXA_COOKIES_FILE` não está definida (default `/opt/projects/baixa-music/cookies.txt`). |

---

## 3. Categorias de diagnóstico e passo a passo

A classificação lê o stderr do yt-dlp (ignorando maiúsculas/minúsculas) e
avalia nesta ordem de prioridade (o primeiro match vence):

| Ordem | Categoria | Critério de detecção | Diagnóstico | Passo a passo |
|---|---|---|---|---|
| 1 | **cookie invalidado** | stderr contém `no longer valid` ou `rotated` | Sessão de cookies invalidada/rotacionada pelo YouTube. | Exporte cookies frescos no navegador logado e substitua o arquivo no caminho configurado (`BAIXA_COOKIES_FILE`). |
| 2 | **DRM experiment** | stderr contém `drm protected` ou `format is not available` | YouTube aplicando DRM/bloqueio de formato no vídeo de teste. | Aguarde/atualize o yt-dlp e teste novamente. |
| 3 | **bot-check** | stderr contém `Sign in to confirm` | YouTube exigiu confirmação de sessão logada. | Verifique se o `cookies.txt` contém sessão logada (`SID`/`LOGIN_INFO`/`SAPISID`) e exporte novamente. |
| 4 | **outro erro** | Nenhum dos padrões acima | Falha não reconhecida (ex.: erro de rede). | Inspecione o log do servidor e o stderr sanitizado na mensagem. |

### Passo a passo detalhado — cookie invalidado

1. Faça login no YouTube no navegador.
2. Exporte os cookies com a extensão **"Get cookies.txt LOCALLY"** (formato
   Netscape) a partir de `https://www.youtube.com`.
3. Substitua o arquivo em `/opt/projects/baixa-music/cookies.txt` (ou no
   caminho de `BAIXA_COOKIES_FILE`) e aplique `chmod 600`.
4. Não é necessário reiniciar o app nem o cron: o arquivo é lido a cada
   execução. O próximo check de 6h volta a passar em silêncio.

### Passo a passo detalhado — DRM experiment

1. Verifique se o yt-dlp está atualizado
   (`/opt/projects/baixa-music/.venv/bin/pip install --upgrade yt-dlp`).
2. Aguarde a próxima janela de 6h ou rode o watchdog manualmente (seção 4).
3. Se persistir, troque o vídeo de teste via `BAIXA_WATCHDOG_TEST_URL`.

### Passo a passo detalhado — bot-check

1. Confirme se o `cookies.txt` atual contém sessão logada:
   `grep -E 'SID|LOGIN_INFO|SAPISID' /opt/projects/baixa-music/cookies.txt`.
2. Se não contiver, exporte novamente do navegador logado e substitua o
   arquivo (`chmod 600`).
3. Rode manualmente o watchdog (seção 4) para confirmar.

### Passo a passo detalhado — outro erro

1. Abra o log: `tail -n 100 /var/log/baixa-cookie-watchdog.log`.
2. Verifique conectividade/proxy (`BAIXA_PROXY_URL`) e a mensagem de stderr
   sanitizada recebida no Telegram.
3. Se for erro de rede pontual, o próximo check de 6h reexecuta e renotifica.

---

## 4. Instalação do cron na VPS

Procedimento autossuficiente (executar como `root` na VPS `baixa-vps`, com o
repo em `/opt/projects/baixa-music`):

### 4.1. Atualizar o código e garantir o script executável

```bash
cd /opt/projects/baixa-music
git pull  # ou checkout do commit com scripts/cookie_watchdog.py
chmod +x scripts/cookie_watchdog.py
```

### 4.2. Criar o `watchdog.env` (modo 0600)

```bash
cd /opt/projects/baixa-music
cat > watchdog.env <<'EOF'
TELEGRAM_BOT_TOKEN=123456789:AA_seu_token_aqui
TELEGRAM_CHAT_ID=123456789
BAIXA_WATCHDOG_TEST_URL=https://www.youtube.com/watch?v=SEU_VIDEO_CURTO
BAIXA_PROXY_URL=http://USUARIO:SENHA@HOST:PORTA
BAIXA_COOKIES_FILE=/opt/projects/baixa-music/cookies.txt
EOF
chmod 600 watchdog.env
```

- `watchdog.env` já está no `.gitignore` — **nunca** deve ser versionado.
- `BAIXA_PROXY_URL` deve ser o mesmo valor usado pelo serviço do app (drop-in
  do systemd).
- `YTDLP_COOKIES_FILE` é o fallback opcional de cookies; `BAIXA_COOKIES_FILE`
  tem precedência.

### 4.3. Copiar o artefato cron e aplicar modo 0644

```bash
cd /opt/projects/baixa-music
cp scripts/baixa-cookie-watchdog.cron /etc/cron.d/baixa-cookie-watchdog
chmod 0644 /etc/cron.d/baixa-cookie-watchdog
```

O arquivo contém:

- cabeçalho `SHELL=/bin/bash` e `PATH=...`;
- expressão `0 */6 * * *` (4 execuções/dia, a cada 6h);
- usuário `root`;
- comando que entra em `/opt/projects/baixa-music`, carrega `watchdog.env`,
  adquire `flock -n /var/lock/baixa-cookie-watchdog.lock`, executa
  `.venv/bin/python scripts/cookie_watchdog.py` e grava a saída em
  `/var/log/baixa-cookie-watchdog.log`.

### 4.4. Confirmar que o cron está ativo

```bash
systemctl is-active cron   # deve imprimir: active
```

### 4.5. Validar manualmente

```bash
cd /opt/projects/baixa-music
set -a && . ./watchdog.env && set +a
.venv/bin/python scripts/cookie_watchdog.py          # caminho sucesso: exit 0, sem Telegram
.venv/bin/python scripts/cookie_watchdog.py --enviar-teste  # valida o canal Telegram
tail -n 20 /var/log/baixa-cookie-watchdog.log
```

Verifique que o log não contém o token do Telegram, o chat ID nem valores de
cookies.

### 4.6. Rollback

```bash
rm /etc/cron.d/baixa-cookie-watchdog
```

Interrompe o watchdog sem afetar o app nem o cron `baixa-ytdlp-update`.

---

## 5. Orçamento de tráfego

Cada check baixa um vídeo curto de teste, consumindo ~5–10 MB do plano de
proxy por execução. Com 4 execuções/dia (cada 6h), o consumo fica em torno de
**~30 MB/dia** (RNF-02). Mantenha `BAIXA_WATCHDOG_TEST_URL` apontando
para um vídeo oficial curto (<60s) para respeitar o orçamento.

---

## 6. Testes

A lógica de classificação e de notificação é coberta por
`tests/test_cookie_watchdog.py` (pytest, sem rede real):

```bash
.venv/bin/pytest tests/test_cookie_watchdog.py
```
