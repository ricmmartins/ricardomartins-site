---
slug: "como-projetar-um-ai-agent-do-zero"
aliases:
  - "/posts/como-projetar-um-ai-agent-do-zero/"
title: "Como projetar um AI agent do zero"
description: "Do requirement ao deploy. Escolhendo modelo, desenhando tools, definindo planning strategy e testando reliability. O guia de design pra quem já projetou sistemas."
date: 2026-07-17T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Arquitetura
tags:
  - ai-engineering
  - agents
  - design
  - arquitetura
series:
  - "AI por dentro: de tokens a agents"
---

No post anterior, eu destrinchei como agents funcionam: LLM, tools e loop. Agora a conversa muda de nível. Um demo de 5 minutos é fácil. O problema é projetar um agent que aguente produção, rode 24/7 e não precise de babá.

Continua sendo design de sistema, com as perguntas de sempre: quais são os requisitos, quais os failure modes, como escala e como monitora?

## As 5 decisões de design

Projetar um agent normalmente vira 5 decisões:

1. **Qual tarefa** o agent resolve?
2. **Quais tools** ele precisa?
3. **Qual modelo** usar?
4. **Qual estratégia de planning?**
5. **Como garantir reliability?**

Dá pra quebrar assim.

## Decisão 1: Escopo da tarefa

O erro mais comum é escopo amplo demais. "Um agent que resolve qualquer problema de infra" não funciona. Agents funcionam melhor quando têm escopo claro e ferramentas específicas.

### Bom escopo vs ruim

| Escopo ruim (amplo demais) | Escopo bom (focado) |
|---------------------------|---------------------|
| "Agent de operações genérico" | "Agent que diagnostica e remedia alertas de CPU alta" |
| "Agent que gerencia toda a infra" | "Agent que faz scaling de AKS node pools baseado em métricas" |
| "Assistente que responde tudo" | "Agent que classifica e roteia tickets de L1" |

### Sinais de scope creep

Os números abaixo são regras de bolso, sem estudo por trás. Servem pra provocar a conversa, e quem decide é o seu conjunto de testes:

- **Tool list crescendo sem parar**: se você está adicionando a 15ª tool, vale perguntar se não são dois agents.
- **System prompt com mais de 500 palavras**: prompts gigantes são sintoma de que o agent está tentando cobrir muitos cenários.
- **"E se ele também pudesse..."**: essa frase é o gatilho clássico. Cada "também" é um novo agent em potencial.
- **Taxa de acerto caindo sem motivo aparente**: mais tools = mais ambiguidade na seleção. O modelo começa a confundir tools parecidas.
- **Latência subindo sem mudança de modelo**: mais contexto = mais tokens = mais tempo por iteração.

### Framework pra definir escopo

```
1. Qual trigger inicia o agent? (alerta, request humano, schedule)
2. Quais inputs ele recebe? (métricas, logs, ticket text)
3. Quais ações ele pode tomar? (lista finita de tools)
4. Qual o resultado esperado? (ação executada, relatório, escalação)
5. Quando ele deve parar e pedir ajuda humana? (critérios claros)
```

Exemplo pra um "Agent de Triagem de Alertas":

```
Trigger: alerta do Azure Monitor
Inputs: nome do recurso, métrica, threshold, valor atual
Ações: verificar métricas, consultar runbook, executar remediação, escalar
Resultado: alerta remediado OU escalado com contexto
Para e pede ajuda: quando remediação falha 2x, quando envolve dados de cliente
```

## Decisão 2: Design de tools

Tools são a interface entre o agent e o mundo. Tool design ruim = agent ruim, independente do modelo.

### Princípios de design

**Granularidade certa**: nem genérica demais, nem específica demais.

```python
# Muito genérica (LLM vai se confundir):
{"name": "run_command", "description": "Executa qualquer comando no servidor"}

# Muito específica (precisa de milhares de tools):
{"name": "get_cpu_usage_web_prod_01", "description": "..."}

# Ideal (ação clara com parâmetros):
{"name": "get_server_metrics", 
 "description": "Retorna CPU, memória e disco de um servidor",
 "parameters": {"hostname": "string"}}
```

**Idempotência**: tools que podem ser chamadas múltiplas vezes sem efeitos colaterais indesejados.

```python
# Perigosa: cria um recurso novo a cada chamada
def create_alert_rule(name, metric, threshold):
    return az_monitor.create_rule(f"{name}-{uuid4()}", metric, threshold)

# Segura: o nome identifica a regra e a tool descreve o estado final
def ensure_alert_rule(name, metric, threshold):
    existing = az_monitor.get_rule(name)
    if existing and (existing.metric, existing.threshold) == (metric, threshold):
        return {"status": "unchanged"}
    az_monitor.create_or_update_rule(name, metric, threshold)  # PUT no ARM
    return {"status": "updated" if existing else "created"}
```

