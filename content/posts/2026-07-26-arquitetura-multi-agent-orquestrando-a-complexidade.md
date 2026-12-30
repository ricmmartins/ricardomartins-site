---
slug: "arquitetura-multi-agent-orquestrando-a-complexidade"
aliases:
  - "/posts/arquitetura-multi-agent-orquestrando-a-complexidade/"
title: "Arquitetura multi-agent: orquestrando a complexidade"
description: "Quando um agent não basta. Como múltiplos agents colaboram, se comunicam e dividem trabalho, explicado como quem já desenhou microservices."
date: 2026-07-26T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Arquitetura
tags:
  - ai-engineering
  - multi-agent
  - orquestracao
  - arquitetura
series:
  - "AI por dentro: de tokens a agents"
---

Um agent sozinho é como aquele microserviço que nasceu pequeno e, de repente, quer resolver tudo. Funciona até certo ponto. Depois vira confusão. Quando a tarefa cresce, especialização ajuda.

Se você já migrou de monolito pra microservices, o raciocínio aqui vai soar familiar. As perguntas são quase as mesmas. Como eles se comunicam? Quem coordena? O que acontece quando um falha? Quanto custa essa coordenação?

## O mapa pro profissional de infra

| Conceito Multi-Agent | O que faz | Equivalente em infra |
|---------------------|-----------|---------------------|
| **Orchestrator** | Coordena agents, delega tarefas | API Gateway, Workflow engine |
| **Worker agent** | Executa tarefas específicas | Microserviço |
| **Message passing** | Comunicação entre agents | Message queue (Service Bus) |
| **Shared state** | Dados compartilhados entre agents | Database, Redis |
| **Handoff** | Transferir contexto entre agents | Request forwarding |
| **Supervisor** | Monitora e intervém quando algo falha | Kubernetes controller, watchdog |
| **Consensus** | Múltiplos agents comparam conclusões | Revisão por pares. Raft garante que os nós têm o mesmo dado, e aqui ninguém garante que a resposta está certa |

## Quando usar multi-agent

| Cenário | Single agent | Multi-agent |
|---------|-------------|-------------|
| Task de 3-5 steps num domínio | Ideal | Overkill |
| Task que cruza múltiplos domínios (DB + rede + app) | Fica confuso | Ideal |
| Task onde diferentes partes precisam de tools diferentes | Tools demais | Separação natural |
| Task onde você precisa de "second opinion" | Possível (reflection) | Ajuda se os agents usarem modelos ou fontes diferentes |
| Task com trabalho paralelizável | Limitado | Escala melhor |

Regra prática: se um agent já está carregando tools demais e você precisa explicar o mapa inteiro do mundo pra ele funcionar, provavelmente chegou a hora de quebrar em mais de um.

Existe um motivo que independe do modelo: permissão. Um agent que lê logs e outro que altera o cluster podem ter identidades diferentes, e aí um erro do primeiro não vira escrita em produção. Se as subtarefas dependem o tempo todo umas das outras, fique com um agent só. Cada divisão obriga alguém a resumir o que sabe pro próximo, e o detalhe que ficou de fora do resumo costuma ser o que faltava pro diagnóstico.

Os exemplos usam as funções `ask` e `obj` definidas em [padrões agentic](/padroes-agentic-os-building-blocks/).

## Topologias de multi-agent

### 1. Orchestrator-Workers (Hub and Spoke)

Um agent central coordena. Workers executam e reportam.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 274" style="width:100%;height:auto" role="img" aria-label="Topologia orchestrator-workers com um orquestrador e três agentes especialistas">
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<rect x="290" y="20" width="200" height="72" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="390" y="52.5" text-anchor="middle" font-size="14" font-weight="bold" fill="#111111">Orchestrator</text>
<text x="390" y="67.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">(coordena)</text>
<path d="M 340 92 V 128 H 110 V 164" stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)" />
<path d="M 390 92 V 164" stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)" />
<path d="M 440 92 V 128 H 670 V 164" stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)" />
<rect x="40" y="170" width="140" height="74" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="110" y="203.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">DB Agent</text>
<text x="110" y="218.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">5 tools</text>
<rect x="320" y="170" width="140" height="74" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="390" y="203.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Net Agent</text>
<text x="390" y="218.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">5 tools</text>
<rect x="600" y="170" width="140" height="74" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<text x="670" y="203.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">K8s Agent</text>
<text x="670" y="218.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">5 tools</text>
</g>
</svg>

