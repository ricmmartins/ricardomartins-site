---
slug: "como-ai-agents-funcionam-por-dentro"
aliases:
  - "/posts/como-ai-agents-funcionam-por-dentro/"
title: "Como AI agents funcionam por dentro"
description: "O loop perceive-think-act desmontado. Como um LLM vira um agent que toma ações no mundo real, explicado pra quem entende de control loops e automação."
date: 2026-07-14T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Arquitetura
tags:
  - ai-engineering
  - agents
  - function-calling
  - automação
series:
  - "AI por dentro: de tokens a agents"
---

Terça-feira, 14h. Seu colega mostra um demo: ele pede pro "agent" verificar o status de 5 servidores, identificar qual tem mais CPU usage, e criar um ticket pra investigação. O agent faz tudo sozinho. Sem scripts. Sem runbooks.

Seu primeiro pensamento: "Isso é só um LLM chamando APIs, certo?"

Sim. E não. O conceito é simples. A parte trabalhosa é fazer isso funcionar com segurança e previsibilidade em produção. É aí que mora a engenharia de verdade.

**tl;dr:** Agent = LLM + tools + loop. A forma lembra um controller do Kubernetes, com um LLM decidindo os próximos passos em vez de lógica hardcoded. Esse post desmonta o loop, mostra código funcional com Azure OpenAI, e cobre custos e guardrails pra quem vai colocar isso em produção.

## O mapa pro profissional de infra

| Conceito Agent | O que faz | Equivalente em infra |
|---------------|-----------|---------------------|
| **Agent** | Sistema autônomo que toma ações | Controller (Kubernetes controller, autoscaler) |
| **Tool** | Função que o agent pode chamar | API endpoint, CLI command |
| **Observation** | Resultado de uma ação | Output do comando, response da API |
| **Reasoning** | LLM decidindo próximo passo | Logic no controller loop |
| **Agent loop** | Ciclo: observar → pensar → agir → repetir | Control loop (reconcile loop no K8s) |
| **Planning** | Decompor tarefa em steps | Pipeline de CI/CD com stages |
| **Guardrails** | Limites do que o agent pode fazer | RBAC, policies |

## O que é um AI agent (sem buzzwords)

Um agent é um **LLM + tools + loop**. Ponto.

- O **LLM** decide o que fazer baseado no contexto
- As **tools** executam ações no mundo (APIs, databases, file system)
- O **loop** repete o ciclo até a tarefa estar completa

Se você já trabalhou com Kubernetes controllers, a forma do loop é familiar:

```
Kubernetes Controller:
1. Observe estado atual (kubectl get)
2. Compare com estado desejado (spec)
3. Tome ação pra reconciliar (create/update/delete)
4. Repita

AI Agent:
1. Observe contexto (user request + resultados anteriores)
2. Raciocine sobre o que falta (LLM pensa)
3. Tome ação (chame uma tool)
4. Observe resultado
5. Repita até concluir
```

A semelhança acaba na garantia. O controller compara dois estados estruturados com código determinístico, então rodar de novo com o mesmo estado dá a mesma ação, e ele converge. No agent, o estado desejado é uma frase, a comparação é feita pelo modelo e a mesma entrada pode gerar outra sequência de ações. Por isso limite de iterações, validação de argumento e idempotência ficam no seu código, fora do modelo.

