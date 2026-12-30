---
slug: "padroes-agentic-os-building-blocks"
aliases:
  - "/posts/padroes-agentic-os-building-blocks/"
title: "Padrões agentic: os building blocks"
description: "Reflection, tool use, planning, multi-step reasoning. Os design patterns que compõem agents modernos, mapeados pra patterns de sistemas distribuídos que você já conhece."
date: 2026-07-23T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Arquitetura
tags:
  - ai-engineering
  - agents
  - design-patterns
  - arquitetura
series:
  - "AI por dentro: de tokens a agents"
---

Se agents são controllers (LLM + tools + loop), padrões agentic são os **design patterns** que esses controllers usam. Assim como em software tradicional você tem Observer, Strategy e Chain of Responsibility, em AI agents também existem padrões que aparecem o tempo todo.

Saber reconhecer esses patterns encurta bastante o caminho. Em vez de desenhar tudo do zero a cada caso, você monta a solução com blocos que já provaram valor.

## O mapa pro profissional de infra

| Padrão Agentic | O que faz | Equivalente em infra |
|---------------|-----------|---------------------|
| **Reflection** | Agent revisa próprio output | Code review, lint automático |
| **Tool use** | Agent chama funções externas | Service mesh, API gateway |
| **Planning** | Agent decompõe tarefa em steps | CI/CD pipeline stages |
| **Multi-step reasoning** | Agent raciocina antes de agir | Runbook com decision tree |
| **Routing** | Direcionar pra agent especializado | Load balancer com content-based routing |
| **Parallelization** | Executar múltiplas ações em paralelo | Fan-out / fan-in |
| **Orchestrator-worker** | Central coordena workers | Controller + workers (Celery, K8s Jobs) |
| **Evaluator-optimizer** | Feedback loop pra melhorar output | Canary + metrics → rollback |

## Pattern 1: Reflection

O agent gera output, depois critica o próprio output e refina.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 150" width="100%" style="max-width:920px;height:auto" role="img" aria-labelledby="reflection-title reflection-desc">
<title id="reflection-title">Pattern de reflection</title>
<desc id="reflection-desc">Fluxo linear com Generate, Critic, Refine e Output.</desc>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<g id="reflection-arrows" fill="none" stroke="#666666" stroke-width="2" marker-end="url(#arrow)">
<line x1="206" y1="75" x2="254" y2="75" />
<line x1="434" y1="75" x2="482" y2="75" />
<line x1="662" y1="75" x2="710" y2="75" />
</g>
<g id="reflection-nodes">
<rect x="20" y="40" width="180" height="70" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<rect x="248" y="40" width="180" height="70" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<rect x="476" y="40" width="180" height="70" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<rect x="704" y="40" width="180" height="70" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="110" y="71.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Generate</text>
<text x="110" y="86.5" text-anchor="middle" font-size="10" fill="#555">(draft)</text>
<text x="338" y="71.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Critic</text>
<text x="338" y="86.5" text-anchor="middle" font-size="10" fill="#555">(review)</text>
<text x="566" y="71.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Refine</text>
<text x="566" y="86.5" text-anchor="middle" font-size="10" fill="#555">(improve)</text>
<text x="794" y="71.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Output</text>
<text x="794" y="86.5" text-anchor="middle" font-size="10" fill="#555">(final)</text>
</g>
</g>
</svg>

### Implementação

Os exemplos deste post usam o mesmo client e a mesma função `ask`:

```python
import json
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

BASE_URL = "https://meu-recurso.openai.azure.com/openai/v1/"
token_provider = get_bearer_token_provider(
    DefaultAzureCredential(), "https://ai.azure.com/.default"
)
client = OpenAI(base_url=BASE_URL, api_key=token_provider)

# Nomes dos seus deployments
MAIN, SMALL = "chat-prod", "chat-small"  # ex.: gpt-5.4 e gpt-5.4-mini

def ask(system, user, model=MAIN, schema=None):
    extra = {}
    if schema:
        extra["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "output", "strict": True, "schema": schema},
        }
    choice = client.chat.completions.create(
        model=model,
        max_completion_tokens=4000,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        **extra,
    ).choices[0]
    if choice.finish_reason != "stop" or not choice.message.content:
        raise RuntimeError(f"resposta incompleta: {choice.finish_reason}")
    return json.loads(choice.message.content) if schema else choice.message.content

def obj(**properties):
    return {"type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False}
```

