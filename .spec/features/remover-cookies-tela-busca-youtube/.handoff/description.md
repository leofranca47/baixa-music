# Baixa Músicas: remover cookies da tela + busca no YouTube (+ corrigir download)

Projeto: baixa-youtube (Python/FastAPI), em https://baixa.lgfsoft.com.br/.
O download já funciona na VPS sem o usuário enviar cookies. Duas mudanças + um
incidente:

## 0. Incidente: download falhando em produção (verificado 2026-12-29)

POST /api/convert retorna 202 normalmente, mas a tarefa vai para `failed`
com a mensagem amigável. Testado com task_id 9a3ef711-a86e-420e-89d5-b15dba4d9b64
(https://www.youtube.com/watch?v=jNQXAC9IVRw). Causa raiz NÃO diagnosticada.
O plano inclui fase de diagnóstico + correção ANTES de qualquer outra coisa
(mesmo padrão da feature corrigir-baixa-musicas-na-vps: evidência antes de
correção). Hipóteses a investigar: yt-dlp desatualizado de novo, sessão dos
cookies da VPS expirada (Google), PO token server fora do ar, mudança do
player do YouTube.

## 1. Remover o envio de arquivo de cookies da tela

- Tirar da interface o campo/botão de upload do arquivo de cookies e qualquer
  texto que peça isso ao usuário.
- Remover o código de backend que recebia e salvava esse arquivo, se ele só
  existia para esse fluxo. Se o suporte a cookies via variável de ambiente
  do servidor já existir, manter esse (é configuração do servidor, não do
  usuário) — só sai o envio pela tela.
- Garantir que nenhum arquivo de cookies enviado por usuários fique salvo
  no servidor; limpar os que existirem dessa funcionalidade.

## 2. Busca de vídeos do YouTube por nome, dentro do sistema

- Campo de busca na tela inicial: o usuário digita o nome da música/vídeo e
  clica em buscar (ou aperta Enter).
- A busca roda no backend usando o próprio yt-dlp já instalado, com a
  sintaxe de busca dele (ytsearchN:termo, ex.: ytsearch10:termo), sem
  precisar de chave da API do YouTube. Usar extração leve
  (--flat-playlist / extract_flat) para a busca ser rápida, sem baixar nada.
- Mostrar os resultados em lista/cards com: miniatura (thumbnail), título,
  canal, duração e, se vier fácil, visualizações. Limitar a 10 resultados.
- Cada resultado tem um botão "Baixar" que reaproveita o fluxo de download
  que já existe (background, status, mensagem amigável), passando a URL do
  vídeo escolhido. Manter também o campo atual de colar a URL direto —
  a busca é um caminho a mais, não substitui.
- Estados da tela: carregando durante a busca, "nenhum resultado" quando não
  achar, e mensagem de erro amigável em pt-BR se a busca falhar (erro
  técnico só no log).
- Busca com timeout razoável no backend e sem travar a requisição por
  muito tempo; se demorar, responder com erro amigável.
- Não embutir player do YouTube nem reproduzir o vídeo na página; é só
  listar resultados para o usuário escolher qual baixar.
- Sanitizar o termo de busca (nunca montar comando de shell com texto do
  usuário; passar como argumento separado ao subprocesso, como já é feito
  no download).

## Validação

- Testar local e na VPS: buscar um termo conhecido, ver os resultados com
  miniatura e duração, escolher um e baixar até o fim pelo fluxo existente.
- Confirmar que colar a URL direto continua funcionando.
- Confirmar que não restou nenhum campo de cookies na tela nem rota de
  upload de cookies ativa.
- Rodar os testes do projeto (pytest) e adicionar testes para a busca
  (mock do yt-dlp) e para a ausência da rota de cookies.
- Ao final, listar arquivos alterados e o que o Leonardo precisa fazer no
  deploy, se algo.

## Fora de escopo

- Não adicionar anúncios nem código do Google AdSense neste projeto.
- Não pedir login do YouTube/Google ao usuário em nenhum momento.

## Decisões do desenvolvedor (checkpoint §3, 2026-12-29)

- Tier: complete (13 ACs; nova superfície de API pública /api/search)
- Correção do download inclusa como fase inicial do plano
- Aguardar o run ralph do remover-google-adsense concluir antes de gerar o
  SPEC (árvore limpa, evidência estável)
- Arquitetura: referências PRESENTES (AGENTS.md, docs/agents/architecture.md,
  docs/agents/domain_rules.md)