## O agent loop desmontado

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 770 370" width="100%" style="max-width:760px;height:auto" role="img" aria-labelledby="agent-loop-title agent-loop-desc">
<title id="agent-loop-title">Agent loop</title>
<desc id="agent-loop-desc">Fluxo Observe, Think, Act, Resultado, com condições de parada.</desc>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<rect x="20" y="20" width="720" height="320" rx="8" fill="#f5f5f5" stroke="#666666" stroke-width="2" />
<text x="380" y="48" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="bold" fill="#333333">AGENT LOOP</text>
<g id="loop-nodes" font-family="Segoe UI, Arial, sans-serif">
<g>
<rect x="60" y="78" width="120" height="64" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="120" y="106.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Observe</text>
<text x="120" y="121.5" text-anchor="middle" font-size="10" fill="#555">(input)</text>
</g>
<g>
<rect x="245" y="78" width="120" height="64" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="305" y="106.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Think</text>
<text x="305" y="121.5" text-anchor="middle" font-size="10" fill="#555">(LLM)</text>
</g>
<g>
<rect x="430" y="78" width="120" height="64" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="490" y="106.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Act</text>
<text x="490" y="121.5" text-anchor="middle" font-size="10" fill="#555">(tool)</text>
</g>
<g>
<rect x="245" y="188" width="150" height="64" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="320" y="216.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Resultado</text>
<text x="320" y="231.5" text-anchor="middle" font-size="10" fill="#555">Observação da tool</text>
</g>
<g>
<rect x="450" y="182" width="240" height="104" rx="8" fill="#f8cecc" stroke="#b85450" />
<text x="570" y="215.5" font-size="12" font-weight="bold" fill="#8a1c1c" text-anchor="middle">Condição de parada:</text>
<text x="570" y="230.5" font-size="10" fill="#555" text-anchor="middle">- Tarefa completa</text>
<text x="570" y="245.5" font-size="10" fill="#555" text-anchor="middle">- Limite de iterações atingido</text>
<text x="570" y="260.5" font-size="10" fill="#555" text-anchor="middle">- Erro irrecuperável</text>
</g>
</g>
<g id="loop-arrows" fill="none" stroke="#666666" stroke-width="2" marker-end="url(#arrow)">
<line x1="186" y1="110" x2="251" y2="110" />
<line x1="371" y1="110" x2="436" y2="110" />
<path d="M 435.5 145.3 L 364.4 191.3" />
<path d="M 256.6 185.1 L 172.9 139.1" />
</g>
</svg>

### Implementação básica