A segurança vem do `PUT` com nome fixo, e não do `if`. Duas execuções simultâneas podem passar pela checagem ao mesmo tempo, e o resultado ainda é uma regra só. Quando a API de destino só tem `POST` (abrir ticket, mandar mensagem), gere uma chave por tarefa no seu código e recuse a repetição. Se quem gera a chave for o modelo, cada tentativa vem com uma chave nova.

**Retornos informativos**: o agent precisa do resultado pra decidir o próximo passo.

```python
# Retorno ruim (agent não sabe o que aconteceu):
def restart_service(service_name):
    os.system(f"systemctl restart {service_name}")
    return "done"

# Retorno bom (agent tem contexto pra próxima decisão):
ALLOWED_SERVICES = {"nginx", "checkout-worker"}

def restart_service(service_name):
    if service_name not in ALLOWED_SERVICES:
        return {"success": False, "error": "serviço fora da lista permitida"}
    try:
        result = subprocess.run(
            ["systemctl", "restart", service_name],
            capture_output=True, text=True, timeout=60
        )
        status = subprocess.run(
            ["systemctl", "is-active", service_name],
            capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except subprocess.TimeoutExpired:
        # O restart pode ter acontecido. Não diga que falhou.
        return {"action": "restart", "service": service_name,
                "success": None, "error": "timeout, estado desconhecido"}
    return {
        "action": "restart",
        "service": service_name,
        "success": result.returncode == 0 and status == "active",
        "current_status": status,
        "error": result.stderr[-500:]
    }
```

O caso do timeout merece atenção. Se a tool responde "falhou" quando não sabe, o agent reinicia de novo um serviço que estava subindo. E `active` só diz que o processo está de pé. Pra saber se o problema acabou, consulte a métrica que gerou o alerta.

### Quantas tools é demais?

Não existe um número fixo. A tabela é um ponto de partida, e o que decide é a sobreposição entre as tools e o modelo que você usa:

| Número de tools | Comportamento típico |
|----------------|---------------------|
| 1-5 | Modelo costuma escolher bem |
| 6-15 | Ainda funciona bem com descriptions claras |
| 16-30 | Tools parecidas começam a colidir |
| 30+ | Vale separar por domínio ou fazer routing antes |

Se precisa de 30+ tools, considere **tool routing**: um primeiro passo que classifica a tarefa e seleciona um subset de tools relevantes. O preço é um novo ponto de falha: se o router escolher o subset errado, a tool certa nem aparece pro modelo. Meça os dois separadamente e deixe um caminho de volta, como uma tool "nenhuma destas serve".

## Decisão 3: Escolha do modelo

| Critério | Modelo maior (gpt-5.4, Claude Sonnet) | Modelo menor (gpt-5.4-mini, Claude Haiku) |
|----------|-----------------------------------|-----------------------------------|
| Tool selection | Mais margem em tarefas ambíguas | Boa quando a task é simples e o catálogo é pequeno |
| Raciocínio complexo | Melhor | Adequado pra tasks simples |
| Custo por iteração | Mais caro | Mais barato |
| Latência por iteração | Mais alta | Mais baixa |
| Quando usar | Tasks complexas, multi-step | Classificação, routing, tasks simples |

### Referência de preços (dezembro de 2026)

| Modelo | Input (por 1M tokens) | Output (por 1M tokens) | Melhor pra |
|--------|----------------------|------------------------|-----------|
| gpt-5.4 (Global Standard) | US$2.50 | US$15 | Raciocínio multi-step, tool selection ambígua |
| gpt-5.4-mini (Global Standard) | US$0.75 | US$4.50 | Classificação, routing, tasks simples |
| Claude Sonnet 5.6 | US$2 | US$10 | Raciocínio complexo, código |
| Claude Haiku 5.5 (prompt até 100 mil tokens) | US$0.10 | US$0.50 | Tasks rápidas, alto volume |

