# Watchdog de cookies com notificação via Telegram

Automatizar a DETECÇÃO da troca de cookies do YouTube na VPS (o export do
navegador continua manual — a sessão fresca só existe no browser).

## Decisões do desenvolvedor (checkpoints §3, 2026-12-29)

- Abordagem: **A — Watchdog + notificação** (semi-automático; descartadas:
  B extensão auto-upload — código novo + superfície de segurança;
  C conta dedicada aged — sem código, pode combinar depois)
- Canal de notificação: **Telegram** (bot criado pelo @BotFather; token via
  variável de ambiente na VPS; chat ID idem)
- Frequência: **a cada 6 horas** (4 checks/dia; detecção de cookie morto em até
  6h; consumo mínimo de tráfego do plano de proxy)
- Script versionado no repo + cron instalado na VPS no deploy

## ACs confirmadas (6)

1. Watchdog na VPS executa download de teste periódico (a cada 6h) com um
   vídeo pequeno conhecido, usando a MESMA configuração do app (proxy sticky
   US + cookies.txt via env/flags do downloader)
2. Quando o teste falha, o sistema classifica o modo de falha pelo stderr:
   cookie invalidado ("no longer valid"/rotated) / DRM experiment
   ("drm protected"/"format is not available") / bot-check ("Sign in to
   confirm") / outro erro
3. Notificação Telegram enviada ao Leonardo com o diagnóstico classificado +
   passo a passo do que fazer (ex.: cookie morto → "exporte cookies frescos
   no navegador logado e envie o caminho")
4. Silencioso quando o teste passa (nenhum alerta, sem ruído)
5. Script versionado no repo (ex.: scripts/cookie_watchdog.py) + cron
   instalado na VPS pelo deploy (mesmo padrão do cron yt-dlp existente)
6. Token do bot Telegram e chat ID via variáveis de ambiente (nunca no
   repo); testes para a lógica de classificação; documentação

## Contexto técnico (estabelecido no mesmo dia)

- Playbook completo do diagnóstico em `procedures/checklist-download-baixa-music.md`
  (memória do projeto ai-memory)
- Config atual do app: BAIXA_PROXY_URL (drop-in systemd, sticky US
  `LOGIN__cr.us;sessid.baixa001:SENHA@gw.dataimpulse.com:823`),
  cookies em /opt/projects/baixa-music/cookies.txt (0600, lido a cada
  download, auto-registrado pelo yt-dlp)
- VPS: baixa-vps (root@2.24.101.80), app /opt/projects/baixa-music,
  systemd baixa-music.service, cron yt-dlp em /etc/cron.d/baixa-ytdlp-update
- O download de teste do watchdog consome tráfego do plano DataImpulse
  (~5-10 MB por check com vídeo curto; 4 checks/dia ≈ 30 MB/dia)