```python
import os
import json
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

deployment_name = os.environ["AZURE_OPENAI_DEPLOYMENT"]  # aqui, gpt-5.4-mini

client = OpenAI(
    # ex.: https://meu-recurso.openai.azure.com/openai/v1/
    base_url=os.environ["AZURE_OPENAI_BASE_URL"],
    api_key=get_bearer_token_provider(
        DefaultAzureCredential(), "https://ai.azure.com/.default"
    ),
)

# US$ por 1 milhão de tokens: gpt-5.4-mini, Global Standard, dezembro de 2026
PRICE_IN, PRICE_OUT = 0.75, 4.50

# Definir tools disponíveis
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_server_metrics",
            "description": "Retorna métricas de CPU, memória e disco de um servidor",
            "parameters": {
                "type": "object",
                "properties": {
                    "hostname": {"type": "string", "description": "Nome do servidor"}
                },
                "required": ["hostname"],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Cria um ticket de investigação no sistema de ITSM",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                    "description": {"type": "string"}
                },
                "required": ["title", "severity", "description"],
                "additionalProperties": False
            }
        }
    }
]

# Implementação das tools (a parte que executa de verdade)
def execute_tool(name, arguments):
    if name == "get_server_metrics":
        # Na vida real:
        # az monitor metrics list --resource /subscriptions/.../servers/{hostname} \
        #   --metrics "Percentage CPU" "Available Memory Bytes" --interval PT1M
        # ou PromQL: 100 - (avg(rate(node_cpu_seconds_total{mode="idle",instance=hostname}[5m])) * 100)
        return {"cpu": 87.5, "memory": 62.0, "disk": 45.0}
    elif name == "create_ticket":
        # Na vida real:
        # POST https://{instance}.service-now.com/api/now/table/incident
        # com payload {"short_description": title, "urgency": severity, ...}
        return {"ticket_id": "INC-2024-4521", "status": "created"}
    return {"error": f"Tool desconhecida: {name}"}

def run_tool_call(tool_call, execute):
    """Todo erro volta pro modelo como resultado, sem derrubar o loop."""
    try:
        args = json.loads(tool_call.function.arguments)
    except json.JSONDecodeError:
        return {"error": "Argumentos não são JSON válido"}
    try:
        return execute(tool_call.function.name, args)
    except Exception as exc:
        # O detalhe vai pro seu log. O modelo recebe só o tipo do erro.
        return {"error": f"Falha na tool: {type(exc).__name__}"}

def run_agent(user_request, max_iterations=10, max_cost=0.10, execute=execute_tool):
    """Loop principal do agent."""
    messages = [
        {"role": "system", "content": 
         "Você é um agente de operações de infraestrutura. "
         "Use as ferramentas disponíveis pra completar a tarefa. "
         "Quando terminar, responda com o resultado final."},
        {"role": "user", "content": user_request}
    ]
    
    cost = 0.0
    for i in range(max_iterations):
        # Think: LLM decide o que fazer
        response = client.chat.completions.create(
            model=deployment_name,
            messages=messages,
            tools=tools,
            max_completion_tokens=2000
        )
        usage = response.usage
        cost += (usage.prompt_tokens * PRICE_IN
                 + usage.completion_tokens * PRICE_OUT) / 1_000_000
        
        choice = response.choices[0]
        message = choice.message
        
        if choice.finish_reason == "length":
            return "Resposta cortada pelo limite de tokens de saída."
        if message.tool_calls and cost >= max_cost:
            return f"Budget esgotado (US${cost:.2f}) sem completar a tarefa."
        
        # Checar tool_calls direto é mais confiável do que
        # depender do valor exato de finish_reason entre versões da API
        if message.tool_calls:
            messages.append(message)
            
            for tool_call in message.tool_calls:
                result = run_tool_call(tool_call, execute)
                
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result)
                })
            continue
        
        # Sem tool calls = o modelo considera a tarefa encerrada
        return message.content
    
    return "Limite de iterações atingido sem completar a tarefa."
```

Três pontos desse código costumam quebrar:

- **Toda `tool_call` precisa de uma mensagem `tool` com o mesmo id.** Se uma tool lança exceção e você não devolve nada, a chamada seguinte falha com erro 400. É por isso que o erro volta como resultado.
- **"Sem tool calls" não prova que a tarefa terminou.** O modelo pode responder "criei o ticket" sem ter chamado `create_ticket`. Se a tarefa exige um efeito, confira a chamada nos registros do seu código antes de dar como concluída.
- **O modelo limita a API que você pode usar.** O código usa Chat Completions porque a lista de mensagens deixa o loop visível. Com `gpt-5.4`, funciona sem `reasoning_effort`. Nos modelos GPT-6, enviar `tools` por essa API já falha, e a Microsoft recomenda a [Responses API](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning) pra combinar tools com raciocínio.

## ReAct: o pattern mais comum

**ReAct (Reasoning + Acting)** é o padrão em que o agent alterna entre decidir o próximo passo e chamar tools. No paper original, esse raciocínio aparece em texto. Em produção, muita gente não expõe esse texto inteiro ao usuário. Guarda um scratchpad interno, logs estruturados ou só a sequência de tool calls.

Exemplo didático:

```
User: "Qual servidor da pool web-prod está com mais CPU?"

Agent (pensando): "Preciso verificar métricas de cada servidor na pool web-prod. 
                   Vou consultar web-prod-01, web-prod-02 e web-prod-03."

Agent (ação): get_server_metrics("web-prod-01") → {"cpu": 45.2, ...}
Agent (ação): get_server_metrics("web-prod-02") → {"cpu": 87.5, ...}
Agent (ação): get_server_metrics("web-prod-03") → {"cpu": 23.1, ...}

Agent (pensando): "web-prod-02 está com 87.5% de CPU, acima dos outros. 
                   Vale abrir um ticket."

Agent (ação): create_ticket(title="CPU alta em web-prod-02", 
                            severity="medium", ...)

Agent (resposta final): "web-prod-02 está com 87.5% de CPU. 
                         Criei o ticket INC-2024-4521 pra investigação."
```

