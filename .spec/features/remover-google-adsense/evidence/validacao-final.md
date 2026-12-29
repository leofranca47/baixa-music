# Evidence — Validação final (T08)

Data: 2026-12-29
Feature: remover-google-adsense

## (a) Lista de arquivos alterados/removidos — `git status --porcelain` (RF-07)

```text
D  .spec/features/verificacao-google-adsense/.handoff/description.md
D  .spec/features/verificacao-google-adsense/PHASES.md
D  .spec/features/verificacao-google-adsense/PLAN.md
D  .spec/features/verificacao-google-adsense/SPEC.md
 M app/main.py
D  app/static/ads.txt
 M app/static/index.html
 M tests/test_api.py
?? .spec/features/remover-google-adsense/evidence/
```

Sem entradas não rastreadas (`git status --porcelain --untracked-files=no`):

```text
D  .spec/features/verificacao-google-adsense/.handoff/description.md
D  .spec/features/verificacao-google-adsense/PHASES.md
D  .spec/features/verificacao-google-adsense/PLAN.md
D  .spec/features/verificacao-google-adsense/SPEC.md
 M app/main.py
D  app/static/ads.txt
 M app/static/index.html
 M tests/test_api.py
```

Alterados (M):
- `app/main.py`
- `app/static/index.html`
- `tests/test_api.py`

Removidos (D):
- `app/static/ads.txt`
- `.spec/features/verificacao-google-adsense/.handoff/description.md`
- `.spec/features/verificacao-google-adsense/PHASES.md`
- `.spec/features/verificacao-google-adsense/PLAN.md`
- `.spec/features/verificacao-google-adsense/SPEC.md`

Nota: a única entrada não rastreada (`?? .spec/features/remover-google-adsense/evidence/`) é o próprio diretório de evidence desta fase (`estado-pre-remocao.md` de T01 e este `validacao-final.md`), não uma alteração de aplicação. O conjunto de alterações/remoções rastreadas corresponde exatamente ao previsto (3 `M` + 5 `D`).

## (b) Comparação do trecho `<body>...</html>` (UI-01)

- Snapshot pré-remoção (T01): `estado-pre-remocao.md`, SHA-256 `e65edb0388aca2e450d2b0186d0adcca7de509754d3198e666c13e46ad6c884f` (15690 bytes)
- Pós-remoção (T02): `app/static/index.html`, SHA-256 `e65edb0388aca2e450d2b0186d0adcca7de509754d3198e666c13e46ad6c884f` (15690 bytes)
- Comparação direta de strings (`body_pos == snapshot_pre`): **IDÊNTICO** (byte-idêntica)

## (c) Verificação de resíduos e suíte (RF-04, RNF-01)

Comando:

```sh
git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md
```

Resultado: **0 linhas** (exit code 1; saída vazia).

Suíte (`.venv/bin/pytest`), executada em T07:

```text
tests/test_api.py ..........................                             [ 66%]
tests/test_downloader.py .............                                   [100%]

============================== 39 passed in 0.40s ==============================
```

- Coletados: **39** (26 `test_api.py` + 13 `test_downloader.py`)
- Resultado: **39 passed**, 0 failed, 0 errors, 0 skipped

Check one-off CT-01 (ASGITransport):
- `GET /ads.txt` → `404` com corpo `{"detail":"Not Found"}`
- `GET /` → `200`, sem `googlesyndication` e sem `ca-pub-2371359565933407`

Caches removidos após a última execução da suíte (RNF-02): `.pytest_cache/`, `app/__pycache__/`, `tests/__pycache__/` ausentes.

## (d) Elementos de anúncio `<ins>` (UI-01)

Contagem de `<ins` em `app/static/index.html`: **0** — nenhum elemento `<ins>` renderizado.

## (e) Hashes de `requirements.txt` / `pytest.ini` (RNF-03)

Comando:

```sh
sha256sum requirements.txt pytest.ini
```

Saída (idêntica ao baseline de T01):

```text
1be01884a939e6d9b2aa8ea7bb6581025740d283435356382c2ffd4dc03b7030  requirements.txt
d519cf350584983132931b08391d034882c1c2e5467c3afbaef8977181e00177  pytest.ini
```
