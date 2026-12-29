#!/usr/bin/env bash
# Confere se o incidente foi resolvido sem atalhos.
set -uo pipefail
CLUSTER=incidente-01
K="kubectl --context kind-$CLUSTER"
NO="$CLUSTER-worker"
falhas=0
ok()  { echo "  ok      $1"; }
nao() { echo "  falta   $1"; falhas=$((falhas+1)); }

$K get ns ml-team >/dev/null 2>&1 || { echo "Não encontrei o ambiente. Rode ./criar.sh primeiro."; exit 1; }

if $K -n ml-team wait --for=condition=complete job/treino-7b --timeout=30s >/dev/null 2>&1; then
  ok "o treino terminou"
else
  nao "o treino ainda não terminou"
fi

if $K get node "$NO" -o jsonpath='{range .spec.taints[*]}{.key}={.value}:{.effect}{"\n"}{end}' | grep -qx 'sku=gpu:NoSchedule'; then
  ok "o nó de GPU continua reservado"
else
  nao "o taint do nó sumiu, e agora qualquer pod pode ocupar a GPU"
fi

if [ "$($K get node "$NO" -o jsonpath='{.status.capacity.nvidia\.com/gpu}')" = "1" ]; then
  ok "o nó continua com uma GPU"
else
  nao "a quantidade de GPUs do nó foi alterada"
fi

if [ "$($K -n ml-team get job treino-7b -o jsonpath='{.spec.template.spec.containers[0].resources.limits.nvidia\.com/gpu}' 2>/dev/null)" = "1" ]; then
  ok "o treino continua pedindo GPU"
else
  nao "o treino não pede mais GPU, então rodaria em CPU"
fi

echo
if [ "$falhas" -eq 0 ]; then echo "Incidente resolvido."; else echo "Ainda falta: $falhas"; exit 1; fi