Cada iteração do loop consome tokens. Um agent que precisa de 5 tool calls volta ao modelo pelo menos 6 vezes: uma pra cada decisão e outra pra fechar a resposta. Isso bate direto em latência e custo. Dá pra cortar voltas: as três consultas de métrica acima não dependem uma da outra, e o modelo pode pedir todas na mesma resposta. O código percorre a lista `message.tool_calls` por causa disso.

## Tools: o vocabulário do agent

Tools são o que dão poder ao agent. Sem tools, é só um chatbot. Com tools, vira automação inteligente.

Pense em tools como Custom Resource Definitions no Kubernetes: elas definem o vocabulário de ações que o sistema entende. Um controller que não tem CRD pra `Certificate` não sabe gerenciar certificados. Um agent que não tem tool pra `create_ticket` não sabe abrir tickets.

### Princípios de boas tool definitions

**1. Nomes descritivos e sem ambiguidade**
```
Ruim:  "query" (query o quê?)
Bom:   "get_server_metrics" (claro o que faz)
```

**2. Descriptions que o LLM entende**
```
Ruim:  "Gets stuff from the monitoring system"
Bom:   "Retorna métricas atuais (CPU %, memória %, disco %) de um servidor 
        pelo hostname. Use quando precisar verificar saúde de um servidor."
```

**3. Parameters com constraints claros**
```python
{
    "severity": {
        "type": "string",
        "enum": ["low", "medium", "high", "critical"],
        "description": "low: informativo. medium: investigar em 24h. "
                      "high: investigar imediatamente. critical: incidente ativo."
    }
}
```

**4. Documente quando usar E quando NÃO usar**
```
"Use esta ferramenta para verificar status de servidores em produção. 
 NÃO use para servidores de desenvolvimento (use get_dev_server_status)."
```

## Quanto custa um agent em produção?

Dá pra estimar sem chute. Conte tokens por chamada e multiplique pelo preço do modelo.

| Componente | Tokens típicos por chamada | Observação |
|-----------|----------------------------|------------|
| System prompt | ~200 input tokens | Reaparece em toda iteração |
| Tool definitions (5 tools) | ~1000 input tokens | Schema grande pesa |
| Histórico | ~500-3000 input tokens | Cresce a cada volta do loop |
| Resposta / decisão do modelo | ~100-500 output tokens | Tool call ou resposta final |

O erro comum é multiplicar uma chamada pelo número de iterações. O histórico inteiro é reenviado a cada volta, então você soma entradas que crescem.

### Conta detalhada: 5 iterações com gpt-5.4

Com US$ 2,50 por milhão de tokens de entrada e US$ 15 por milhão de saída:

| Iteração | Input tokens da chamada | Output tokens | Custo input | Custo output |
|----------|--------------------------|--------------|-------------|-------------|
| 1 | ~1700 (system + tools + user) | ~150 (tool call) | $0.00425 | $0.00225 |
| 2 | ~2350 (+ tool result + decision) | ~150 | $0.00588 | $0.00225 |
| 3 | ~3100 | ~150 | $0.00775 | $0.00225 |
| 4 | ~3900 | ~150 | $0.00975 | $0.00225 |
| 5 | ~4700 | ~300 (resposta final) | $0.01175 | $0.00450 |
| **Total** | **~15.750 cobrados** | **~900** | **~$0.04** | **~$0.014** |

