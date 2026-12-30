---
slug: "watchdog-agente-autonomia-decisao-guardrails"
translationKey: "agentic-watchdog-decision-autonomy-guardrails"
title: "De Script a Agente: Dando Autonomia de Decisão ao Watchdog"
description: "Adicionando uma camada de raciocínio ao watchdog 429 para distinguir um spike benigno de batch de um agente descontrolado, com guardrails explícitos."
date: 2026-07-14T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - agentes-ia
  - azure-openai
  - mcp
  - guardrails
  - sre
  - alert-fatigue
series:
  - "MCP Agentes e Infraestrutura"
---

No post anterior, o watchdog de quota do Azure OpenAI era um script com `if pct_of_tpm > 0.8: alert`. Funciona, mas carrega um problema que qualquer pessoa que já configurou alerta de monitoramento conhece de cor: threshold fixo não entende contexto. Um batch job que consome 90% de TPM por 10 minutos toda sexta à noite e depois volta ao normal é, para o script, o mesmo evento que algum agent solto no ambiente entrando em loop e queimando tokens sem parar. Os dois cruzam o mesmo threshold; só um deles merece acordar alguém.

Este post é sobre fechar essa lacuna: dar ao watchdog uma camada de raciocínio, sem abrir mão de nenhum dos guardrails que já definimos.

**tl;dr:** O poller continua determinístico. O modelo só entra quando o threshold é cruzado e decide apenas a prioridade do alerta usando histórico, sem permissão para agir no recurso.

## O que muda (e o que não muda)

O que **não** muda: o servidor continua apenas lendo telemetria e apenas escrevendo em canais de notificação. Nenhuma nova tool para agir sobre o recurso. Essa fronteira estava certa no post 2 e continua certa agora. Dar autonomia sobre *como alertar* é uma coisa; dar autonomia para *agir no recurso de produção* é outra completamente diferente, e eu não recomendaria a segunda sem um nível de maturidade operacional bem maior do que dois posts de blog conseguem garantir.

O que muda é o que acontece entre detectar o threshold e decidir a resposta. Duas novas tools entram no servidor:

```python
from collections import defaultdict
from datetime import timedelta
from typing import Literal

import httpx


@mcp.tool()
def get_token_usage_history(deployment_name: str, days_back: int = 30) -> dict[str, object]:
    """Returns the deployment's consumption pattern over the last N days (7 to 30),
    as average TPM in 5-minute bins, grouped by UTC day of week and hour.
    samples is the number of distinct days behind each bucket."""
    _validate_deployment_name(deployment_name)  # a mesma validação do post 2
    if not 7 <= days_back <= 30:
        raise ValueError("days_back must be between 7 and 30")
    response = _get_metrics_client().query_resource(
        resource_uri=OPENAI_RESOURCE_ID,
        metric_names=["TokenTransaction"],
        timespan=timedelta(days=days_back),
        granularity=timedelta(minutes=5),
        aggregations=["Total"],
        filter=f"ModelDeploymentName eq '{deployment_name}'",
    )
    peaks: dict[str, dict] = defaultdict(dict)  # bucket -> {dia: pico}
    for series in response.metrics[0].timeseries:
        for point in series.data:
            bucket = point.timestamp.strftime("%a-%H")
            day = point.timestamp.date()
            tpm = (point.total or 0) / 5
            peaks[bucket][day] = max(tpm, peaks[bucket].get(day, 0))
    return {
        "unit": "peak 5-minute average TPM per day, UTC",
        "pattern": {
            bucket: {
                "typical": round(sum(days.values()) / len(days)),
                "max": round(max(days.values())),
                "samples": len(days),
            }
            for bucket, days in peaks.items()
        },
    }


@mcp.tool()
def send_priority_alert(message: str, priority: Literal["info", "warning", "urgent"]) -> str:
    """Posts an alert to the right notification path for its priority."""
    webhook_url = {
        "info": SLACK_INFO_WEBHOOK_URL,
        "warning": SLACK_INFO_WEBHOOK_URL,
        "urgent": SLACK_URGENT_WEBHOOK_URL,
    }[priority]
    prefix = {
        "info": "ℹ️",
        "warning": "⚠️",
        "urgent": f"🚨 <!subteam^{ONCALL_SLACK_GROUP_ID}>",
    }[priority]
    response = httpx.post(webhook_url, json={"text": f"{prefix} {message}"}, timeout=10.0)
    response.raise_for_status()
    return "sent"
```

(`mcp` aqui é a mesma instância de `FastMCP` criada no post 2: essas duas tools entram no mesmo servidor `watchdog429`, não em um servidor separado.)

