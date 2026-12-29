#!/usr/bin/env bash
# Instala a skill DIRETOR STUDIO nas pastas de skills das IAs.
# Uso: bash install.sh [--projeto] [codex] [claude] [cursor] [gemini] [agents]
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NOME="diretor-studio"
ESCOPO="usuario"
ALVOS=()
for a in "$@"; do
  case "$a" in
    --projeto) ESCOPO="projeto" ;;
    codex|claude|cursor|gemini|agents) ALVOS+=("$a") ;;
    -h|--help) sed -n '2,3p' "$0"; exit 0 ;;
    *) echo "Opção desconhecida: $a"; exit 1 ;;
  esac
done
[ ${#ALVOS[@]} -eq 0 ] && ALVOS=(agents claude cursor gemini)

if [ "$ESCOPO" = "projeto" ]; then BASE="$PWD"; PRE="."; else BASE="$HOME"; PRE="$HOME/."; fi

destino() {
  case "$1" in
    codex|agents) echo "${PRE}agents/skills" ;;
    claude) echo "${PRE}claude/skills" ;;
    cursor) echo "${PRE}cursor/skills" ;;
    gemini) echo "${PRE}gemini/skills" ;;
  esac
}

for alvo in "${ALVOS[@]}"; do
  D="$(destino "$alvo")"
  mkdir -p "$D"
  rm -rf "$D/$NOME"
  mkdir -p "$D/$NOME"
  (cd "$SRC" && tar --exclude='./.git' --exclude='__pycache__' -cf - .) | (cd "$D/$NOME" && tar -xf -)
  echo "Instalado ($alvo): $D/$NOME"
done

echo
echo "Dependências: python -m pip install -r <pasta da skill>/requirements.txt  (e ffmpeg no PATH)"
echo "Teste: python <pasta da skill>/scripts/diretor.py <pasta da skill>/exemplos/roteiro-exemplo.txt --duracao 30"