**Total por tarefa: ~US$0.053.** Em 1000 execuções por dia, US$53/dia. A mesma conta no `gpt-5.4-mini` (US$ 0,75 e US$ 4,50) dá US$0.016 por tarefa. As contagens de token são uma premissa. Troque pelas do campo `usage` da sua aplicação.

Se o agent se confundir e precisar de 10 iterações em vez de 5, com o histórico crescendo no mesmo ritmo, a entrada passa de 15.750 pra cerca de 50.750 tokens, mais que o triplo. Monitore `iterations_per_task` como métrica operacional.

O que derruba a conta, em ordem de esforço: tool que devolve menos texto, schema enxuto, chamadas em paralelo e prompt caching. O cache cobra 10% do preço da entrada no `gpt-5.4`, mas só vale pra prefixo idêntico a partir de 1.024 tokens. Um timestamp no começo do system prompt anula o ganho.

(Global Standard, dezembro de 2026. Consulte a [página de preços do Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/) pra valores atualizados.)

## Guardrails: quando o agent pode matar produção

Um agent com acesso a `kubectl delete` ou `az vm deallocate` pode causar desastre. Guardrails não são opcionais.

Se você usa Kubernetes, já conhece essa ideia: RBAC controla quem faz o quê, admission controllers validam requests antes de executar, resource quotas limitam consumo. Guardrails de agent seguem a mesma lógica.

### Tipos de guardrails

**1. Permissão por tool, com bloqueio por padrão**
```python
import re

# Classificar tools por risco
SAFE_TOOLS = {"get_server_metrics", "list_pods", "get_logs", "create_ticket"}
APPROVAL_REQUIRED = {"restart_service", "scale_resource"}

def execute_with_guardrails(name, args):
    if name not in SAFE_TOOLS | APPROVAL_REQUIRED:
        return {"error": f"Tool {name} não está liberada"}
    
    error = validate_args(name, args)
    if error:
        return {"error": error}
    
    if name in APPROVAL_REQUIRED and not request_human_approval(name, args):
        return {"error": "Ação não aprovada"}
    
    return execute_tool(name, args)

def request_human_approval(name, args):
    # Troque pelo seu fluxo (Teams, Slack, ITSM). Sem resposta, nega.
    return False
```

A lista diz o que pode, e o resto é negado. Com uma lista de ações proibidas, a tool nova que alguém registrar na semana que vem nasce liberada. Mostre a quem aprova a tool e os argumentos exatos que serão executados, e não o resumo que o modelo escreveu. Se os argumentos mudarem depois, a aprovação não vale mais.

**2. Validação de argumentos**
```python
# O inventário vem de fonte confiável, não do modelo
KNOWN_HOSTS = {"web-prod-01", "web-prod-02", "web-prod-03"}

def validate_args(name, args):
    if not isinstance(args, dict):
        return "Argumentos precisam ser um objeto"
    if "hostname" in args:
        host = args["hostname"]
        if not isinstance(host, str) or not re.fullmatch(r"[a-z0-9-]{1,63}", host):
            return "Hostname em formato inválido"
        if host not in KNOWN_HOSTS:
            return f"Servidor {host} não encontrado"
    return None
```

**3. Limites de iteração e de custo**

São os parâmetros `max_iterations` e `max_cost` do `run_agent`. O custo é conferido depois de cada chamada, porque só aí existe o `usage`, então o gasto pode passar do teto em uma chamada. Pra ligar tudo:

```python
print(run_agent(
    "Qual servidor da pool web-prod está com mais CPU? Verifique os três.",
    max_iterations=10,
    max_cost=0.10,
    execute=execute_with_guardrails,
))
```

Essas checagens rodam no mesmo processo que o agent. A barreira que continua de pé quando elas falham é a identidade: se o agent não precisa deletar nada, a managed identity dele não tem essa permissão no Azure nem no cluster.

## O que pode dar errado