```python
import json

STEP = obj(
    id={"type": "string"},
    task={"type": "string"},
    assigned_to={"type": "string", "enum": ["database", "network", "kubernetes"]},
    depends_on={"type": "array", "items": {"type": "string"}},
)
PLAN = obj(steps={"type": "array", "items": STEP})

class MultiAgentOrchestrator:
    def __init__(self, agents, max_plans=3, max_steps=8):
        # nome -> função(task, inputs) que devolve {"success": bool, "summary": str}
        self.agents = agents
        self.max_plans = max_plans
        self.max_steps = max_steps
    
    def run(self, task):
        done = {}
        executed = 0
        for _ in range(self.max_plans):
            for step in self.plan(task, done):
                if executed == self.max_steps:
                    return {"status": "escalated", "results": done}
                # O agent recebe só os resultados de que depende
                inputs = {dep: done[dep] for dep in step["depends_on"] if dep in done}
                result = self.agents[step["assigned_to"]](step["task"], inputs)
                executed += 1
                done[step["id"]] = {**step, "result": result}
                if not result["success"]:
                    break  # volta pro plan() com o que já se sabe
            else:
                return {"status": "ok", "answer": self.synthesize(task, done)}
        return {"status": "escalated", "results": done}
    
    def plan(self, task, done):
        steps = ask(
            "Você é o orquestrador. Decomponha a tarefa em steps.\n"
            "- database: PostgreSQL, MySQL, Cosmos DB\n"
            "- network: DNS, firewall, VPN, load balancers\n"
            "- kubernetes: AKS, pods, deployments\n"
            "Não repita o que já deu certo e use ids que ainda não aparecem em done.",
            json.dumps({"task": task, "done": done}, ensure_ascii=False),
            schema=PLAN,
        )["steps"]
        known = set(done)
        for step in steps:  # dependência só pode apontar pra trás
            if not set(step["depends_on"]) <= known:
                raise ValueError(f"dependência inválida no step {step['id']}")
            known.add(step["id"])
        return steps
    
    def synthesize(self, task, done):
        return ask("Responda usando só os resultados. Diga o que ficou sem verificar.",
                   json.dumps({"task": task, "results": done}, ensure_ascii=False))
```

**Prós**: controle centralizado, fácil de auditar, clara separação de responsabilidades.
**Contras**: orchestrator é single point of failure, overhead de coordenação.

O replanejamento abandona o plano atual e pede outro, porque alterar a lista no meio do `for` não muda o que já está sendo percorrido. O `max_steps` vale pra tarefa inteira. Se fosse por plano, cada replanejamento ganharia um orçamento novo.

### 2. Pipeline (Chain)

Agents em sequência. Output de um é input do próximo.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 165" style="width:100%;height:auto" role="img" aria-label="Pipeline de quatro estágios: collector, analyzer, planner e executor">
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<rect x="30" y="40" width="160" height="84" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="110" y="78.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Collector</text>
<text x="110" y="93.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">(gather)</text>
<line x1="196" y1="82" x2="246" y2="82" stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)" />
<rect x="240" y="40" width="160" height="84" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="320" y="78.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Analyzer</text>
<text x="320" y="93.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">(diagnose)</text>
<line x1="406" y1="82" x2="456" y2="82" stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)" />
<rect x="450" y="40" width="160" height="84" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<text x="530" y="78.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Planner</text>
<text x="530" y="93.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">(decide)</text>
<line x1="616" y1="82" x2="666" y2="82" stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)" />
<rect x="660" y="40" width="160" height="84" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="740" y="78.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Executor</text>
<text x="740" y="93.5" text-anchor="middle" font-size="10" font-weight="normal" fill="#555555">(act)</text>
</g>
</svg>

```python
READ_ONLY = {"collect_logs", "describe_resource"}
LOW_RISK = {"restart_deployment"}

def pipeline_agents(alert, collect, analyze, make_plan, approve, execute):
    # Stage 1: coletar. É consulta conhecida, não precisa de LLM
    context = collect(alert["resource"])
    if not context["complete"]:
        return {"status": "escalated", "reason": "coleta incompleta"}
    
    # Stage 2: analisar
    diagnosis = analyze(context)
    if not diagnosis["evidence"]:
        return {"status": "escalated", "reason": "diagnóstico sem evidência"}
    
    # Stage 3: planejar remediação: {"action": ..., "target": ...}
    plan = make_plan(diagnosis)
    
    # Stage 4: executar. O risco sai da ação, não da opinião do modelo
    if plan["action"] not in READ_ONLY | LOW_RISK:
        if not approve(plan):
            return {"status": "rejected", "plan": plan}
    return {"status": "ok", "result": execute(plan)}
```