```python
CRITIQUE = obj(approved={"type": "boolean"},
               problems={"type": "array", "items": {"type": "string"}})

def reflection_pattern(task, max_reflections=2):
    # Step 1: gerar draft
    draft = ask("Gere uma resposta completa.", task)
    
    for _ in range(max_reflections):
        # Step 2: criticar
        critique = ask(
            "Analise a resposta. Liste só problemas que mudam a correção ou "
            "deixam a tarefa incompleta. Sem problemas, approved é true.",
            f"Tarefa: {task}\n\nResposta:\n{draft}",
            schema=CRITIQUE,
        )
        if critique["approved"]:
            return {"answer": draft, "approved": True}
        
        # Step 3: refinar com base na crítica
        draft = ask(
            "Corrija a resposta com base no feedback. Mantenha o que está certo.",
            f"Tarefa: {task}\n\nResposta:\n{draft}\n\n"
            f"Feedback:\n{json.dumps(critique['problems'], ensure_ascii=False)}",
        )
    
    # O último refino não passou pelo critic
    return {"answer": draft, "approved": False}
```

O `approved` vem como booleano por schema. Procurar a palavra `APPROVED` no texto parece mais simples, mas "NOT APPROVED" também contém `APPROVED`, e o loop sairia no pior momento.

O limite do pattern é que o critic tem os mesmos dados que o gerador. Ele acha contradição, passo faltando e formato errado. Fato inventado ele tende a deixar passar, porque não tem com o que comparar. Se você pode dar ao critic uma fonte, como a saída do `terraform validate` ou o documento original, a crítica passa a valer bem mais.

**Quando usar**: code generation, respostas longas, análise técnica. Sempre que o custo de um erro é alto o suficiente pra justificar pelo menos duas chamadas a mais.

**Quando NÃO usar**: tasks rápidas e baratas onde as chamadas extras não se pagam (ex: classificação simples, routing). Se a task já tem validação externa (testes automatizados, linter), reflection duplica o trabalho.

**Cuidado**: reflection pode entrar em loop. O critic pode ser mais exigente que necessário e nunca aprovar. Limite as iterações.

## Pattern 2: Tool use (já cobrimos em posts anteriores)

Agent decide quais tools chamar e em que ordem. É o pattern mais fundamental e já exploramos em detalhes em [como AI agents funcionam por dentro](/como-ai-agents-funcionam-por-dentro/) e [como projetar um AI agent do zero](/como-projetar-um-ai-agent-do-zero/).

Resumo rápido do que importa:

- Cada tool é uma função com input/output definidos
- O LLM decide quando e qual tool chamar
- Resultado da tool volta pro LLM como observação
- Loop até tarefa completa ou limite atingido

## Pattern 3: Planning

Agent cria um plano antes de executar. Diferente de ReAct (decide step by step), planning cria overview primeiro.

```python
PLAN = obj(steps={"type": "array", "items": obj(
    tool={"type": "string"},
    args_json={"type": "string", "description": "argumentos da tool em JSON"},
    expected={"type": "string", "description": "o que confirma que o step deu certo"},
)})

def planning_pattern(task, tool_specs, execute_tool, max_replans=2):
    history = []
    for _ in range(max_replans + 1):
        # Step 1: criar (ou refazer) o plano com o que já se sabe
        plan = ask(
            "Planeje os próximos steps pra resolver a tarefa, no máximo 5. "
            "Use só as tools listadas. Não repita step que já deu certo.",
            json.dumps({"task": task, "tools": tool_specs, "history": history},
                       ensure_ascii=False),
            schema=PLAN,
        )["steps"][:5]
        
        # Step 2: executar até o fim ou até o plano deixar de valer
        for step in plan:
            result = execute_tool(step["tool"], json.loads(step["args_json"]))
            history.append({**step, "result": result})
            if not result["success"]:
                break
        else:
            # Step 3: consolidar
            return ask("Responda a tarefa usando só o histórico de execução.",
                       json.dumps({"task": task, "history": history}, ensure_ascii=False))
    raise RuntimeError("plano não convergiu, escalar pra uma pessoa")
```

