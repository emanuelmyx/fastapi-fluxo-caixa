#!/usr/bin/env bash
# Gera fluxo-caixa-lambda.zip com o código e as dependências (runtime Python 3.12, x86_64).
set -euo pipefail

cd "$(dirname "$0")/.."

rm -rf build fluxo-caixa-lambda.zip
mkdir build

# Baixa wheels compatíveis com o ambiente do Lambda, independentemente do seu SO.
pip install -r requirements-lambda.txt \
  --target build \
  --platform manylinux2014_x86_64 \
  --implementation cp \
  --python-version 3.12 \
  --only-binary=:all: \
  --upgrade

cp -r app build/app

(cd build && zip -qr ../fluxo-caixa-lambda.zip . -x "*__pycache__*" "*.dist-info/*")

echo "Pacote gerado: fluxo-caixa-lambda.zip ($(du -h fluxo-caixa-lambda.zip | cut -f1))"