Fixe as versões: `pip install "mcp<2" "azure-monitor-query<2"`. No `mcp` 2.x, `FastMCP` virou `MCPServer`, e o `azure-monitor-query` 2.0 removeu o `MetricsQueryClient`. O substituto, `azure-monitor-querymetrics`, usa uma [API em lote que exige `Monitoring Reader` na assinatura inteira](https://learn.microsoft.com/azure/azure-monitor/metrics/migrate-to-batch-api). Pra vigiar uma conta só, ficar na 1.x mantém a permissão restrita a ela, ao custo de depender de uma versão que não evolui mais.

O intervalo de 5 minutos é proposital. Com total por hora, um pico de 10 minutos a 90% vira uma média horária perto de 15% e desaparece da linha de base. E comparar total por hora com um limite por minuto é comparar unidades diferentes.

A primeira dá ao agent uma linha de base para comparação: "isso já aconteceu neste mesmo horário antes?" A segunda separa o ato de notificar do nível de urgência: a camada de raciocínio decide a prioridade, e a tool só publica no destino correspondente. A menção usa o ID do grupo (`<!subteam^ID>`) porque um `@oncall-ai` escrito no texto de um webhook aparece como texto e não notifica ninguém. Mensagem no Slack também não acorda quem está dormindo: se `urgent` significa acordar alguém, esse destino precisa ser a sua ferramenta de plantão.

## Onde o modelo entra (e onde não entra)

Um detalhe operacional que faz toda a diferença neste desenho: **o modelo não roda a cada minuto**. O script determinístico do post 2 continua sendo o poller. Ele roda no cron, uma vez por minuto, a custo zero de LLM, e só aciona o agent quando o threshold é cruzado. Uma execução do agent são pelo menos duas chamadas de modelo: uma que pede o histórico e outra que decide e envia o alerta. Colocar um LLM no loop em toda iteração de monitoramento é gastar dinheiro em um caminho que, na esmagadora maioria do tempo, não precisa de raciocínio algum. Só vale pagar o custo da chamada de modelo nos minutos em que o threshold realmente foi cruzado.

```
 cron (1x/min, zero LLM cost)
       │
       ▼
 get_token_usage_trend > 0.8 ?  ──no──▶  exit until next minute
       │ yes
       ▼
 alerted in the last 10 min ?  ──yes──▶  exit (cooldown)
       │ no
       ▼
 invoke the agent (2+ model calls)
       │
       ▼
 get_token_usage_history + reasoning
       │
       ▼
 send_priority_alert(priority = info | warning | urgent)
```

O system prompt do agent continua pequeno e direto: ele não precisa de muito mais do que isto:

```
You are an Azure OpenAI quota watchdog. You were triggered because TPM
consumption passed 80%. Your only decision is the alert's priority
level: info, warning, or urgent.

The user message brings the deployment, the current TPM, the limit, the last
10 minutes of TPM and the current UTC time. Use get_token_usage_history to
compare it against the same UTC day of week and hour in the last 30 days.

- If the bucket has fewer than 3 samples, history is not evidence: do not use info.
- If the current pattern is consistent with past spikes at this same time: info.
- If it's an unprecedented spike but the curve is leveling off: warning.
- If it's an unprecedented spike AND the curve keeps climbing fast: urgent.

You have no tool that can act on the deployment. Your only possible
output is calling send_priority_alert exactly once.
```

Repare na última linha: ela existe para reforçar, no próprio prompt, o limite que já está embutido na arquitetura. É redundância intencional: o guardrail real é a ausência da tool; o prompt é só a segunda camada.

O "exactly once" do prompt também precisa de reforço no código, porque o modelo pode errar pros dois lados. O host conta as chamadas a `send_priority_alert`: recusa a segunda e, se o agent terminar, falhar ou estourar o tempo sem ter enviado nada, manda o alerta fixo do post 2. Isso importa mais do que parece. O watchdog dispara quando a quota está acabando, e se o agent usar o mesmo deployment que ele vigia, a chamada dele vai levar 429 na hora em que o alerta é necessário. Use um deployment separado, com quota própria.

**Onde isso roda de verdade**: o cron do post 2 e a etapa condicional de invocar o modelo cabem tranquilamente em um Azure Container Apps Job com trigger agendado para uma vez por minuto: ele sobe um container Python, executa `get_token_usage_trend`, decide se vai invocar o modelo e encerra. Como cada execução começa do zero, o cooldown e a contagem de alertas precisam ficar fora do container, por exemplo em um blob ou uma tabela. Nada de servidor permanentemente ligado, nada de VM para manter. A managed identity do job (`azurerm_user_assigned_identity` + um `azurerm_role_assignment` com a role `Monitoring Reader` na Cognitive Services account, mais `Cognitive Services OpenAI User` pra chamar o modelo) substitui qualquer API key fixa; o Terraform completo está no repositório companion da série.

## Dois cenários lado a lado

**Cenário A**: sexta, 23h, TPM em 87%. O agent chama `get_token_usage_history` e vê que esse mesmo deployment bateu 80-90% nesse horário nas últimas quatro sextas. Decisão: `info`. Uma mensagem no canal, sem menção, sem page.

**Cenário B**: terça-feira aleatória, 14h, TPM em 84% e subindo rápido nos últimos três minutos. O agent consulta o histórico, não encontra nenhum padrão parecido para esse dia da semana ou horário, e a curva não mostra sinal de estabilização. Decisão: `urgent`. Mesma tool, prioridade diferente, e desta vez alguém realmente recebe page.

Um fechamento de mês não seria reconhecido assim. Trinta dias contêm no máximo um ou dois fechamentos, eles caem em dias da semana diferentes, e o Azure Monitor [guarda métricas de plataforma por 93 dias](https://learn.microsoft.com/azure/azure-monitor/metrics/data-platform-metrics). Pra evento mensal, passe um calendário de cargas conhecidas junto do histórico, ou exporte as métricas e guarde por mais tempo.

A diferença entre os dois cenários não estava em nenhum threshold fixo. Estava em comparar o presente com o histórico, que é exatamente o tipo de julgamento que um `if` simples não lida bem e que um agent lida razoavelmente bem, desde que as tools certas estejam disponíveis.

## Os guardrails extras que esta etapa exige

Dar autonomia de decisão, ainda que só sobre o nível do alerta, abre uma categoria nova de risco que o script puro não tinha: o alerta com a prioridade errada. Um agent mal calibrado pode alertar demais (tudo vira `urgent` e o time aprende a ignorar) ou alertar de menos (um incidente real é classificado como `info` porque o histórico coincidiu por acaso). Três coisas resolvem a maior parte disso.

Primeiro, um rate limit no próprio alerta: no máximo N chamadas para `send_priority_alert` por hora, independentemente do que o agent decidir, para impedir que uma reavaliação a cada minuto vire uma enxurrada. Deixe `urgent` fora desse teto ou com um teto próprio, senão uma sequência de avisos sem importância bloqueia o que interessa. E, durante o cooldown, uma piora clara (de 80% pra 95%, por exemplo) deve furar a espera. Segundo, registrar cada decisão com os sinais usados na classificação e uma justificativa curta para auditoria, não o texto bruto do raciocínio interno. É isso que permite, num retro depois de um incidente, responder "por que isso foi classificado como info" sem chute. Terceiro, revisão humana periódica das decisões classificadas como `info`: não para aprovar uma a uma em tempo real, o que destruiria o benefício da automação, mas para auditar em lote, semanalmente, se o padrão de classificação continua fazendo sentido.

Há também um risco que o histórico cria sozinho. Um agent em loop toda terça à tarde, se ninguém corrigir, vira padrão em três semanas e passa a sair como `info`. Histórico diz que algo é recorrente, e não que é aceitável. Um teto determinístico, como "acima de 95% nunca é `info`", cobre esse caso sem depender do modelo.

E faça a pergunta incômoda antes de colocar isso em produção: com esse histórico em mãos, "o pico atual passa de 1,2 vez o máximo do mesmo horário?" cabe em um `if`. Rode essa regra em paralelo por algumas semanas. O modelo se paga se acertar casos que a regra erra, ou se a explicação que ele escreve economizar tempo do plantão.

Vale notar uma diferença em relação ao risco do post 1: lá, os dados que alimentavam o raciocínio do agent vinham de fora (logs, que podem ser adulterados). Aqui, a entrada são métricas numéricas do próprio Azure Monitor. A superfície de prompt injection é praticamente inexistente, porque não há texto arbitrário de terceiros entrando no contexto. Nem todo agent tem o mesmo perfil de risco, e vale mapear isso caso a caso em vez de aplicar o mesmo checklist para tudo.

## Próximo da série

1. ✅ MCP e agents: o 101
2. ✅ O watchdog 429 determinístico
3. ✅ Este post: dando autonomia de decisão com guardrails
4. Times de agents na prática: um orquestrador combinando o diagnóstico de AKS do post 1 com este watchdog, para correlacionar automaticamente "o consumo de tokens disparou" com "houve deploy recente no cluster"
5. Governança base para agents no Microsoft Foundry

O próximo passo natural é parar de tratar esses dois agents como projetos isolados e ver o que acontece quando um orquestrador enxerga os dois ao mesmo tempo. É exatamente o ponto em que "time de agents" deixa de ser conceito de slide e vira uma ferramenta real de debugging.

---

*Este é o post 3 da série "MCP, Agentes e Times de Agentes para Engenheiros de Infraestrutura":*

1. [MCP e Agentes 101](/mcp-e-agentes-101-para-engenheiros-de-infra/)
2. [O Watchdog 429 Determinístico](/watchdog-429-deterministico-azure-openai/)
3. **[De Script a Agente](/watchdog-agente-autonomia-decisao-guardrails/)**
4. [Orquestração Multi-Agentes](/orquestracao-multi-agentes-aks-openai-correlacao/)
5. [Governança no Microsoft Foundry](/governanca-agentes-microsoft-foundry/)

*Repositório companion: [agentic-infra-handbook](https://github.com/ricmmartins/agentic-infra-handbook)*

*Read this post in [English](https://rmmartins.com/2026/07/14/agentic-watchdog-decision-autonomy-guardrails/).*
