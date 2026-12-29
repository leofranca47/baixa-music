# Rolar a página até o loading ao iniciar download

Quero que quando clicar em baixar role a pagina para baixo, pois é no final
da pagina que tem o loading.

## Decisões do desenvolvedor (checkpoint §3, 2026-12-29)

- Tier: light (3 ACs confirmadas)
- Os DOIS caminhos de download rolam: botão "Baixar" dos resultados de busca
  E o fluxo de URL colada ("Converter e Baixar")
- Mudança só em app/static/index.html (frontend puro), zero backend,
  suíte pytest 100% verde