# Prompt para o harness — corrigir o Baixa Músicas na VPS

Contexto: sistema em https://baixa.lgfsoft.com.br/ (baixar músicas/áudios).
Localmente, no computador do Leonardo, funciona. Na VPS, não funciona.
Objetivo: diagnosticar a causa raiz e corrigir para funcionar na VPS,
sem quebrar o funcionamento local.

## Passo 1 — Diagnosticar antes de corrigir

Não chute a correção. Primeiro reproduza o erro na VPS e colete evidência:

1. Rode o comando de download manualmente no container/servidor da VPS
   (o mesmo que a aplicação executa, ex.: yt-dlp com os mesmos argumentos)
   com uma URL de teste e capture a saída de erro completa, com --verbose
   se for yt-dlp.
2. Confira as versões na VPS vs. local: yt-dlp, ffmpeg, runtime JavaScript
   (Node/Deno), PHP e extensões. Versão antiga do yt-dlp é causa comum:
   o YouTube muda o player e versões velhas param de extrair.
3. Verifique se o erro é de bloqueio por IP de datacenter: mensagens como
   "Sign in to confirm you're not a bot", HTTP 403 ou "This video is not
   available" só na VPS indicam que o YouTube está barrando o IP da VPS,
   enquanto o IP residencial local passa.
4. Verifique o básico do ambiente: ffmpeg instalado e no PATH, permissão
   de escrita na pasta temporária/de downloads, espaço em disco, limite de
   tempo de execução (timeout do PHP-FPM/Nginx) para downloads longos,
   e se o processo roda como usuário sem permissão de rede/cache.
5. Confira os logs da aplicação e do servidor web no momento da falha.

Me mostre o erro encontrado e a causa provável antes de aplicar a correção,
se houver mais de uma hipótese.

## Passo 2 — Corrigir conforme a causa

- yt-dlp desatualizado: atualizar para a última versão estável e deixar um
  mecanismo de atualização periódica (o yt-dlp quebra com frequência quando
  o YouTube muda; tratar atualização como manutenção recorrente, não evento
  único). Garantir ffmpeg e um runtime JavaScript (Node ou Deno) instalados,
  pois extratores atuais dependem disso para resolver desafios do player.
- Bloqueio por IP de datacenter / pedido de login: usar cookies de uma conta
  Google/YouTube exportados em arquivo (cookies.txt) passado ao yt-dlp
  (--cookies), com o arquivo fora do repositório, permissão restrita e
  caminho configurável por variável de ambiente. Alternativas, nesta ordem:
  cliente alternativo do yt-dlp (--extractor-args "youtube:player_client=...")
  quando aplicável; proxy residencial configurável por variável de ambiente
  (NÃO contratar nem configurar proxy pago sem o Leonardo aprovar — só deixar
  o suporte pronto e desligado por padrão).
- Timeout: download não deve rodar dentro da requisição HTTP. Se ainda não
  for assim, mover para fila/job em background (queue do Laravel) com status
  consultável pela tela, e ajustar timeouts do job.
- Permissões/pastas: garantir pasta de downloads e temporária graváveis pelo
  usuário do PHP-FPM/container, com limpeza de arquivos antigos.
- Erros para o usuário: quando o download falhar, a tela mostra mensagem
  clara em pt-BR ("Não foi possível baixar este vídeo agora. Tente outro
  link.") e o erro técnico completo vai para o log — nunca stack trace
  na tela.

## Passo 3 — Validar

- Testar na VPS com pelo menos 2 URLs diferentes (uma música e um vídeo
  longo) até o arquivo final ser gerado e baixável pela tela.
- Confirmar que o funcionamento local continua igual.
- Rodar os testes do projeto e o composer audit.
- Limpar caches e reiniciar o que for necessário.

## Regras

- Não commitar cookies, tokens ou credenciais no repositório; segredos só em
  variável de ambiente/arquivo fora do git, e me dizer exatamente onde o
  Leonardo precisa colocar o cookies.txt se essa for a solução.
- Não alterar o .env de produção diretamente; listar as variáveis novas que
  ele precisa adicionar.
- Ao final, resumir: causa raiz encontrada, correção aplicada, versões
  finais (yt-dlp/ffmpeg) e o que o Leonardo precisa fazer manualmente
  (ex.: exportar cookies, aprovar proxy) se algo depender dele.