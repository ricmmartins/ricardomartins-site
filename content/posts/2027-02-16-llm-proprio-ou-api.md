---
slug: "llm-proprio-ou-api"
title: "LLM próprio ou API: quando vale a pena ter sua GPU"
description: "Calcule a partir de quantas requisições por mês uma GPU própria empata com uma API de LLM, e veja o que muda para quem precisa processar dados no Brasil."
date: 2027-02-16T08:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - ai
  - infraestrutura
  - gpu
  - azure
  - azure-openai
  - custos
  - llm
---

Comece pela API. Uma GPU própria só empata em custo com volume alto e constante, e quase nenhum projeto começa assim. Os motivos que costumam justificar um LLM próprio são outros: onde o dado é processado, controle sobre a versão do modelo e operação sem internet.

A conta de custo é rápida, então faça antes de discutir.

## Calculadora de empate

<div id="calc-empate" style="border:1px solid var(--border);border-radius:12px;padding:16px;margin:16px 0">
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px">
<label>Preço da VM (US$ por hora)<br><input id="ce-v" type="number" min="0" step="any" value="3.673" inputmode="decimal" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
<label>Quantidade de VMs<br><input id="ce-n" type="number" min="1" value="1" inputmode="numeric" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
<label>Tokens de entrada por requisição<br><input id="ce-ti" type="number" min="0" value="1500" inputmode="numeric" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
<label>Tokens de saída por requisição<br><input id="ce-to" type="number" min="0" value="300" inputmode="numeric" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
<label>API: US$ por milhão de tokens de entrada<br><input id="ce-pi" type="number" min="0" step="any" value="0.10" inputmode="decimal" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
<label>API: US$ por milhão de tokens de saída<br><input id="ce-po" type="number" min="0" step="any" value="0.50" inputmode="decimal" style="width:100%;padding:8px;border:1px solid var(--border);border-radius:8px;background:var(--entry);color:var(--primary)"></label>
</div>
<p id="ce-r" aria-live="polite" style="margin:16px 0 0"></p>
</div>
<script>
(function(){var g=function(i){return document.getElementById(i)},ids=['ce-v','ce-n','ce-ti','ce-to','ce-pi','ce-po'];
function f(n,d){return n.toLocaleString('pt-BR',{minimumFractionDigits:d,maximumFractionDigits:d})}
function calc(){var x=ids.map(function(i){return parseFloat(g(i).value)}),h=730;
var vm=x[0]*x[1]*h,req=(x[2]*x[4]+x[3]*x[5])/1e6;
if(!(vm>0&&req>0)){g('ce-r').textContent='Preencha todos os campos com valores maiores que zero.';return}
var n=vm/req,s=n/(h*3600);
g('ce-r').innerHTML='GPU ligada o mês todo: <b>US$ '+f(vm,0)+'</b><br>Mil requisições na API: <b>US$ '+f(req*1000,2)+'</b><br>Empate: <b>'+f(n,0)+' requisições por mês</b>, ou '+f(s,1)+' por segundo, dia e noite<br>Para isso, a GPU teria que gerar <b>'+f(s*x[3],0)+' tokens por segundo</b> em média'}
ids.forEach(function(i){g(i).addEventListener('input',calc)});calc()})();
</script>

Os valores iniciais são de 30 de dezembro de 2026, em dólar e sem impostos:

- **VM:** `Standard_NC24ads_A100_v4`, com uma A100 de 80 GB, Linux, pagamento por uso, na região East US.
- **API:** GPT-6 Luna no Microsoft Foundry, implantação Global Standard, contexto curto, [preço divulgado no anúncio](https://azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/).

Com esses números, a VM custa cerca de US$ 2.681 por mês e o empate fica perto de 9 milhões de requisições. São 3,4 por segundo sem parar, incluindo domingo de madrugada.

Em Brazil South, a mesma VM aparecia por US$ 7,346 a hora, o dobro. O empate dobra junto, para quase 18 milhões de requisições. Confira os preços do dia na [calculadora do Azure](https://azure.microsoft.com/pricing/calculator/) antes de levar isso para uma reunião.

## O que a calculadora não conta

A favor da API:

- **Redundância.** Uma VM só para quando ela reinicia. Com duas, o empate dobra.
- **Ociosidade.** Uso em horário comercial é cerca de um quarto das horas do mês. A GPU ligada cobra as outras.
- **Gente.** Driver, atualização, capacidade e plantão passam a ser do seu time.
- **Qualidade.** O modelo que cabe na sua GPU pode errar mais nas suas perguntas. Meça com [LLM evals](/llm-evals-como-medir-se-seu-modelo-presta/) antes de comparar preço.

A favor da GPU própria:

- **Desconto.** Reserva de um ou três anos, ou Spot para o que pode parar, reduz o preço da hora.
- **API cara.** Se só um modelo mais caro resolve o seu caso, o empate cai na mesma proporção. Com uma API 20 vezes mais cara, os 9 milhões viram 450 mil requisições.
- **GPU já paga.** Se a placa existe e sobra, o custo adicional é pequeno.

Preencha a calculadora com o seu caso e compare os tokens por segundo do resultado com um teste de carga na GPU. Se a placa não gera aquilo, ela não empata em nenhum volume.

## O dado precisa ficar no Brasil?

Essa pergunta decide mais projetos do que o custo, e "a minha região é Brazil South" não responde.

No Microsoft Foundry, o tipo de implantação define onde o prompt é processado. Segundo a [documentação](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types), o dado armazenado fica na geografia que você escolheu, mas o processamento varia:

| Tipo | Onde o prompt pode ser processado |
|---|---|
| Global | Em qualquer região do Azure onde o modelo existe |
| Data Zone | Dentro da zona: Estados Unidos, União Europeia ou Ásia-Pacífico |
| Regional | Na região da implantação |

Não há Data Zone para o Brasil. Para processar aqui, sobra o regional, e a [tabela por região](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability), consultada em 30 de dezembro de 2026, mostrava pouca coisa em Brazil South para os modelos da OpenAI:

- **Regional com pagamento por token:** só um modelo de embeddings, o `text-embedding-ada-002`. Nenhum modelo de chat.
- **Regional com capacidade reservada (PTU):** GPT-4.1, GPT-4.1 mini, GPT-4o e GPT-4o mini. Todos têm [aposentadoria marcada](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule) até 14 de abril de 2027.

Essa tabela muda com frequência, então consulte de novo no dia da decisão.

Isso não quer dizer que a LGPD proíbe a API. A lei permite transferência internacional nas hipóteses do artigo 33, e a [Resolução 19/2024 da ANPD](https://www.in.gov.br/en/web/dou/-/resolucao-cd/anpd-n-19-de-23-de-agosto-de-2024-580095396) trata dos mecanismos, como as cláusulas-padrão contratuais. Pergunte ao jurídico se o seu caso exige processamento no país ou se exige um contrato adequado. São respostas com custos muito diferentes.

Se a exigência for mesmo processar no Brasil, um modelo aberto em uma GPU em Brazil South, ou no seu datacenter, entra na lista por esse motivo, mesmo custando mais.

Outra dúvida comum: nos modelos vendidos pelo Azure, prompts e respostas [não são usados para treinar os modelos base](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy). Pode haver retenção para monitoramento de abuso, e os detalhes estão na mesma página.

## O modelo pode sair do ar

Na API, o modelo tem data para acabar. No Foundry, um modelo em disponibilidade geral fica no ar por [pelo menos 6 ou 12 meses](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirements), conforme a família, com aviso mínimo de 60 dias. Depois da data, a chamada volta com `410 Gone`. Reserve tempo no ano para testar o substituto.

Com pesos próprios, ninguém desliga o modelo. Você continua responsável por corrigir falhas de segurança no servidor de inferência, e ele também muda entre versões.

## Como eu decidiria

| Situação | Começaria por |
|---|---|
| Produto novo, volume desconhecido | API |
| Uso irregular ou só em horário comercial | API |
| Volume alto na API, com latência previsível | PTU, antes de pensar em GPU |
| Processamento obrigatório no Brasil | Regional, se houver modelo que sirva. Senão, próprio |
| Ambiente sem internet | Próprio |
| Tarefa simples e repetitiva, milhões de vezes por dia | Teste um modelo pequeno próprio contra a API |

Também dá para usar os dois. O modelo próprio cuida do dado sensível ou da tarefa repetitiva, e a API fica com o resto. Se a aplicação já usa o formato da OpenAI, a diferença entre eles é endereço, chave e nome do modelo.

Para os próximos passos: na API, leia [Azure OpenAI em produção](/azure-openai-em-producao-tokens-throughput-e-alta-disponibilidade/). No modelo próprio, comece pela [conta de VRAM](/quanta-vram-para-rodar-llm/) e por [Ollama ou vLLM](/ollama-ou-vllm/).

*Os preços de VM foram consultados em comparadores públicos, e não em uma cotação. Este post faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*
