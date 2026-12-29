#!/usr/bin/env bash
# Incidente 1: pod com GPU preso em Pending.
# Cria um cluster kind descartável e finge que um dos nós tem uma GPU.
set -euo pipefail

CLUSTER=incidente-01
K="kubectl --context kind-$CLUSTER"
cd "$(dirname "$0")"

for c in docker kind kubectl; do
  command -v "$c" >/dev/null || { echo "Falta instalar: $c"; exit 1; }
done
if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "O cluster $CLUSTER já existe. Rode ./limpar.sh antes de recriar."; exit 1
fi

kind create cluster --name "$CLUSTER" --wait 120s --config - <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
YAML

NO="$CLUSTER-worker"
$K wait --for=condition=Ready "node/$NO" --timeout=120s >/dev/null

# Anuncia uma GPU que não existe. O scheduler só conta unidades do recurso.
$K patch node "$NO" --subresource=status --type=json \
  -p '[{"op":"add","path":"/status/capacity/nvidia.com~1gpu","value":"1"}]' >/dev/null
$K label node "$NO" accelerator=nvidia >/dev/null
$K taint node "$NO" sku=gpu:NoSchedule >/dev/null

for _ in $(seq 1 30); do
  [ "$($K get node "$NO" -o jsonpath='{.status.allocatable.nvidia\.com/gpu}')" = "1" ] && break
  sleep 2
done

$K create namespace ml-team >/dev/null
$K apply -f ambiente.yaml >/dev/null
$K -n ml-team rollout status deploy/notebook-ana --timeout=180s >/dev/null
$K apply -f treino.yaml >/dev/null

cat <<TXT

Ambiente pronto. O chamado:

  "O treino-7b está parado há 20 minutos e preciso do resultado hoje."

Comece por aqui:

  kubectl --context kind-$CLUSTER -n ml-team get pods

Quando achar que resolveu, rode ./verificar.sh
TXT