**Prós**: simples de entender e debugar, cada stage é testável isoladamente.
**Contras**: a latência acumula e o erro propaga. Se a coleta perdeu um log, o Analyzer escreve um diagnóstico convincente com o que sobrou, e o Executor age em cima dele. Por isso cada stage precisa de uma checagem de saída.

O risco do plano fica em uma lista no código. Se o Planner pudesse declarar `"risk": "low"`, um erro dele, ou um texto malicioso dentro de um log, pularia a aprovação.

### 3. Debate / Consensus

Múltiplos agents analisam o mesmo problema e comparam conclusões. Isso não elimina alucinação, mas ajuda a expor discordâncias antes de alguém agir.

```python
import asyncio
import json
from openai import AsyncOpenAI

aclient = AsyncOpenAI(base_url=BASE_URL, api_key=async_token_provider)

async def aask(system, user, model="chat-prod"):
    response = await aclient.chat.completions.create(
        model=model,
        max_completion_tokens=2000,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
    )
    return response.choices[0].message.content

async def debate_pattern(question, analysts):
    """analysts: lista de (deployment, papel). Prefira modelos diferentes."""
    
    # Round 1: respostas independentes, em paralelo
    first = await asyncio.gather(*(
        aask(f"{role} Responda e cite a evidência.", question, model)
        for model, role in analysts
    ))
    
    # Round 2: cada agent vê as respostas dos outros e revisa
    revised = await asyncio.gather(*(
        aask(
            f"{role} Revise sua resposta. Só mude de posição se a evidência "
            "do colega for melhor, e diga qual foi.",
            json.dumps({"question": question, "yours": first[i],
                        "others": first[:i] + first[i + 1:]}, ensure_ascii=False),
            model,
        )
        for i, (model, role) in enumerate(analysts)
    ))
    
    # Round 3: sintetizar sem esconder a divergência
    return await aask(
        "Sintetize. Liste onde concordam, onde divergem e o que falta verificar.",
        json.dumps({"question": question, "answers": revised}, ensure_ascii=False),
    )
```

O `async_token_provider` vem de `azure.identity.aio`. Um provider síncrono no client assíncrono falha na primeira chamada.

**Quando usar**: decisões de alto risco (vai deletar dados? vai escalar incidente?). O debate serve melhor pra decidir se uma pessoa precisa olhar do que pra autorizar a ação. Se os três divergem, escale. Se concordam, você ainda tem três opiniões, que podem errar juntas porque leram a mesma evidência. Um `terraform plan` ou uma consulta ao banco valem mais que uma quarta opinião.

#### Análise de custo do Debate pattern

O Debate é um dos patterns mais caros. A conta, supondo uma pergunta com ~1700 tokens de contexto e respostas de ~500:

- **Round 1**: 3 agents × (1700 input + 500 output) = 6600 tokens
- **Round 2**: 3 agents × (3200 input [pergunta + três respostas] + 500 output) = 11.100 tokens
- **Round 3**: 1 síntese × (3200 input [pergunta + três revisões] + 600 output) = 3800 tokens
- **Total**: 21.500 tokens por questão, sendo 17.900 de input e 3600 de output

Com `gpt-5.4` Global Standard (US$2.50/1M input, US$15/1M output, preço de lista em dezembro de 2026), isso dá **~US$0.10 por questão** de debate. Uma chamada direta com os mesmos números custa ~US$0.012.

**Cerca de 8x mais caro**, e a latência é a de três chamadas em sequência, desde que cada round rode em paralelo. Tokens de raciocínio entram na conta como output e não estão aí. O valor é pequeno por questão, então o que pesa é onde você liga o pattern. Em 1000 alertas por dia são ~US$100. Nos cinco que pedem uma ação destrutiva, são centavos.

### 4. Supervisory (com escalação)

Um supervisor monitora workers e intervém quando necessário.

```python
class SupervisoryArchitecture:
    def __init__(self, attempt, assess, escalate, max_attempts=3):
        self.attempt = attempt      # worker: (task, guidance) -> resultado
        self.assess = assess        # supervisor: (task, resultado) -> avaliação
        self.escalate = escalate    # pessoa
        self.max_attempts = max_attempts
    
    def run(self, task):
        guidance = None
        for _ in range(self.max_attempts):
            result = self.attempt(task, guidance)
            assessment = self.assess(task, result)
            
            if assessment["action"] == "approve":
                return result
            if assessment["action"] != "retry_with_guidance":
                return self.escalate(task, result, assessment["reason"])
            guidance = assessment["guidance"]
        
        return self.escalate(task, result, "max_attempts_reached")
```

