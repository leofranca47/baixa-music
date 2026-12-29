# Validação local — T12 (fase 8)

- **Data:** 2026-12-29
- **Ambiente:** estação local (`/home/leofranca47/Projects/baixa-youtube`), código pós-fases 1–7
- **Comando servidor:** `.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8011` (1 worker — RNF-04; porta 8011 porque a 8000 está ocupada por outro serviço local)
- **Configuração de ambiente para a validação (sem alteração de código):**
  - `BAIXA_COOKIES_FILE=/home/leofranca47/Downloads/cookies.txt` (cookies locais com `SID`/`LOGIN_INFO`/`SAPISID`, demonstrando RF-05 via env)
  - provider PO token local: container `brainicism/bgutil-ytdlp-pot-provider:latest` em `127.0.0.1:4416`
  - `.venv` atualizado para `yt-dlp 2026.12.12` (mesma versão da VPS) + `yt-dlp-ejs 0.9.0` (solver JS usado pelo yt-dlp nessa versão); `requirements.txt` não foi alterado

## Suite pytest (RNF-05)

```
$ .venv/bin/pytest tests/ -q
...................................................                      [100%]
51 passed in 0.47s
```

Inclui os testes de busca mockada (`tests/test_api.py`, `tests/test_downloader.py`) e a asserção de `POST /api/cookies` → 404.

## Checklist manual local

| Item | Resultado |
|---|---|
| `GET /` responde 200 e exibe campo de busca (`id="search-form"`) | OK |
| HTML sem `cookies-form`/`cookies-file`/`cookies-status` nem menção a cookies ao usuário | OK (0 ocorrências; `grep -ciE cookie` = 0) |
| HTML sem iframe/embed do YouTube nem `<video>`/`<audio>` (RF-14) | OK (0 ocorrências) |
| `POST /api/cookies` (FormData) → 404 (`{"detail":"Not Found"}`) | OK |
| `GET /api/search?q=Me%20at%20the%20zoo` → 200, 10 resultados | OK |
| Primeiro resultado: `jNQXAC9IVRw`, título `Me at the zoo`, canal `jawed`, duração 19s, `thumbnail_url` presente, visualizações 453061704 | OK |
| `GET /api/search?q=%20%20` → 422 com `detail` pt-BR (`Digite um termo para buscar.`) | OK |
| Baixar resultado da busca: `POST /api/convert` (202) com URL do 1º resultado → polling → `completed` → `GET /api/download/...` 200, `audio/mpeg`, 230509 bytes | OK |
| Colar URL direta (`https://www.youtube.com/watch?v=jNQXAC9IVRw`): `POST /api/convert` (202) → `completed` → `GET /api/download/...` 200, `audio/mpeg`, 230509 bytes (RF-12) | OK |
| Log do servidor sem path/valor de cookies (`grep` do caminho = 0) | OK |

## Correção descoberta durante a validação

A busca real falhou inicialmente (`NA` repetido no stdout): o yt-dlp interpreta `--print json` como nome de campo inexistente, não como JSON. Corrigido em `app/downloader.py` para `--print "%()j"` (saída JSON completa por entrada) e ajustada a asserção correspondente em `tests/test_downloader.py`. Após a correção, busca e downloads foram revalidados com sucesso (`pytest` verde: 51 passed).

## Observações

- O servidor local de validação e o container `baixa-pot-validacao` foram encerrados ao final.
- A validação em produção (VPS, T13) permanece fora desta fase.
