---
slug: "quanta-vram-para-rodar-llm"
title: "Quanta VRAM para rodar um LLM? Calculadora e tabela"
description: "Calcule quanta VRAM um LLM precisa: pesos em FP16, 8 e 4 bits, mais o KV cache por contexto e usuários. Com calculadora, tabela de 7B a 70B e VMs do Azure."
date: 2027-01-02T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - nvidia
  - vllm
  - llm
  - azure
---

Para os pesos, conte 2 GB por bilhão de parâmetros em FP16, 1 GB em 8 bits e 0,5 GB em 4 bits. Um modelo de 8B em FP16 ocupa 16 GB antes de responder a primeira pergunta. Depois some o KV cache, que cresce com o contexto e com o número de usuários ao mesmo tempo.

A segunda parte é a que costuma faltar na conta. O modelo carrega, o teste com uma pessoa passa, e a memória acaba quando chegam dez.

## Calculadora

<div id="calc-vram" style="border:1px solid var(--border);border-radius:12px;padding:16px;margin:16px 0">
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px">
<label>Modelo<br><select id="cv-m" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"><option value="8,32,8,128">Llama 3.1 8B</option><option value="70,80,8,128">Llama 3.1 70B</option></select></label>
<label>Precisão dos pesos<br><select id="cv-p" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"><option value="2">FP16 / BF16</option><option value="1">8 bits</option><option value="0.5">4 bits</option></select></label>
<label>Tokens por requisição<br><input id="cv-t" type="number" min="1" max="131072" value="8192" inputmode="numeric" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
<label>Requisições simultâneas<br><input id="cv-u" type="number" min="1" max="10000" value="10" inputmode="numeric" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
</div>
<p id="cv-r" aria-live="polite" style="margin:16px 0 0"></p>
</div>
<script>
(function(){var g=function(i){return document.getElementById(i)};
function f(n){return n.toLocaleString('pt-BR',{maximumFractionDigits:1})}
function calc(){var m=g('cv-m').value.split(',').map(Number),t=+g('cv-t').value,u=+g('cv-u').value;
if(!(t>=1&&u>=1)){g('cv-r').textContent='Preencha tokens e requisições com valores maiores que zero.';return}
var w=m[0]*+g('cv-p').value,k=2*m[1]*m[2]*m[3]*2*t*u/1e9,tot=(w+k)*1.1;
g('cv-r').innerHTML='Pesos: <b>'+f(w)+' GB</b><br>KV cache: <b>'+f(k)+' GB</b><br>Total com 10% de folga: <b>'+f(tot)+' GB</b>'}
['cv-m','cv-p','cv-t','cv-u'].forEach(function(i){g(i).addEventListener('input',calc)});calc()})();
</script>

A calculadora considera KV cache em FP16 e todas as requisições usando o contexto inteiro. É o pior caso, e é por ele que eu dimensionaria.

## Tabela rápida: só os pesos

| Modelo | FP16 | 8 bits | 4 bits |
|---|---|---|---|
| 7B | 14 GB | 7 GB | 3,5 GB |
| 8B | 16 GB | 8 GB | 4 GB |
| 14B | 28 GB | 14 GB | 7 GB |
| 32B | 64 GB | 32 GB | 16 GB |
| 70B | 140 GB | 70 GB | 35 GB |

Na prática, um arquivo de 4 bits fica um pouco maior que isso, porque parte das camadas e os metadados da quantização usam mais bits. Olhe o tamanho real do modelo que você vai baixar.

## Como calcular o KV cache

Para gerar o próximo token, o modelo consulta os anteriores. O KV cache guarda esse estado na GPU para não recalcular tudo. O tamanho por token é:

```
2 × camadas × cabeças KV × dimensão da cabeça × bytes por valor
```

O 2 é porque são duas matrizes, chave e valor. Os outros números estão no `config.json` do modelo. Para o Llama 3.1 8B em FP16:

```
2 × 32 × 8 × 128 × 2 = 131.072 bytes, ou 128 KiB por token
```

O efeito aparece quando você multiplica:

| Contexto por requisição | Llama 3.1 8B | Llama 3.1 70B |
|---|---|---|
| 8 mil tokens (8.192) | 1 GiB | 2,5 GiB |
| 32 mil tokens (32.768) | 4 GiB | 10 GiB |
| 128 mil tokens (131.072) | 16 GiB | 40 GiB |

Uma única conversa de 128 mil tokens no 8B ocupa tanto quanto o próprio modelo em FP16.

Se o `config.json` tiver `num_key_value_heads`, use esse campo, e não `num_attention_heads`. Vários modelos compartilham chaves e valores entre cabeças para economizar memória. No Llama 3.1 8B são 8 em vez de 32, e trocar um pelo outro multiplica a conta por quatro.

## Qual VM do Azure comporta

| VM | GPU | Memória da GPU |
|---|---|---|
| `Standard_NC4as_T4_v3` | T4 | 16 GB |
| `Standard_NV36ads_A10_v5` | A10 | 24 GB |
| `Standard_NC24ads_A100_v4` | A100 | 80 GB |
| `Standard_NC40ads_H100_v5` | H100 NVL | 94 GB |

Alguns encaixes, contando os pesos e sobrando algo para o contexto:

- **8B em FP16:** não cabe bem na T4, porque os pesos sozinhos já pedem 16 GB. Na A10 cabe, com pouca concorrência.
- **8B em 4 bits:** cabe na T4 com espaço para o KV cache.
- **70B em 4 bits:** cabe em uma A100 ou H100.
- **70B em FP16:** precisa de mais de uma GPU.

A própria [página da série NC A100 v4](https://learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series) avisa que a capacidade nova está indo para a NC H100 v5. Confira disponibilidade e quota na sua região antes de fechar o desenho.

## Caber não quer dizer atender

Memória define se o modelo roda. Quantos usuários ele atende com latência aceitável depende também da banda de memória da GPU, do tamanho dos prompts e do servidor de inferência. Faça a conta para escolher a placa e depois rode um teste de carga para decidir quantas.

Se a conta não fechar, tente nesta ordem:

1. Limitar o contexto máximo ao que a aplicação usa de verdade.
2. Quantizar os pesos e medir a qualidade com os seus casos.
3. Usar um modelo menor.
4. Dividir entre GPUs.

O primeiro item é de graça e costuma ser esquecido. Se a sua aplicação usa 6 mil tokens, não há motivo para reservar 128 mil.

## E para treinar?

É outra conta, bem maior. O mesmo modelo de 7B que ocupa 14 GB para responder passa de 84 GB para treinar por completo com AdamW. Está detalhado em [CUDA out of memory: como resolver](/cuda-out-of-memory-como-resolver/).

*Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
