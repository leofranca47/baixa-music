# Baixa YouTube 🎵

Aplicação web local minimalista (FastAPI + HTML5/Tailwind CSS) para baixar e extrair áudio de vídeos do YouTube em formatos de alta qualidade (`MP3`, `M4A` e `WAV`) utilizando diretamente `yt-dlp` e `ffmpeg` em subprocesso no servidor.

## 🚀 Funcionalidades

- **Extração de Áudio Local:** Executa `yt-dlp` com flags de alta fidelidade (`--extract-audio --audio-quality 0`) e conversão via `ffmpeg`.
- **Formatos Suportados:** `MP3` (padrão), `M4A` e `WAV`.
- **Interface Intuitiva:** Página única limpa com Tailwind CSS, feedback visual de processamento (spinner/status) e download automático imediato.
- **Ciclo de Vida Limpo:** Os arquivos temporários são armazenados em diretórios temporários isolados e excluídos automaticamente após o término do streaming de download pelo navegador.
- **Segurança:** Execução de subprocessos com lista explícita de argumentos (`asyncio.create_subprocess_exec`) sem shell (`shell=False`), prevenindo injeção de comandos.
- **Autenticação Opcional via Cookies:** Se existir um arquivo de cookies do YouTube (Netscape format), ele é repassado ao yt-dlp com `--cookies`, contornando bot-check/403 em IPs de datacenter.

---

## 📋 Pré-requisitos

Certifique-se de ter instalado no sistema operacional:
- **Python 3.10+**
- **yt-dlp** (ex: `sudo pacman -S yt-dlp` ou `sudo apt install yt-dlp` ou via pip)
- **ffmpeg** (ex: `sudo pacman -S ffmpeg` ou `sudo apt install ffmpeg`)
- **Node.js 20+** (runtime JS exigido pelo yt-dlp para os desafios do YouTube; habilitado via `--js-runtimes node`)
- **Docker** (para o servidor de PO token — ver abaixo)

### Servidor de PO Token (bgutil) — obrigatório em produção

O YouTube aplica bot-check a IPs de datacenter. O provider bgutil gera PO tokens
que tornam o tráfego anônimo mais legítimo:

```bash
docker run -d --init --name bgutil-provider --restart unless-stopped \
  -p 127.0.0.1:4416:4416 brainicism/bgutil-ytdlp-pot-provider
```

O plugin (`pip install bgutil-ytdlp-pot-provider`, já no requirements.txt) conecta
automaticamente em 127.0.0.1:4416 e o app força a negociação com
`youtube:fetch_pot=always`. Sem o container no ar o site ainda funciona, mas vídeos
protegidos por bot-check falham.

### Cookies do YouTube (necessário para vídeos com bot-check)

