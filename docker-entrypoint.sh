#!/bin/sh
set -e

echo "Aplicando migrações do banco de dados..."
alembic upgrade head

echo "Iniciando aplicação..."
exec "$@"
