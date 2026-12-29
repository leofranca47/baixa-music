# Remoção completa do Google AdSense

Remova deste projeto tudo que foi inserido para o Google AdSense: o script com
o cliente ca-pub-2371359565933407 que está no head do layout principal e o
arquivo ads.txt da raiz pública, se ele tiver sido criado.

Não deixe nenhum resíduo: confira se não ficou referência ao AdSense em nenhum
arquivo do projeto. Ao final, rode os testes, limpe os caches se houver, e
liste os arquivos alterados ou removidos.

## Decisões do desenvolvedor (checkpoint §3, 2026-12-29)

- Tier: standard (6 ACs confirmadas)
- **Deploy VPS incluído no escopo**: produção (https://baixa.lgfsoft.com.br)
  também deve ficar limpa — remover `/ads.txt` e o script da home em produção
- Aguardar /ai-context concluir antes de planejar (este SPEC/PLAN referenciará
  a árvore de arquitetura criada por ele)

## Evidência da sonda inicial (2026-12-29)

Referências AdSense em arquivos rastreados:
- `app/main.py` — 3 ocorrências
- `app/static/index.html` — 1 ocorrência
- `tests/test_api.py` — 6 ocorrências

`.phases/` contém matches mas são logs de execução do ralph (não rastreados,
fora do git via .git/info/exclude).