Mesmo com PO token, o YouTube pode exigir sessão logada para vídeos específicos
a partir de IPs de datacenter. Exporte os cookies de uma sessão logada com uma
extensão como "Get cookies.txt LOCALLY" e configure `BAIXA_COOKIES_FILE`
(ver [Variáveis de ambiente](#variáveis-de-ambiente)). O arquivo é lido a cada
conversão — atualizar o conteúdo não exige restart. Também é possível enviar o
`cookies.txt` pela interface web (`POST /api/cookies`), que valida a sessão
logada antes de gravar.

Cookies expirados/rotacionados geram apenas um warning e o download segue anônimo.

---

## 🔐 Variáveis de ambiente

O comportamento de produção é controlado por variáveis de ambiente opcionais —
nenhuma é obrigatória para o funcionamento local.

### `BAIXA_COOKIES_FILE`

Caminho do arquivo `cookies.txt` (formato Netscape) exportado de uma sessão
**logada** no YouTube. Quando definida e o arquivo existir, o comando do yt-dlp
recebe `--cookies <caminho>`. Quando ausente, nenhuma flag de cookies é passada
(fluxo local permanece inalterado).

**Onde colocar o arquivo (regras de segurança — RNF-03):**

- **Fora do repositório git** — nunca dentro de `baixa-youtube/` nem versionado.
  Sugestão: `/opt/projects/baixa-music/cookies.txt` na VPS (fora do clone do
  repositório) ou `~/.config/baixa-music/cookies.txt` em máquinas locais.
- **Permissão `0600`** (somente o dono lê e escreve):
  ```bash
  chmod 600 /opt/projects/baixa-music/cookies.txt
  ```
- **Nunca commitar**: o `.gitignore` já cobre `cookies.txt` e `*.cookies.txt`.
- O conteúdo do arquivo nunca é logado nem retornado pela API.

**Como exportar do navegador:**

1. Faça login no YouTube no navegador.
2. Instale uma extensão de exportação de cookies em formato Netscape, como
   **"Get cookies.txt LOCALLY"** (Chrome/Edge/Firefox).
3. Estando em `https://www.youtube.com`, exporte os cookies para um arquivo
   `.txt` e salve-o no caminho escolhido (fora do repositório).
4. Defina a variável de ambiente apontando para esse caminho, por exemplo no
   `.env` de produção (systemd `Environment=`) ou na sessão:
   ```bash
   export BAIXA_COOKIES_FILE=/opt/projects/baixa-music/cookies.txt
   ```
5. Aplique `chmod 600` no arquivo. O download carrega o arquivo a cada
   conversão; não é preciso reiniciar o serviço para atualizar o conteúdo.

Consulte o arquivo de evidência
`.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md`
para o contexto do diagnóstico na VPS.

### `BAIXA_PROXY_URL`

URL de proxy HTTP/HTTPS/SOCKS usada pelo yt-dlp (`--proxy <url>`). **Desligada
por padrão**: quando a variável não existe, nenhum proxy é utilizado. Exemplo
(somente se um proxy já aprovado estiver disponível):

```bash
export BAIXA_PROXY_URL=http://127.0.0.1:8080
```

> **Proxy pago só com aprovação.** Nenhum proxy pago é contratado ou
> configurado pelo projeto; o suporte existe apenas para uso futuro mediante
> aprovação explícita do responsável.

### Atualização periódica do yt-dlp

Na VPS, o yt-dlp do venv da aplicação é atualizado automaticamente **uma vez
por semana, todo domingo às 04:00** (horário de `America/Sao_Paulo`), via cron
do sistema (`/etc/cron.d/baixa-ytdlp-update`) executando
`/usr/local/bin/baixa-update-ytdlp`:

```bash
# Script: /usr/local/bin/baixa-update-ytdlp (modo 0755)
# Executa "$VENV/bin/pip install --upgrade --quiet yt-dlp" com flock
# e registra o resultado em /var/log/baixa-ytdlp-update.log.
```

- **Frequência:** semanal (domingo, 04:00).
- **Log:** `/var/log/baixa-ytdlp-update.log`.
- **Rollback** em caso de regressão:
  `/opt/projects/baixa-music/.venv/bin/pip install "yt-dlp==<versão-anterior>"`.
- O link `/usr/local/bin/yt-dlp` aponta para o binário do venv e acompanha a
  atualização automaticamente.

Detalhes completos em
`.spec/features/corrigir-baixa-musicas-na-vps/evidence/atualizacao-ytdlp.md`.

### Watchdog de cookies (alerta no Telegram)

Na VPS, um watchdog executa um download de teste a cada 6 horas com a mesma
configuração do app (proxy + cookies). Em caso de falha (cookie invalidado,
DRM experiment, bot-check ou outro erro), notifica o operador via Telegram com
diagnóstico e passo a passo; em sucesso, fica silencioso. Veja o guia completo
de variáveis de ambiente, categorias e instalação do cron em
[docs/cookies-watchdog.md](docs/cookies-watchdog.md).

### Ações manuais necessárias do Leonardo

1. **Cookies (se a VPS voltar a pedir login em vídeos):** exportar o
   `cookies.txt` logado no YouTube e salvá-lo fora do repositório (ex.:
   `/opt/projects/baixa-music/cookies.txt`), aplicar `chmod 600` e definir
   `BAIXA_COOKIES_FILE` no ambiente do `baixa-music.service`; reiniciar o
   serviço para carregar a variável.
2. **Proxy (opcional, desligado por padrão):** só definir `BAIXA_PROXY_URL` se
   houver um proxy aprovado; não contratar proxy pago sem aprovação.
3. **Confirmar o cron:** verificar que `/etc/cron.d/baixa-ytdlp-update` está
   ativo e que o `cron` está rodando na VPS (já instalado em T03).
4. **Deploy:** manter **um único worker** do uvicorn (o store de tarefas é em
   memória; múltiplos workers quebram o endpoint de status) e reiniciar o
   `baixa-music.service` após deploy das mudanças.

---

## 🛠️ Instalação e Execução

### 1. Criar e ativar o ambiente virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Instalar dependências

```bash
pip install -r requirements.txt
```

### 3. Iniciar o servidor de desenvolvimento

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Abra no seu navegador: [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## 🧪 Executando os Testes

Os testes automatizados cobrem rotas HTTP, validação de entradas, execução de subprocesso e limpeza de arquivos temporários:

```bash
pytest
```

---

## 🤖 Execução automatizada (ralph)

O projeto usa o orquestrador de fases **ralph** para implementação automática (uma sessão por fase, gates mecânicos, um commit por fase concluída). O wrapper `./ralph.sh` na raiz **sempre** invoca o ralph de `~/.config/opencode/scripts/ralph.sh` com os defaults do projeto:

- **Engine:** `opencode`
- **Modelo:** `vercel/deepseek/deepseek-v4.1-flash-1214`
- **Testes (gate 2):** `.venv/bin/pytest tests/` (caminho completo do venv — o gate 2 roda fora do PATH do venv)
- **Dashboard:** painel ao vivo no terminal (`--dashboard`)

```bash
# Executar as fases planejadas de uma feature
./ralph.sh .spec/features/corrigir-baixa-musicas-na-vps/PHASES.md

# Com opções extras (repassadas ao ralph)
./ralph.sh --from 3 --keep-going .spec/features/corrigir-baixa-musicas-na-vps/PHASES.md
```

---

## 📡 API Endpoints

- `GET /`: Serve a interface web interativa.
- `POST /api/convert`: Enfileira a extração e conversão do áudio em background
  e responde imediatamente `202` com `{task_id, status_url}` (não aguarda o
  término do download).
  - Payload JSON:
    ```json
    {
      "url": "https://www.youtube.com/watch?v=...",
      "format": "mp3"
    }
    ```
- `GET /api/status/{task_id}`: Retorna `200` com
  `{task_id, status, download_url?, error_message?}`. `status` é um de
  `pending`, `processing`, `completed`, `failed`; `download_url` só aparece em
  `completed`; `error_message` (mensagem amigável pt-BR) só em `failed`;
  retorna `404` para `task_id` desconhecido.
- `GET /api/download/{task_id}`: Faz o streaming do arquivo final para download no navegador e agenda a exclusão do arquivo temporário (apenas para tarefas `completed`).
- `POST /api/cookies`: Recebe e valida um `cookies.txt` do YouTube enviado pela interface.
# baixa-music