**Vantagem sobre ReAct**: fica mais previsível e mais fácil de auditar. Você consegue olhar o plano e entender a linha de raciocínio antes da execução.

**Desvantagem**: o plano envelhece rápido se o passo 2 muda o contexto de forma inesperada. Aí não tem milagre, precisa replanejar. Repare que o replanejamento abandona o `for` atual. Trocar a variável `plan` dentro do loop não tem efeito nenhum, porque o Python continua percorrendo a lista antiga. O `execute_tool` ainda é quem valida nome da tool, argumentos e permissão, como em qualquer tool call.

## Pattern 4: Routing

Nem toda tarefa vai pro mesmo agent/modelo. Routing classifica a tarefa e direciona pro handler certo.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 280" width="100%" style="max-width:760px;height:auto" role="img" aria-labelledby="routing-title routing-desc">
<title id="routing-title">Pattern de routing</title>
<desc id="routing-desc">Router Agent classifica a tarefa e direciona para Agent DB, Agent Net ou Agent K8s.</desc>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<g id="routing-core">
<rect x="255" y="30" width="250" height="74" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="380" y="63.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Router Agent</text>
<text x="380" y="78.5" text-anchor="middle" font-size="10" fill="#555">(classifica)</text>
</g>
<g id="routing-arrows" fill="none" stroke="#666666" stroke-width="2" marker-end="url(#arrow)">
<path d="M 311.4 107 L 191.5 177" />
<path d="M 380 110 L 380 180" />
<path d="M 448.6 107 L 568.5 177" />
</g>
<g id="routing-targets">
<rect x="40" y="174" width="190" height="72" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<rect x="285" y="174" width="190" height="72" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<rect x="530" y="174" width="190" height="72" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="135" y="206.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Agent DB</text>
<text x="135" y="221.5" text-anchor="middle" font-size="10" fill="#555">(database)</text>
<text x="380" y="206.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Agent Net</text>
<text x="380" y="221.5" text-anchor="middle" font-size="10" fill="#555">(network)</text>
<text x="625" y="206.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Agent K8s</text>
<text x="625" y="221.5" text-anchor="middle" font-size="10" fill="#555">(cluster)</text>
</g>
</g>
</svg>

```python
ROUTE = obj(category={"type": "string",
                      "enum": ["database", "network", "kubernetes", "general"]})

def routing_pattern(task, agents):
    # Classificar com modelo leve (barato e rápido)
    category = ask(
        "Classifique a tarefa:\n"
        "- database: SQL, replicação, backup, performance de queries\n"
        "- network: conectividade, DNS, firewall, VPN, load balancer\n"
        "- kubernetes: pods, deployments, services, ingress, nodes\n"
        "- general: outros, ou mais de uma categoria",
        task, model=SMALL, schema=ROUTE,
    )["category"]
    
    # Rotear pra agent especializado
    return category, agents[category].run(task)
```

**Quando usar**: quando você tem domínios distintos com tools diferentes. Menos tools por agent costuma melhorar a chance de o modelo escolher a ação certa.

**Quando NÃO usar**: se você tem só um domínio com 5-6 tools, routing adiciona uma chamada de LLM extra sem benefício. O overhead da classificação (uma chamada curta a mais, com a latência dela) só se paga quando reduz confusão de tool selection de forma mensurável.

**Cuidado**: o sintoma relatado nem sempre está no domínio da causa. "O pod não conecta no banco" pode ser rede, DNS, credencial ou limite de conexões. O agent escolhido precisa poder devolver a tarefa dizendo "não é aqui", e o router precisa de um teto de reencaminhamentos, senão a tarefa fica pulando entre dois especialistas. Registre a categoria junto com o resultado pra medir os erros.