O supervisor só vale o custo se enxergar algo que o worker não enxerga: o resultado do teste, a métrica depois da ação, a política da empresa. Lendo só o texto do worker, ele aprova o que está bem escrito. Se o worker já executou alguma ação, a nova tentativa precisa saber disso, ou vai repetir.

Deixei de fora a opção de o supervisor assumir a tarefa. Nesse caso ninguém revisa o trabalho dele, justamente quando a situação já saiu do normal.

## Comunicação entre agents

### Message passing (structured)

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import uuid4

def now():
    return datetime.now(timezone.utc)

@dataclass(frozen=True)
class AgentMessage:
    sender: str
    receiver: str
    type: str  # "request", "response", "notification"
    content: dict
    correlation_id: str      # a tarefa inteira
    expires_at: datetime     # depois disso, ninguém espera a resposta
    hops: int = 0            # quantas vezes foi delegada
    message_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = field(default_factory=now)

# Exemplo de troca
msg1 = AgentMessage(
    sender="orchestrator",
    receiver="db_agent",
    type="request",
    content={"task": "Verificar replicação do PostgreSQL em db-prod-01"},
    correlation_id="incident-4821",
    expires_at=now() + timedelta(seconds=60),
)
```

Três campos existem por causa de falha. O `message_id` permite descartar duplicata, porque o Service Bus entrega pelo menos uma vez no modo peek-lock. O `expires_at` evita que um worker atrasado execute uma tarefa que o orchestrator já deu como perdida. O `hops` limita a delegação circular: recuse a mensagem acima de um teto.

### Shared blackboard

Todos os agents lêem e escrevem num "quadro" compartilhado.

```python
import asyncio
from datetime import datetime, timezone

class Conflict(Exception):
    pass

class Blackboard:
    def __init__(self):
        self.facts = {}  # chave -> valor com origem e versão
        self.lock = asyncio.Lock()
    
    async def write(self, agent_id, key, value, evidence, expected_version=0):
        """expected_version: a versão que o agent leu. 0 = ainda não existe."""
        async with self.lock:
            current = self.facts.get(key, {"version": 0})
            if current["version"] != expected_version:
                raise Conflict(f"{key} está na versão {current['version']}")
            self.facts[key] = {
                "value": value,
                "written_by": agent_id,
                "evidence": evidence,
                "version": expected_version + 1,
                "timestamp": datetime.now(timezone.utc),
            }
    
    async def read(self, key):
        async with self.lock:
            return self.facts.get(key)
```

O lock sozinho não resolve o problema principal. Sem a versão, dois agents escrevem diagnósticos diferentes na mesma chave e o último apaga o primeiro sem ninguém saber. O `Conflict` obriga o segundo a ler o que mudou. Esse exemplo funciona dentro de um processo. Com agents em pods diferentes, o estado vai pra um banco com a mesma regra, como mostrei no post de [memória e consistência](/ai-agents-memoria-estado-e-consistencia/).

O quadro também espalha erro. Se um agent grava "causa: vazamento de memória" como fato, os outros param de investigar. Grave a evidência junto e separe observação de hipótese.

## Failure modes e como lidar

| Failure mode | Causa | Mitigação |
|-------------|-------|-----------|
| Infinite delegation | Orchestrator delega de volta pro mesmo agent | Limite de profundidade na delegação |
| Contradictory outputs | Workers discordam | Consensus pattern ou supervisor como desempate |
| Context loss in handoff | Info se perde entre agents | Structured messages com contexto completo |
| Cascading failures | Worker falha, orchestrator falha ao lidar | Circuit breaker, timeout por agent |
| Cost explosion | Muitos agents × muitas iterações | Budget cap por task, early termination |

```python
import time
from enum import Enum

class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half-open"

class CircuitOpen(Exception):
    pass

class AgentCircuitBreaker:
    def __init__(self, failure_threshold=3, reset_timeout=60, clock=time.monotonic):
        self.failures = 0
        self.threshold = failure_threshold
        self.state = CircuitState.CLOSED
        self.opened_at = 0.0
        self.reset_timeout = reset_timeout
        self.clock = clock
    
    def call(self, run, task):
        if self.state == CircuitState.HALF_OPEN:
            raise CircuitOpen("já existe uma chamada de teste em andamento")
        if self.state == CircuitState.OPEN:
            if self.clock() - self.opened_at < self.reset_timeout:
                raise CircuitOpen("agent indisponível")
            self.state = CircuitState.HALF_OPEN  # libera uma chamada só
        
        try:
            result = run(task)
        except Exception:
            self.failures += 1
            if self.state == CircuitState.HALF_OPEN or self.failures >= self.threshold:
                self.state = CircuitState.OPEN
                self.opened_at = self.clock()
            raise
        self.failures = 0
        self.state = CircuitState.CLOSED
        return result
