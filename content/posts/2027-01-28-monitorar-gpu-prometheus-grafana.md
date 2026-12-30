---
slug: "monitorar-gpu-prometheus-grafana"
title: "Como monitorar GPU com Prometheus e Grafana"
description: "Métricas, painel e alertas de GPU com dcgm-exporter, Prometheus e Grafana. Inclui a troca de nomes da versão 4.9 e um laboratório sem GPU."
date: 2027-01-28T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - nvidia
  - prometheus
  - grafana
  - observabilidade
---

O caminho padrão é instalar o **dcgm-exporter** da NVIDIA em cada nó, coletar com o Prometheus e ver no Grafana. Comece com cinco medidas: uso, memória, temperatura, potência e erros XID.

**Se você já monitora GPU, confira a versão antes de continuar.** O dcgm-exporter 4.9, de novembro de 2026, trocou os nomes das métricas e as unidades. Um alerta antigo pode ter parado de funcionar sem avisar.

## O que mudou na versão 4.9

| Até a 4.8 | A partir da 4.9 | Unidade |
|---|---|---|
| `DCGM_FI_DEV_GPU_UTIL` | `DCGM_FI_DEV_GPU_UTIL_RATIO` | de 0 a 100 para 0 a 1 |
| `DCGM_FI_DEV_FB_USED` | `DCGM_FI_DEV_FB_USED_BYTES` | de MiB para bytes |
| `DCGM_FI_DEV_GPU_TEMP` | `DCGM_FI_DEV_GPU_TEMP_CELSIUS` | continua em °C |
| `DCGM_FI_DEV_POWER_USAGE` | `DCGM_FI_DEV_BOARD_POWER_WATTS` | continua em watts |
| `DCGM_FI_DEV_XID_ERRORS` | `DCGM_FI_DEV_XID_ERROR` | continua o código |

São os nomes da [lista padrão do exporter](https://github.com/NVIDIA/dcgm-exporter/blob/4.10.0/etc/default-counters.csv). Quem usa uma lista própria pode continuar vendo os antigos.

O problema é silencioso. Um alerta `DCGM_FI_DEV_GPU_TEMP > 85` sobre uma métrica que não existe mais não dá erro. Ele só nunca dispara. E trocar apenas o nome não basta: `DCGM_FI_DEV_GPU_UTIL_RATIO > 90` também nunca dispara, porque o valor agora vai até 1.

Durante a migração, com nós nas duas versões, esta consulta cobre os dois casos:

```promql
DCGM_FI_DEV_GPU_UTIL_RATIO or DCGM_FI_DEV_GPU_UTIL / 100
```

## Teste sem GPU

Este laboratório sobe o Prometheus, o Grafana e um exporter simulado, que publica quatro GPUs que não existem. Os nomes e as unidades são os da versão nova.

```bash
mkdir -p monitorar-gpu/grafana && cd monitorar-gpu
for f in compose.yaml gpu_simulada.py prometheus.yml alertas.yml \
         grafana/fonte.yaml grafana/paineis.yaml grafana/gpu.json; do
  curl -fsSL https://ricardomartins.com.br/labs/monitorar-gpu/$f -o $f
done
docker compose up -d
```

Abra `http://localhost:3000/d/gpu-lab`:

![Painel do Grafana com uso, memória, temperatura e potência de quatro GPUs simuladas](/images/monitorar-gpu-grafana.png)

Olhe a GPU 2. O `notebook-ana` reservou a placa, ocupa 25% da memória e usa 0% dela. Espere uns dois minutos e abra `http://localhost:9090/alerts`. O alerta `GPUReservadaEParada` aponta o notebook.

Na nuvem, essa placa custa o mesmo que a do treino.

## As cinco medidas

**Uso (`GPU_UTIL_RATIO`).** Mostra se havia algum trabalho na placa, e não se ela foi bem aproveitada. Uma GPU a 100% pode estar fazendo pouco. Serve muito bem para achar placa parada.

**Memória (`FB_USED_BYTES`).** Divida por `FB_CAPACITY_BYTES`. Cuidado com servidor de LLM: o vLLM reserva quase toda a memória ao subir, então 90% ali é normal. Nesse caso, olhe a fila e o uso do KV cache nas métricas do próprio vLLM.

**Temperatura (`GPU_TEMP_CELSIUS`).** Placa quente reduz a velocidade para se proteger. O sintoma é o job ficar mais lento, sem erro nenhum.

**Potência (`BOARD_POWER_WATTS`).** Boa para confirmar o uso. Placa a 100% com potência perto da mínima não está fazendo trabalho pesado.

**Erros XID (`XID_ERROR`).** São códigos do driver da NVIDIA. Alguns vêm da aplicação e outros indicam defeito na placa. A documentação da NVIDIA tem uma tabela com cada código.

## Os alertas

O `alertas.yml` do laboratório usa tempos curtos. Para produção, comece por aqui e ajuste ao seu ambiente:

| Alerta | Condição | Por quanto tempo |
|---|---|---|
| Reservada e parada | uso abaixo de 5% com pod associado | 1 hora |
| Memória quase cheia | acima de 95%, exceto em servidor de LLM | 10 minutos |
| Quente | acima de 85 °C, ou o limite da sua placa | 5 minutos |
| Erro XID | diferente de zero | na hora |
| Sem métricas | `absent(...)` | 10 minutos |

O último é o mais esquecido. Ele teria avisado sobre a troca de nomes da versão 4.9.

## No seu cluster

Com o Prometheus Operator já instalado:

```bash
helm repo add gpu-helm-charts https://nvidia.github.io/dcgm-exporter/helm-charts
helm repo update
helm install dcgm-exporter gpu-helm-charts/dcgm-exporter \
  --namespace gpu-monitoring --create-namespace \
  --set serviceMonitor.honorLabels=true
```

Se você usa o NVIDIA GPU Operator, ele já instala o exporter. Não instale outro.

O `honorLabels=true` importa para o alerta de placa parada. Sem ele, o Prometheus troca o rótulo `pod` pelo nome do pod do próprio exporter, e o do seu treino vira `exported_pod`. O alerta passa a acusar a pessoa errada.

Depois confira, na ordem:

1. O exporter responde? `kubectl -n gpu-monitoring port-forward ds/dcgm-exporter 9400` e, em outro terminal, `curl localhost:9400/metrics`.
2. O Prometheus encontrou o alvo? Veja em **Status > Target health**. Se não aparecer, a causa mais comum no kube-prometheus-stack é ele só aceitar ServiceMonitor com o rótulo da própria instalação.
3. O rótulo `pod` traz o nome do seu job? Se vier vazio, o exporter não está associando a GPU ao pod.

No Grafana, a NVIDIA mantém o [painel 12239](https://grafana.com/grafana/dashboards/12239). Se ele abrir vazio, compare os nomes das métricas do painel com os do seu exporter.

No AKS, a Microsoft documenta [como coletar com o Prometheus gerenciado](https://learn.microsoft.com/azure/aks/monitor-gpu-metrics).

## Limites deste laboratório

O exporter simulado inventa os valores. Ele serve para testar painel, consulta e alerta, e não diz nada sobre desempenho. Os comandos do Helm não foram executados em um cluster com GPU, então valide primeiro em um ambiente de teste.

Para apagar tudo, rode `docker compose down`.

Para saber o que medir além da placa, como latência e fila, veja [monitoramento e observabilidade para IA](/monitoramento-e-observabilidade-para-ai/). Se o painel mostra memória livre e o servidor cai mesmo assim, faça o [laboratório de CUDA out of memory](/incidente-04-cuda-out-of-memory/).

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