## Pattern 5: Parallelization

Executar múltiplas ações independentes ao mesmo tempo. Fan-out e fan-in.

```python
import asyncio

async def check_all(servers, check_server, max_parallel=5, timeout=30):
    """Fan-out com teto de concorrência e timeout por item."""
    gate = asyncio.Semaphore(max_parallel)
    
    async def guarded(server):
        async with gate:
            try:
                async with asyncio.timeout(timeout):
                    return {"server": server, "success": True,
                            "data": await check_server(server)}
            except Exception as exc:  # inclui TimeoutError
                return {"server": server, "success": False,
                        "error": type(exc).__name__}
    
    return await asyncio.gather(*(guarded(s) for s in servers))

def parallelization_pattern(task, servers, check_server):
    results = asyncio.run(check_all(servers, check_server))
    failed = [r["server"] for r in results if not r["success"]]
    
    # Fan-in: consolidar resultados
    summary = ask(
        "Analise os resultados e identifique problemas. "
        "Servidor sem dado não é servidor saudável.",
        f"Tarefa: {task}\n\n{json.dumps(results, ensure_ascii=False, default=str)}",
    )
    return {"summary": summary, "not_checked": failed}
```

**Quando usar**: tasks onde múltiplas verificações são independentes. Verificar N servidores, buscar em múltiplas fontes, validar múltiplas condições.

**Quando NÃO usar**: quando as tasks têm dependência entre si (output de uma é input da outra). Nesse caso, pipeline é o pattern certo. Também evite com tasks que fazem writes, porque paralelizar writes sem coordenação pode causar race conditions.

**Cuidado**: rate limits. Se cada check chama Azure OpenAI, você pode bater no TPM limit com fan-out agressivo, e o semáforo controla quantas chamadas saem juntas. O `check_server` precisa ser assíncrono de verdade (`AsyncOpenAI`, `httpx.AsyncClient`). Com um client síncrono dentro dele, as chamadas voltam a rodar em fila e o timeout não interrompe nada. E a lista `not_checked` sai do código, porque um resumo escrito pelo modelo pode omitir o servidor que não respondeu.

## Pattern 6: Evaluator-optimizer loop

O output é avaliado e, se não atender critérios, volta pro agent melhorar. Diferente de Reflection (auto-crítica), aqui o evaluator pode ser um sistema separado.

```python
def evaluator_optimizer(task, generate, evaluate, threshold=0.8, max_attempts=3):
    """evaluate devolve {"score": 0 a 1, "feedback": texto}."""
    best = None
    prompt = task
    for _ in range(max_attempts):
        output = generate(prompt)
        review = evaluate(task, output)
        
        if best is None or review["score"] > best["score"]:
            best = {"output": output, **review}
        if review["score"] >= threshold:
            break
        
        # Sempre a partir da tarefa original, pra não acumular feedback velho
        prompt = (f"{task}\n\nTentativa anterior:\n{output}\n\n"
                  f"Corrija:\n{review['feedback']}")
    
    # Pode ser a melhor de três tentativas ruins. Quem chama decide.
    return {**best, "passed": best["score"] >= threshold}
```

Prefira um `evaluate` com critério que não dependa de opinião: o Bicep compila, o JSON obedece ao schema, os testes passam. Quando o critério é subjetivo e você usa um LLM como juiz, compare as notas dele com as de pessoas em uma amostra antes de escolher o `threshold`. Os 0,8 do exemplo são arbitrários.

## Pattern 7: Orchestrator-worker

Um agent central (orchestrator) coordena múltiplos workers especializados. O orchestrator não executa, ele delega e consolida.

```python
class Orchestrator:
    def __init__(self, workers, decompose, consolidate, escalate):
        self.workers = workers          # nome -> função(sub_task, inputs)
        self.decompose = decompose
        self.consolidate = consolidate
        self.escalate = escalate
    
    def run(self, task):
        # Orquestrador decompõe a tarefa
        results = {}
        for step in self.decompose(task):
            # Cada worker recebe só os resultados de que depende
            inputs = {dep: results[dep] for dep in step.get("depends_on", [])}
            result = self.workers[step["worker"]](step["sub_task"], inputs)
            
            fallback = step.get("fallback_worker")
            if not result["success"] and fallback:
                result = self.workers[fallback](step["sub_task"], inputs)
            
            results[step["id"]] = result
            if not result["success"]:
                return self.escalate(task, results)
        
        return self.consolidate(task, results)
```