```

Conte só falhas da dependência, como timeout, 429 e 5xx. Uma tarefa com argumento inválido também levanta exceção, e três delas abririam o circuito de um agent saudável. O inverso é mais perigoso: resposta vaga ou errada não gera exceção, e o breaker nunca abre. Com threads, proteja a troca de estado com um lock.

## Custo e latência de multi-agent

Dá pra estimar pela contagem de chamadas. Um agent sozinho faz uma chamada por iteração do loop. Chame de *k* o número médio de iterações de cada worker:

| Topologia | Chamadas ao modelo | Latência |
|-----------|--------------------|----------|
| Single agent | k | k em sequência |
| Orchestrator + 2 workers | 2k + 2 (planejar e consolidar) | 2k + 2 em sequência, ou k + 2 com os workers em paralelo |
| Pipeline 4 stages | A soma das iterações de cada stage que usa LLM | A mesma soma, porque nada roda em paralelo |
| Debate 3 agents | 7 | 3 rounds |
| Supervisor + worker | k + 1 por tentativa | Tudo em sequência |

A versão anterior desta tabela trazia multiplicadores fixos. Eles saíram porque chamada não é custo. Dividir a tarefa também encurta o histórico: um agent com 10 iterações reenvia tudo a cada volta, e dois com 5 reenviam bem menos. Em alguns casos a divisão sai mais barata. Meça tokens por tarefa concluída nas duas versões, com os mesmos casos, antes de decidir.

Pra tarefa simples de 3 passos, um single agent com boas tools quase sempre ganha no custo e na latência.

## O que pode dar errado

- **Deadlock entre agents**: agent A espera resultado de agent B que espera resultado de agent A. Em topologias com comunicação bidirecional, defina timeouts e direcionalidade clara.
- **Custo em cascata**: cada agent que falha e retenta multiplica o custo. Com 3 workers e 2 retries cada, no pior caso são 9 chamadas em vez de 3. Some os retries do SDK, que já tenta de novo sozinho, e deixe o retry em uma camada só.
- **Degradação silenciosa**: um agent retorna resposta vaga ou genérica em vez de falhar. O orchestrator aceita e continua. Implemente validação de qualidade no resultado de cada worker.
- **Contexto perdido entre agents**: cada agent vê só o que o orchestrator repassa. Se o orchestrator não passa contexto suficiente, o worker produz resultado incompleto. Projete a interface entre agents com a mesma disciplina que você projetaria uma API.
- **Consenso falso no debate**: 3 agents concordam com a mesma resposta errada porque usam o mesmo modelo com vieses similares. Considere usar modelos diferentes para cada agent, ou validação determinística do resultado.

## O que levar pra segunda-feira

- Multi-agent lembra microservices pra AI. Os trade-offs também lembram: mais flexibilidade, mais coordenação, mais pontos de falha.
- Orchestrator-Workers é o ponto de partida mais natural porque dá controle e ainda fica auditável.
- Pipeline funciona bem quando as etapas são claras e cada saída vira a entrada da próxima.
- Debate ou consensus só vale o custo quando a decisão tem impacto alto mesmo.
- Failure modes são concretos. Circuit breakers, timeouts e budgets não são detalhe.
- O custo sobe rápido. 3 agents com 5 iterações cada já viram 15 chamadas antes de você perceber.

No próximo post, vamos falar de **[MCP (Model Context Protocol)](/como-mcp-funciona-o-protocolo-que-conecta-agents-ao-mundo/)**: o protocolo que padroniza como agents se conectam a ferramentas e dados externos. Se você quer a base teórica dos patterns usados aqui, veja [padrões agentic: os building blocks](/padroes-agentic-os-building-blocks/).

## Leitura complementar

- [Multi-Agent Architecture Explained](https://lnkd.in/dAM4u9Si) (Neo Kim, System Design Newsletter)
- [Microsoft Agent Framework](https://learn.microsoft.com/agent-framework/overview/), sucessor do AutoGen e do Semantic Kernel. O repositório do AutoGen [foi arquivado](https://github.com/microsoft/autogen) e não é indicado pra projeto novo
- [AI agent orchestration patterns (Azure Architecture Center)](https://learn.microsoft.com/azure/architecture/ai-ml/guide/ai-agent-design-patterns)
- [CrewAI: Framework for orchestrating role-playing AI agents](https://www.crewai.com/)