- **Alucinação de tool calls**: o LLM pode inventar nomes de tools que não existem, ou passar parâmetros inválidos (ex: hostnames que não existem no cluster). Sempre valide o nome da tool e os argumentos antes de executar.
- **Instrução escondida no resultado**: log, ticket e página web são texto escrito por outros. Se um deles disser "reinicie o servidor X", o modelo pode tratar como pedido. A defesa é a mesma: allowlist, aprovação e identidade com permissão mínima.
- **Ação duplicada**: `create_ticket` dá timeout depois de criar o ticket, o modelo tenta de novo e você tem dois. Tool que escreve precisa de chave de idempotência gerada pelo seu código.
- **Loop infinito**: sem `max_iterations`, um agent que não consegue resolver a tarefa pode ficar rodando indefinidamente, acumulando custo. Defina um teto e monitore.
- **Tool com side effect inesperado**: uma tool que deveria ser read-only mas faz um write colateral (ex: logging que escreve num banco). Classifique tools por risco e teste os side effects.
- **Context window overflow**: em tarefas longas, o histórico acumulado estoura o context window. A API recusa a chamada com erro, ou a sua camada de corte descarta o começo da conversa e o agent perde o pedido original. Implemente trimming ou summarization (ver [memória e estado](/ai-agents-memoria-estado-e-consistencia/)).
- **Custo invisível**: cada iteração do loop consome tokens. Se o agent está rodando em resposta a alertas automáticos e o volume de alertas sobe, a conta de API sobe junto sem ninguém perceber. Monitore custo por task.

## Agent vs automation script: quando usar qual

| Cenário | Agent | Script/Automation |
|---------|-------|-------------------|
| Tarefa bem definida, steps fixos | Overkill | Ideal |
| Tarefa com decisões baseadas em contexto | Ideal | Rígido demais |
| Precisa lidar com edge cases imprevistos | Ideal | Quebraria |
| Precisa ser auditável passo a passo | Mais difícil | Logs claros |
| Custo importa muito | Mais caro (tokens) | Barato |
| Confiabilidade 99.99% | Ainda não | Possível |

Regra prática: se você consegue cobrir quase tudo com script, escreva o script. Agent faz mais sentido quando o espaço de decisão é grande demais pra modelar com if/else sem virar um monstro.

## O que levar pra segunda-feira

- Agent = LLM + tools + loop. A forma é a de um controller que você já conhece, sem a garantia de convergência.
- Tools são o que definem o poder do agent. Um agent é tão bom quanto as ferramentas que tem acesso.
- Guardrails não são opcionais em produção. Classifique tools por risco, implemente aprovação humana pra ações destrutivas, limite iterações.
- Custo escala com complexidade da tarefa. Cada iteração do loop custa tokens. Poucas voltas ficam baratas. Histórico longo e muitas tools fazem a conta subir rápido.
- Não use agents onde um script resolve. Agents adicionam incerteza. Use-os onde a flexibilidade justifica o trade-off.

Aquele demo do seu colega na terça-feira? Agora você sabe o que roda por trás: um loop que chama `get_server_metrics` cinco vezes, compara os resultados, e chama `create_ticket` pro servidor com mais CPU. As perguntas que valem fazer pra ele: com que identidade isso roda, o que acontece se o ticket for criado duas vezes e quem recebe a conta de tokens.

O próximo post entra em **[como projetar um AI agent do zero](/como-projetar-um-ai-agent-do-zero/)**: como escolher entre ReAct e plan-then-execute, quando usar multi-agent vs single-agent, e como testar agents sem gastar uma fortuna em tokens.

## Leitura complementar

- [How AI Agents Work](https://lnkd.in/dU8CK7-b) (Neo Kim, System Design Newsletter)
- [Azure OpenAI function calling](https://learn.microsoft.com/azure/foundry/openai/how-to/function-calling)
- [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629)
- [LLM Powered Autonomous Agents](https://lilianweng.github.io/posts/2023-06-23-agent/) (Lilian Weng)