A decomposição é o ponto único de falha. Se o orchestrator esquece uma subtarefa, nenhum worker percebe, porque cada um só vê o seu pedaço. Valide o plano antes de executar: os workers existem, as dependências apontam pra steps anteriores, há um step de verificação no final. O outro ponto fraco é a passagem de contexto. Um worker que recebe só "reinicie o serviço" não sabe que o anterior descobriu um backup em andamento, a menos que isso venha em `inputs`.

## Combinando patterns

Na prática, agents sofisticados combinam múltiplos patterns:

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 392" width="100%" style="max-width:900px;height:auto" role="img" aria-labelledby="combined-patterns-title combined-patterns-desc">
<title id="combined-patterns-title">Combinação de patterns agentic</title>
<desc id="combined-patterns-desc">Fluxo em cascata com Routing, Planning, Tool use, Reflection e Evaluator.</desc>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<g id="combined-arrows" fill="none" stroke="#666666" stroke-width="2" marker-end="url(#arrow)">
<path d="M 175.9 85.2 L 295.9 109.2" />
<path d="M 435.9 136.9 L 555.9 160.4" />
<path d="M 704.3 199 L 714.3 199" />
<path d="M 810 264 L 810 304" />
</g>
<g id="combined-steps">
<rect x="30" y="38" width="140" height="64" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<rect x="290" y="90" width="140" height="64" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<rect x="550" y="142" width="150" height="64" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<rect x="730" y="194" width="160" height="64" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<rect x="730" y="298" width="160" height="64" rx="6" fill="#f8cecc" stroke="#b85450" stroke-width="2" />
<text x="100" y="59" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Routing</text>
<text x="100" y="74" text-anchor="middle" font-size="10" fill="#555">seleciona agent</text>
<text x="100" y="89" text-anchor="middle" font-size="10" fill="#555">especializado</text>
<text x="360" y="118.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Planning</text>
<text x="360" y="133.5" text-anchor="middle" font-size="10" fill="#555">cria plano</text>
<text x="625" y="170.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Tool use</text>
<text x="625" y="185.5" text-anchor="middle" font-size="10" fill="#555">executa cada step</text>
<text x="810" y="215" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Reflection</text>
<text x="810" y="230" text-anchor="middle" font-size="10" fill="#555">valida output</text>
<text x="810" y="245" text-anchor="middle" font-size="10" fill="#555">de cada step</text>
<text x="810" y="319" text-anchor="middle" font-size="12" font-weight="bold" fill="#8a1c1c">Evaluator</text>
<text x="810" y="334" text-anchor="middle" font-size="10" fill="#555">verifica qualidade</text>
<text x="810" y="349" text-anchor="middle" font-size="10" fill="#555">final</text>
</g>
</g>
</svg>

Mas eu começaria simples. Tool Use sozinho já resolve muita tarefa curta. Adicione Planning quando a sequência importar ou alguém precisar revisar os passos antes. Adicione Reflection quando o erro custar caro. Adicione Routing quando os domínios realmente se separarem.

## Custo comparativo dos patterns

Dá pra estimar pela contagem de chamadas. O baseline é um agent com Tool Use, que faz uma chamada por iteração:

| Pattern | Chamadas a mais | O que faz o custo variar | Quando vale o custo |
|---------|-----------------|--------------------------|---------------------|
| Tool use (básico) | Nenhuma (baseline) | Iterações e tamanho do histórico | Sempre |
| Reflection | 2 por rodada reprovada, 1 na aprovada | Tamanho do draft, que entra de novo em cada chamada | Outputs que precisam de accuracy alta |
| Planning | 1 pelo plano, 1 por replanejamento, 1 pra consolidar | Pode reduzir o total se os steps rodarem sem consultar o modelo | Tasks com 4+ steps |
| Routing | 1 curta, em modelo menor | Reencaminhamentos | Múltiplos domínios, catálogo grande de tools |
| Parallelization | 1 pra consolidar, se os checks não usam LLM | Tamanho dos resultados somados | Tasks independentes, latência importa |
| Evaluator-optimizer | Até 3 gerações e 3 avaliações | Número de tentativas | Outputs que vão pro cliente/produção |
| Orchestrator-worker | Decompor, consolidar e o loop de cada worker | Número de workers | Tasks complexas, multi-domínio |

A versão anterior deste post trazia multiplicadores fixos (2-3x, 3-5x). Eles saíram porque dependem do tamanho do prompt, do draft e do número de rodadas da sua aplicação. Some `usage.prompt_tokens` e `usage.completion_tokens` de todas as chamadas da mesma tarefa e compare com o baseline.

> **Exemplo ilustrativo:** suponha que a sua medição mostre 3x a 4x o baseline em um agent de triagem com Planning + Reflection. Se o baseline é US$0.05 por task, isso vira US$0.15-0.20. Em 1000 alertas/dia, a diferença é ~US$100-150/dia. Vale a pena? Depende de quanto custa um alerta mal classificado.

## O que pode dar errado

- **Reflection loop infinito**: critic exigente demais que nunca aprova. Sempre defina `max_reflections` e monitore quantas iterações cada task consome.
- **Routing misclassification**: se o classificador erra o domínio, o agent errado recebe a task e falha sem entender por quê. Implemente fallback para `general` e monitore a taxa de reclassificação.
- **Parallelization estourando rate limit**: 10 checks simultâneos no Azure OpenAI com 100K TPM limit. Faça a conta: se cada check consome 2K tokens, 10 em paralelo são 20K tokens de uma vez. Cinco rodadas dessas no mesmo minuto já chegam ao teto. O Azure OpenAI estima o consumo na entrada da chamada, usando também o `max_completion_tokens` pedido, então um limite de saída exagerado gasta quota que você não usa.
- **Evaluator concordando com o agent**: quando evaluator e agent usam o mesmo modelo, o viés é similar. Considere usar um modelo diferente pro evaluator, ou critérios determinísticos (regex, schema validation) em vez de avaliação por LLM.
- **Complexidade acidental**: empilhar patterns sem necessidade. Se Tool Use resolve, não adicione Planning + Reflection + Evaluator "por segurança". Cada camada multiplica custo e latência.

## O que levar pra segunda-feira

- Patterns são blocos de construção. Não precisa inventar arquitetura do zero toda vez.
- Comece com Tool Use. Complexidade entra depois, quando houver motivo medido.
- Reflection ajuda mais quando o critic tem algo externo pra comparar. Sem isso, é o mesmo modelo relendo o próprio texto.
- Routing reduz confusão porque cada agent trabalha com menos tools e menos contexto inútil.
- Parallelization vale muito a pena quando as tarefas são independentes, mas continue respeitando rate limits.
- Cada pattern acrescenta chamadas. Conte quantas antes de adotar e meça o custo por tarefa depois.

No próximo post, vamos escalar: **[arquitetura multi-agent](/arquitetura-multi-agent-orquestrando-a-complexidade/)**, onde múltiplos agents colaboram em sistemas complexos. Se você quer ver esses patterns aplicados a um caso real de infra, a série sobre [MCP e Agentes](/mcp-e-agentes-101-para-engenheiros-de-infra/) aplica routing por prioridade, orchestrator-worker e limites de tool em um exemplo de AKS e Azure OpenAI.

## Leitura complementar

- [Agentic Patterns Explained](https://lnkd.in/dfsAsc7c) (Neo Kim, System Design Newsletter)
- [Building effective agents (Anthropic)](https://www.anthropic.com/engineering/building-effective-agents)
- [Andrew Ng on Agentic Design Patterns](https://www.deeplearning.ai/the-batch/how-agents-can-improve-llm-performance/)
