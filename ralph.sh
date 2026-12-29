#!/usr/bin/env bash
#
# ralph.sh — wrapper do projeto baixa-youtube
#
# Sempre executa o ralph da raiz (~/.config/opencode/scripts/ralph.sh) com os
# defaults deste projeto:
#
#   engine     opencode
#   modelo     vercel/deepseek/deepseek-v4.1-flash-1214
#   testes     pytest tests/ (gate 2)
#   dashboard  painel ao vivo no terminal
#
# Uso:
#   ./ralph.sh [opcoes-extra] <caminho-do-PHASES.md>
#
#   Exemplo:
#     ./ralph.sh .spec/features/corrigir-baixa-musicas-na-vps/PHASES.md
#
# Opções extras são repassadas ao ralph (ex.: --from 3, --keep-going).
#
set -euo pipefail

RALPH="$HOME/.config/opencode/scripts/ralph.sh"

if [ ! -x "$RALPH" ]; then
    echo "Erro: ralph não encontrado ou não executável em: $RALPH" >&2
    exit 1
fi

# Caminho absoluto do projeto (funciona de qualquer diretório)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# pytest do venv, com caminho completo — o gate 2 do ralph roda o comando em um
# ambiente onde o .venv pode não estar no PATH.
PYTEST="$PROJECT_DIR/.venv/bin/pytest"
if [ ! -x "$PYTEST" ]; then
    echo "Erro: pytest não encontrado em: $PYTEST" >&2
    echo "       Rode 'python3 -m venv .venv && .venv/bin/pip install -r requirements.txt'" >&2
    exit 1
fi

exec "$RALPH" \
    --engine opencode \
    --model "vercel/deepseek/deepseek-v4.1-flash-1214" \
    --test-cmd "$PYTEST $PROJECT_DIR/tests/" \
    --dashboard \
    "$@"