#!/usr/bin/env bash
# Cria um log de acesso de exemplo, no formato padrão do nginx.
set -euo pipefail
mkdir -p logs
paginas=(/ /produtos /carrinho /login /api/pedidos)
for i in $(seq 1 500); do
  status=200
  [ $((i % 9)) -eq 0 ] && status=404
  pagina=${paginas[$((i % 5))]}
  # O problema do exemplo: a API de pedidos falha de vez em quando.
  [ "$pagina" = /api/pedidos ] && [ $((i % 4)) -eq 0 ] && status=500
  printf '203.0.113.%d - - [%s] "GET %s HTTP/1.1" %d %d "-" "curl/8.5.0"\n' \
    $((i % 20 + 1)) "$(LC_ALL=C date '+%d/%b/%Y:%H:%M:%S %z')" "$pagina" "$status" $((RANDOM % 5000 + 200))
done >> logs/acesso.log
echo "500 linhas em logs/acesso.log"