> **Nota:** consulte as páginas de preços do [Azure OpenAI](https://azure.microsoft.com/pricing/details/azure-openai/) e da [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) antes de decidir. Preço por token também não é custo por tarefa: tokenizers diferentes contam o mesmo texto de formas diferentes, tokens de raciocínio são cobrados como saída, e um modelo barato que precisa do dobro de iterações pode sair mais caro. Compare custo por tarefa concluída.

Modelo também tem data de aposentadoria. O GPT-4o, que aparecia na versão original deste post, [sai do Azure entre janeiro e abril de 2027](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule), conforme a versão. Deixe o nome do deployment em configuração e rode o mesmo conjunto de testes antes de cada troca.

### Pattern: cascata de modelos

```python
def agent_with_cascade(task):
    """Usa modelo menor pra classificar, maior pra executar."""
    
    # Step 1: classificar complexidade (modelo barato)
    complexity = classify_task(task, model="gpt-5.4-mini")
    
    if complexity == "simple":
        # Task simples: modelo menor resolve
        result = run_agent(task, model="gpt-5.4-mini", max_iterations=3)
        if result["status"] == "ok":
            return result
    # Task complexa, classificação desconhecida ou modelo menor não concluiu
    return run_agent(task, model="gpt-5.4", max_iterations=10)
```

O risco aqui é a classificação errada pra baixo: uma tarefa difícil cai no modelo menor, que responde com segurança e erra. O `status` só cobre quem não terminou. Por isso a escalada automática vale pra tarefas de leitura. Se a primeira tentativa já executou alguma ação, a segunda precisa receber o que foi feito, ou vai repetir. A cascata compensa quando a maior parte do volume é simples, porque a tarefa que escala paga a classificação e as duas execuções.

## Decisão 4: Estratégia de planning

Como o agent decompõe tarefas complexas em steps?

### No planning (ReAct puro)

O agent decide um step por vez. Simples, mas pode se perder em tarefas longas.

```
Agent: "Hmm, preciso verificar o servidor" → chama tool
Agent: "Ok, CPU alta. Preciso ver os processos" → chama tool
Agent: "Encontrei o processo. Vou reiniciar" → chama tool
```

Bom pra: tasks de 1-3 steps. Diagnosis simples.

### Plan-then-execute

O agent primeiro cria um plano, depois executa step by step.

```python
import json

PLAN_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "plan",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"steps": {"type": "array", "items": {"type": "string"}}},
            "required": ["steps"],
            "additionalProperties": False,
        },
    },
}

def make_plan(task, history):
    response = client.chat.completions.create(
        model="chat-prod",  # nome do deployment
        response_format=PLAN_SCHEMA,
        max_completion_tokens=2000,
        messages=[
            {"role": "system", "content":
             "Planeje os próximos steps pra completar a tarefa. "
             "Cada step deve ser uma ação concreta. Max 5 steps. "
             "Não repita steps que já deram certo."},
            {"role": "user", "content": json.dumps(
                {"task": task, "history": history}, ensure_ascii=False)},
        ],
    )
    return json.loads(response.choices[0].message.content)["steps"][:5]

def agent_with_planning(task, execute_step, max_replans=2):
    history = []
    for _ in range(max_replans + 1):
        for step in make_plan(task, history):
            result = execute_step(step, history)
            history.append({"step": step, "result": result})
            if not result["success"]:
                break  # o plano parte de uma premissa que não vale mais
        else:
            return {"status": "ok", "history": history}
    return {"status": "escalated", "history": history}
```

Bom pra: tasks de 4-8 steps. Tasks previsíveis.

O plano é feito antes de o agent ver qualquer dado, e essa é a fraqueza da estratégia. Se o step 2 mostra que o problema é outro, os steps 3 a 5 perderam o sentido mesmo sem nenhum erro. O código só replaneja quando um step falha. Em diagnóstico, faça o `execute_step` devolver `success: False` também quando o resultado contradiz o plano. A vantagem em troca é que o plano pode ser revisado por uma pessoa antes da primeira ação.

### Hierarchical planning

Decomposição recursiva: tarefa grande → subtarefas → sub-subtarefas.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 430" width="100%" style="max-width:940px;height:auto" role="img" aria-labelledby="hierarchical-planning-title hierarchical-planning-desc">
<title id="hierarchical-planning-title">Planejamento hierárquico de migração</title>
<desc id="hierarchical-planning-desc">Tarefa principal de migração de banco dividida em três subtarefas, cada uma com três passos.</desc>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<g id="root-task">
<rect x="270" y="20" width="400" height="60" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="470" y="46.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Tarefa</text>
<text x="470" y="61.5" text-anchor="middle" font-size="10" fill="#555">Migrar o banco de dados pra nova região</text>
</g>
<g id="subtasks">
<g>
<rect x="40" y="120" width="240" height="60" rx="8" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="160" y="146.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Subtarefa 1</text>
<text x="160" y="161.5" text-anchor="middle" font-size="10" fill="#555">Verificar pré-requisitos</text>
</g>
<g>
<rect x="350" y="120" width="240" height="60" rx="8" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<text x="470" y="146.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Subtarefa 2</text>
<text x="470" y="161.5" text-anchor="middle" font-size="10" fill="#555">Executar migração</text>
</g>
<g>
<rect x="660" y="120" width="240" height="60" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="780" y="146.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Subtarefa 3</text>
<text x="780" y="161.5" text-anchor="middle" font-size="10" fill="#555">Validar</text>
</g>
</g>
<g id="task-arrows" fill="none" stroke="#666666" stroke-width="2" marker-end="url(#arrow)">
<line x1="371.3" y1="81.8" x2="247.3" y2="121.8" />
<line x1="470" y1="86" x2="470" y2="126" />
<line x1="568.7" y1="81.8" x2="692.7" y2="121.8" />
<line x1="160" y1="186" x2="160" y2="226" />
<line x1="479.7" y1="185.8" x2="490.6" y2="225.8" />
<line x1="780" y1="186" x2="780" y2="226" />
</g>
<g id="subtask-1-steps">
<rect x="60" y="220" width="200" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<rect x="60" y="274" width="230" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<rect x="60" y="328" width="270" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<text x="160" y="246" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Checar replicação</text>
<text x="175" y="300" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Verificar espaço em disco</text>
<text x="195" y="354" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Confirmar janela de manutenção</text>
</g>
<g id="subtask-2-steps">
<rect x="370" y="220" width="250" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<rect x="370" y="274" width="200" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<rect x="370" y="328" width="200" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<text x="495" y="246" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Criar réplica na nova região</text>
<text x="470" y="300" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Aguardar sync</text>
<text x="470" y="354" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Fazer cutover</text>
</g>
<g id="subtask-3-steps">
<rect x="680" y="220" width="200" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<rect x="680" y="274" width="200" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<rect x="680" y="328" width="200" height="44" rx="6" fill="#f5f5f5" stroke="#666666" />
<text x="780" y="246" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Testar conectividade</text>
<text x="780" y="300" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Verificar integridade</text>
<text x="780" y="354" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Atualizar DNS</text>
</g>
</g>
</svg>

Bom pra: tasks complexas de 10+ steps. Requer agent mais sofisticado.

## Decisão 5: Reliability

Agents falham. LLMs alucinam, tools retornam erros, tasks levam mais steps que o esperado. Design pra falha.

### Retry com backoff

```python
import random
import time

class TransientError(Exception):
    """429, 503 ou falha de conexão. A tool levanta isso, e só isso, pra pedir retry."""

SAFE_TO_RETRY = {"get_metrics", "get_logs", "search_runbook", "ensure_alert_rule"}

def execute_tool_with_retry(tool_name, args, max_attempts=3):
    attempts = max_attempts if tool_name in SAFE_TO_RETRY else 1
    for attempt in range(1, attempts + 1):
        try:
            return execute_tool(tool_name, args)
        except TransientError:
            if attempt < attempts:
                # backoff exponencial com jitter
                time.sleep(random.uniform(0, 2 ** attempt))
    return {"error": "temporariamente indisponível", "attempts": attempts}
```

Retry só ajuda em erro passageiro. "Recurso não encontrado" vai falhar três vezes do mesmo jeito, então esse erro volta direto pro modelo, que pode corrigir o argumento. E escrita não idempotente não entra na lista: se `restart_service` deu timeout, tentar de novo pode reiniciar duas vezes.

### Fallback humano

```python
def run_agent_with_fallback(alert):
    result = run_agent(alert)
    
    # A verificação consulta o sistema, não a opinião do modelo
    if result["status"] == "ok" and alert_is_resolved(alert):
        return result
    
    notify_human(
        task=alert,
        agent_result=result,
        reason="Agent não concluiu ou o alerta continua ativo"
    )
    return {"status": "escalated"}
```

É tentador pedir ao modelo uma nota de confiança de 0 a 1 e escalar abaixo de 0,7. O problema é que esse número é texto gerado, sem calibração: o modelo costuma dar nota alta também pra resposta errada. Use sinais que você consegue medir, como métrica que não voltou ao normal, tool que falhou, limite de iterações atingido ou runbook não encontrado. Se quiser usar a nota mesmo assim, compare-a antes com casos cujo resultado você conhece.

### Observabilidade

```python
import logging
import time
import uuid

def run_agent_with_telemetry(task):
    start_time = time.time()
    record = {"trace_id": str(uuid.uuid4()), "outcome": "error"}
    try:
        result = run_agent(task)
        record.update(
            outcome=result["status"],  # ok, escalated, limit_reached
            iterations=result["iterations"],
            total_tokens=result["total_tokens"],
            tools_called=result["tools_called"],
        )
        return result
    finally:
        record["duration_ms"] = round((time.time() - start_time) * 1000)
        logging.info("agent_task", extra=record)
```

O `finally` garante o registro quando o agent quebra, que é justamente a execução que você vai procurar depois. O texto da tarefa ficou de fora porque pode ter dado de cliente. Atenção ao `extra`: o formatter padrão do Python não imprime esses campos, então use um formatter JSON ou o OpenTelemetry.

## Template: Agent de diagnóstico de alertas

Juntando tudo, o esqueleto de configuração de um agent que diagnostica alertas. As funções `tool_*` são as suas:

```python
SYSTEM_PROMPT = """Você é um agent de diagnóstico de infraestrutura.

Quando receber um alerta:
1. Colete métricas do recurso afetado
2. Verifique se há procedimento documentado (runbook)
3. Se houver procedimento simples e seguro, execute
4. Se não houver ou for arriscado, escale pra equipe L2

Regras:
- NUNCA execute ações destrutivas (delete, deallocate) sem aprovação
- Se após 3 ações o problema persistir, escale
- Sempre documente o que fez no ticket
"""

TOOLS = [
    tool_get_metrics,       # Read-only, safe
    tool_get_logs,          # Read-only, safe
    tool_search_runbook,    # Read-only, safe
    tool_restart_service,   # Requires approval if production
    tool_scale_resource,    # Requires approval
    tool_create_ticket,     # Safe (write, but non-destructive)
    tool_escalate,          # Safe (notification)
]

GUARDRAILS = {
    "max_iterations": 8,
    "max_cost_usd": 0.25,
    "approval_required": ["restart_service", "scale_resource"],
    "escalation_after_failures": 2
}
```

Não existe `delete_resource` nessa lista, nem como tool proibida. O que o agent não deve fazer fica fora do catálogo e fora das permissões da identidade dele. As regras do system prompt orientam o modelo, mas quem impede é o código que lê `GUARDRAILS`.

## O que pode dar errado

- **Agent em loop infinito**: sem `max_iterations`, o agent pode ficar chamando a mesma tool eternamente. Sempre defina um teto e monitore quantas iterações cada task consome na média.
- **Tool schema inchado**: cada tool definition consome tokens de input em toda iteração. A 150 tokens por tool, 20 tools somam 3000 tokens antes do agent fazer qualquer coisa. Conte os seus pelo campo `usage`.
- **Modelo errado pra task**: usar o modelo maior pra classificação simples é desperdício. Usar o menor pra raciocínio multi-step com muitas tools parecidas tende a aumentar os erros de seleção.
- **Retries sem backoff**: chamadas consecutivas sem delay vão bater em rate limit. Use exponential backoff com jitter, respeite o `Retry-After` e não some o seu retry ao do SDK, que já tenta de novo sozinho.
- **Falta de fallback humano**: em produção, o agent vai encontrar cenários que não estão no design. Se não tem caminho de escalação, ele vai inventar uma resposta ou ficar preso.
- **Custo inesperado**: uma task que deveria consumir 5 iterações pode consumir 10 se o agent se confundir. Budget caps por task evitam surpresas na fatura.

## O que levar pra segunda-feira

- Comece com escopo pequeno. Um agent que faz uma coisa bem vale mais do que um agent que tenta fazer tudo e erra metade.
- Tool design pesa mais do que parece. Tools idempotentes, com retornos informativos e descriptions claras.
- Modelo maior não é sempre melhor. Comece com o menor que passa nos seus testes e compare custo por tarefa concluída.
- Planning strategy depende da complexidade. ReAct pra 1-3 steps, plan-then-execute pra 4-8, hierarchical pra 10+.
- Design pra falha desde o dia 1. Retries, fallback humano, limits de iteração, observabilidade.

O próximo post entra num ponto que separa demo de sistema útil: **[memória, estado e consistência](/ai-agents-memoria-estado-e-consistencia/)**.

Se você quer entender como agents funcionam por baixo antes de projetar um, o post anterior cobre isso: [Como AI agents funcionam por dentro](/como-ai-agents-funcionam-por-dentro/). E se já quer ver esses conceitos aplicados como building blocks, o post sobre [padrões agentic](/padroes-agentic-os-building-blocks/) mapeia os design patterns mais comuns.

## Leitura complementar

- [How to Design an AI Agent](https://lnkd.in/dGUknFw3) (Neo Kim, System Design Newsletter)
- [Building effective agents (Anthropic)](https://www.anthropic.com/engineering/building-effective-agents)
- [Foundry Agent Service](https://learn.microsoft.com/azure/foundry/agents/overview)
