---
slug: "context-engineering-a-arte-de-alimentar-llms"
aliases:
  - "/posts/context-engineering-a-arte-de-alimentar-llms/"
title: "Context engineering: a arte de alimentar LLMs"
description: "System prompts, few-shot examples, retrieval context, tool definitions. Como montar o input perfeito pra um LLM, explicado como quem monta payloads de API."
date: 2026-07-05T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Arquitetura
tags:
  - ai-engineering
  - context-engineering
  - prompts
  - llm
series:
  - "AI por dentro: de tokens a agents"
translationKey: "context-engineering-the-art-of-feeding-llms"
---

Você monta um pipeline de RAG, conecta no Azure OpenAI, e as respostas saem meia-boca. Genéricas. Às vezes o modelo ignora o contexto. Às vezes inventa. O modelo pode ser ótimo, mas a forma como você monta o input pesa muito no resultado.

Context engineering é a disciplina de montar esse input de forma que o modelo entregue o que você precisa. Na prática, é trabalho de estrutura, constraints e trade-offs.

**tl;dr:** Context engineering é montar o payload do LLM com disciplina: system prompt claro, few-shot enxuto, RAG bem formatado e orçamento de tokens controlado. Se o input é ruim, modelo bom também responde mal.

## O mapa pro profissional de infra

| Conceito | O que faz | Equivalente em infra |
|----------|-----------|---------------------|
| **System prompt** | Instruções persistentes pro modelo | Arquivo de configuração do serviço |
| **User message** | Input do usuário | O request HTTP |
| **Context window** | Espaço total disponível pra input + output | RAM do processo |
| **Few-shot examples** | Exemplos do formato desejado | Templates de resposta |
| **Tool definitions** | Funções que o modelo pode chamar | API contracts/OpenAPI specs |
| **Retrieval context** | Docs buscados via RAG | Dados do database no response |
| **Token budget** | Quanto espaço cada parte ocupa | Capacity planning |

## A anatomia de um request pra LLM

Todo request pra um LLM chat é um array de messages. Cada message tem um role e um content. A ordem importa.

```json
{
  "messages": [
    {"role": "system", "content": "...instruções do sistema..."},
    {"role": "user", "content": "primeira mensagem do user"},
    {"role": "assistant", "content": "resposta anterior do modelo"},
    {"role": "user", "content": "segunda mensagem do user"},
    {"role": "user", "content": "...com contexto RAG injetado..."}
  ],
  "max_completion_tokens": 2000
}
```

Se o seu exemplo antigo tinha `max_tokens` e `temperature`, cuidado na migração. Os modelos de raciocínio do Azure OpenAI, como a família GPT-5, não aceitam nenhum dos dois na Chat Completions. O limite passa a ser `max_completion_tokens`, e ele conta também os tokens de raciocínio, que você paga e não vê. Com um limite apertado, o modelo pode gastar tudo pensando e devolver a resposta vazia, com `finish_reason: "length"`.

Pensa nisso como montar o body de um POST request. A estrutura do payload determina o que o serviço retorna.

## Token budget: capacity planning do contexto

O context window é finito. O GPT-4o tem 128K tokens. O `gpt-5.4-mini` tem 400K, separados em até 272K de input e 128K de output, e o `gpt-5.4` passa de 1 milhão. Isso não significa que você deve usar tudo. Input tokens custam dinheiro e aumentam latência, porque o modelo processa o prompt inteiro antes de gerar o primeiro token. E janela maior não garante que o modelo ache a informação: detalhe importante perdido no meio de muito texto irrelevante tende a pesar menos na resposta.

Uma divisão pra começar, com uma janela de 128K:

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 190" width="100%" role="img" aria-labelledby="context-window-title">
<title id="context-window-title">Divisão do context window</title>
<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<rect x="20" y="20" width="870" height="140" rx="8" fill="#f5f5f5" stroke="#666666" stroke-width="2" />
<text x="420" y="46" text-anchor="middle" font-size="14" font-weight="bold" fill="#1f1f1f">Context Window (128K tokens)</text>
<rect x="40" y="68" width="180" height="62" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="130" y="95.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1f1f1f">System prompt</text>
<text x="130" y="110.5" text-anchor="middle" font-size="10" fill="#555555">500-2000</text>
<rect x="250" y="68" width="180" height="62" rx="6" fill="#f5f5f5" stroke="#666666" stroke-width="2" />
<text x="340" y="95.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1f1f1f">Histórico</text>
<text x="340" y="110.5" text-anchor="middle" font-size="10" fill="#555555">variável</text>
<rect x="460" y="68" width="180" height="62" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<text x="550" y="95.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1f1f1f">RAG docs</text>
<text x="550" y="110.5" text-anchor="middle" font-size="10" fill="#555555">2K-10K</text>
<rect x="670" y="68" width="190" height="62" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="765" y="95.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1f1f1f">Output reserved</text>
<text x="765" y="110.5" text-anchor="middle" font-size="10" fill="#555555">2K-4K</text>
</g>
</svg>

Na prática, muita aplicação séria roda bem abaixo do teto. Quando você tenta ocupar a janela inteira, custo e latência sobem rápido e o ganho de qualidade nem sempre acompanha. O histórico é a fatia que cresce sozinha: na Chat Completions, cada turno reenvia todos os anteriores. Defina cedo quando cortar ou resumir, senão quem decide é o erro de contexto excedido.

### Fazendo capacity planning

```python
import json
import tiktoken

# Aproximação do que cada mensagem gasta com role e delimitadores
OVERHEAD_MSG = 4

def calcular_budget(system_prompt, historico, rag_chunks, tools=(), max_output=2000,
                    limite_input=272_000, max_output_modelo=128_000):
    """Estima o uso do contexto. O número que vale é o usage da resposta."""
    enc = tiktoken.get_encoding("o200k_base")

    def contar(texto):
        return len(enc.encode(texto))

    partes = {
        "System prompt": contar(system_prompt) + OVERHEAD_MSG,
        "Histórico": sum(contar(m["content"]) + OVERHEAD_MSG for m in historico),
        "RAG": sum(contar(c) for c in rag_chunks),
        "Tools": sum(contar(json.dumps(t, ensure_ascii=False)) for t in tools),
    }
    total = sum(partes.values())

    for nome, tokens in partes.items():
        print(f"{nome:<14} {tokens:>8,} ({tokens/limite_input*100:.1f}%)")
    print(f"{'Input':<14} {total:>8,} / {limite_input:,}")
    print(f"{'Output':<14} {max_output:>8,} / {max_output_modelo:,}")

    if total > limite_input or max_output > max_output_modelo:
        print("OVERFLOW: precisa reduzir contexto ou output")

    return total
```

Pra modelo muito novo, o tiktoken pode ainda não conhecer o nome, por isso o código pede o encoding direto. Trate o resultado como estimativa e compare com o `usage.prompt_tokens` que a API devolve. Diferença grande quase sempre é tool definition ou imagem que ficou fora da conta.

## System prompt: a configuração do serviço

O system prompt é a parte mais importante e mais negligenciada. É onde você define persona, constraints, formato de output, e regras de segurança.

### Princípios de um bom system prompt

**1. Seja específico sobre o papel**

```
Ruim:  "Você é um assistente útil."
Bom:   "Você é um assistente técnico pra engenheiros de infraestrutura 
        na empresa Acme. Responda perguntas sobre nossos runbooks e 
        procedimentos operacionais. Se a informação não estiver nos 
        documentos fornecidos, diga claramente que não encontrou."
```

**2. Defina constraints explícitas**

```
- Responda APENAS com base nos documentos fornecidos no contexto.
- Se não encontrar a informação, responda: "Não encontrei essa informação nos runbooks disponíveis."
- Nunca invente procedimentos ou comandos.
- Inclua o nome do documento fonte na resposta.
- Formato: resposta direta, depois os passos se aplicável.
```

**3. Dê exemplos do formato desejado (few-shot)**

```
Exemplo:
Pergunta: "Como reiniciar o serviço de DNS?"
Resposta: Segundo o runbook NET-007 (DNS Management), o procedimento é:
1. Conectar ao servidor ns1.acme.corp via SSH
2. Executar: sudo systemctl restart named
3. Verificar: dig @localhost acme.corp
Se o serviço não subir, escalar para L3 conforme SOP-001.
```

**4. Lide com edge cases**

```
Se o usuário pedir algo que envolve acesso root ou mudanças em produção:
- Confirme que ele tem aprovação no change management
- Inclua o aviso: "Este procedimento requer change request aprovado"
```

## Few-shot examples: mostrando em vez de explicando

Ao invés de descrever o formato de output em palavras, mostre exemplos. O modelo aprende padrões muito bem dessa forma.

```json
{
  "messages": [
    {"role": "system", "content": "Classifique tickets de suporte em categorias."},
    {"role": "user", "content": "Não consigo acessar o VPN desde ontem"},
    {"role": "assistant", "content": "{\"categoria\": \"rede\", \"prioridade\": \"alta\", \"componente\": \"vpn\"}"},
    {"role": "user", "content": "Preciso de mais espaço no meu home directory"},
    {"role": "assistant", "content": "{\"categoria\": \"storage\", \"prioridade\": \"baixa\", \"componente\": \"nfs\"}"},
    {"role": "user", "content": "O Jenkins não está buildando, erro de permissão no Docker socket"}
  ]
}
```

Comece com dois ou três exemplos e só aumente se a sua avaliação melhorar, porque cada um é cobrado em todo request. Mais importante que a quantidade é a variedade. Se todos os exemplos têm a mesma categoria ou prioridade, o modelo tende a repetir esse valor. Inclua pelo menos um caso ambíguo, daqueles em que você sabe que ele erra.

## Retrieval context: o que mandar e como

Quando você implementa RAG, os chunks recuperados viram parte do context. A forma como você formata esses chunks importa.

### Formato ruim

```
Contexto: failover postgresql verificar replicação select pg_last_wal_receive_lsn executar pg_promote no standby atualizar dns apontar pra novo primário verificar conexões de aplicação
```

### Formato bom

```
--- Documento: DR-003 - Failover PostgreSQL (atualizado: 2024-11-15) ---

Pré-requisitos:
- Replicação streaming ativa (verificar com pg_stat_replication)
- Standby com lag < 1MB

Procedimento:
1. Verificar que o primário está realmente indisponível (não é só rede)
2. No standby: SELECT pg_promote();
3. Atualizar DNS: db-primary.acme.corp → IP do novo primário
4. Verificar conexões: SELECT count(*) FROM pg_stat_activity;

Rollback: se o primário original voltar, ele entra como standby via pg_rewind.

---
```

Estrutura clara, metadata (nome do doc, data), formatação que o modelo consegue parsear. O modelo entende melhor quando o contexto é bem organizado. E a data e o nome do documento deixam você cobrar a fonte na resposta e descobrir qual chunk causou um erro.

Um cuidado: delimitador ajuda a separar, mas não é barreira de segurança. Se um documento recuperado trouxer uma instrução escrita por alguém mal-intencionado, o modelo pode obedecer. Permissão pra executar ação tem que ser checada no código, fora do prompt.

## Tool definitions: dando mãos ao modelo

Function calling (ou tool use) permite que o modelo "chame funções" em vez de só gerar texto. Você define ferramentas disponíveis e o modelo decide quando e como usá-las.

```json
{
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "get_server_status",
        "description": "Retorna o status atual de um servidor pelo hostname",
        "parameters": {
          "type": "object",
          "properties": {
            "hostname": {
              "type": "string",
              "description": "Nome do servidor (ex: web-prod-01)"
            }
          },
          "required": ["hostname"]
        }
      }
    },
    {
      "type": "function",
      "function": {
        "name": "create_incident",
        "description": "Cria um incidente no PagerDuty",
        "parameters": {
          "type": "object",
          "properties": {
            "severity": {"type": "string", "enum": ["P1", "P2", "P3", "P4"]},
            "title": {"type": "string"},
            "service": {"type": "string"}
          },
          "required": ["severity", "title", "service"]
        }
      }
    }
  ]
}
```

Cada tool definition consome tokens do context window. As duas acima somam por volta de 140 tokens em JSON. Com 20 tools de descrição mais caprichada, são alguns milhares de tokens em todo request, só de definições. Isso é capacity planning: quanto mais ferramentas você dá ao modelo, menos espaço sobra pra contexto e output. O outro custo é de escolha: tools com descrições parecidas fazem o modelo chamar a errada, e isso acontece bem antes de a janela encher.

## Técnicas avançadas

### Decomposição explícita

Pra tarefa difícil, peça etapas observáveis, checklist ou diagnóstico estruturado. Melhor isso do que pedir o "raciocínio interno" do modelo. Você ganha respostas mais auditáveis e costuma melhorar a consistência.

```
System prompt:
"Ao analisar problemas de infraestrutura, responda em três blocos:
1. hipóteses prováveis
2. evidências que confirmam ou derrubam cada hipótese
3. recomendação final"
```

### Output estruturado

Quando precisa parsear a resposta programaticamente:

```bash
curl -X POST "$AZURE_OPENAI_ENDPOINT/openai/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "api-key: $AZURE_OPENAI_KEY" \
  -d '{
    "model": "gpt-5.4-mini",
    "messages": [
      {"role": "system", "content": "Analise o log e classifique o incidente."},
      {"role": "user", "content": "Error: OOMKilled pod api-server-7f8d9 in namespace production. Memory limit 512Mi exceeded."}
    ],
    "max_completion_tokens": 2000,
    "response_format": {
      "type": "json_schema",
      "json_schema": {
        "name": "incident",
        "strict": true,
        "schema": {
          "type": "object",
          "properties": {
            "severity": {"type": "string", "enum": ["low", "medium", "high"]},
            "component": {"type": "string"},
            "root_cause": {"type": "string"},
            "action": {"type": "string"}
          },
          "required": ["severity", "component", "root_cause", "action"],
          "additionalProperties": false
        }
      }
    }
  }'
```

O `model` é o nome do seu deployment. O conteúdo da resposta vem neste formato:
```json
{
  "severity": "high",
  "component": "api-server",
  "root_cause": "Pod excedeu memory limit de 512Mi",
  "action": "Aumentar memory limit ou investigar memory leak"
}
```

Com `json_schema` e `strict: true`, os campos e tipos seguem o schema. O modo antigo, `json_object`, só garante JSON válido: o campo pode vir com outro nome e seu parser quebra do mesmo jeito. Nos dois casos sobram duas falhas pra tratar: resposta cortada pelo limite de tokens, que chega como JSON incompleto, e recusa do modelo, que vem no campo `refusal`. E schema garante forma, não verdade. Um `root_cause` errado passa na validação sem reclamar.

### Prompt caching

Modelos recentes suportam caching do prefixo do prompt. Se system prompt, tool definitions e o começo do histórico ficam iguais entre requests, o serviço reaproveita os cálculos que já fez pra esses tokens. Isso reduz latência e custo, sem mudar a resposta.

```
Request 1: [system_prompt + tools + user_msg_1] → cache miss (processa tudo)
Request 2: [system_prompt + tools + user_msg_2] → cache hit no prefix (processa o que vem depois do prefixo)
```

No Azure OpenAI ele já vem ligado nos modelos suportados, mas só entra em ação com prompt de pelo menos 1.024 tokens e com os primeiros 1.024 idênticos. Duas consequências práticas:

- Um system prompt enxuto de 600 tokens, sozinho, nunca gera cache hit. As tool definitions e o schema de saída também entram no prefixo e ajudam a passar do mínimo.
- Um timestamp ou ID de request no começo do system prompt zera o cache em toda chamada. Conteúdo fixo vai na frente, variável vai no fim.

Pra saber se está funcionando, olhe `usage.prompt_tokens_details.cached_tokens` na resposta. O cache em memória costuma sumir depois de 5 a 10 minutos sem uso, então tráfego espaçado quase não aproveita. Antes do GPT-5.6, gravar no cache não tem custo extra. Do GPT-5.6 em diante a gravação pode ser cobrada, e prefixo que muda toda hora passa a custar mais do que economiza.

## Anti-patterns: o que não fazer

**Prompt gigante com tudo junto**
```
Ruim: um system prompt de 5000 tokens cobrindo todos os cenários possíveis
Bom: system prompt enxuto (500-1000 tokens) + RAG pra trazer contexto relevante on-demand
```

**Ignorar o limite de output**
```
Ruim: não definir max_completion_tokens (modelo pode gerar respostas enormes)
Bom: definir a partir do p95 do seu usage real, com folga pro raciocínio,
     e tratar finish_reason "length" como erro
```

**Confiar que "o modelo vai entender"**
```
Ruim: "Responda bem."
Bom: "Responda em no máximo 3 parágrafos. Inclua o comando exato. 
      Indique o risco (baixo/médio/alto)."
```

**Não versionar system prompts**
```
Ruim: editar o prompt direto no código
Bom: system prompts em arquivos versionados, com changelog
```

## Monitorando qualidade do contexto

Depois de colocar em produção, monitore:

- **Context utilization**: % do context window usado por request (se muito baixo, pode estar subaproveitando; se muito alto, pode truncar)
- **RAG retrieval score**: relevância dos chunks recuperados (sample manual periodicamente)
- **Cache hit**: `cached_tokens` dividido por `prompt_tokens` (se cair de repente, alguém mexeu no começo do prompt)
- **Hallucination rate**: respostas que contêm informação não presente no contexto
- **Token cost per query**: tendência de crescimento (histórico de conversa cresce)

## O que levar pra segunda-feira

- Context engineering é uma das maiores alavancas de qualidade que você tem sem retreinar o modelo. Antes de trocar pra modelo maior ou mais caro, arrume o input.
- System prompt é configuração, não código. Versione, teste, faça A/B. Mudança no system prompt muda comportamento tanto quanto mudança no código.
- Token budget é capacity planning. Trate o context window como RAM: finito, caro e sujeito a gerenciamento.
- Few-shot costuma funcionar melhor que descrição abstrata. Mostrar exemplo economiza muita ambiguidade.
- Ferramentas custam tokens. Cada tool definition ocupa espaço. Só exponha as tools relevantes pro contexto atual.

Sem medir resultado, você só troca prompt no escuro.

Volta pro cenário do começo: se o seu RAG responde mal, não comece trocando de modelo. Primeiro arrume o payload. Em muita aplicação, o ganho vem mais de contexto bem montado do que de mais parâmetros.

## Leitura complementar

- [Context Engineering 101](https://newsletter.systemdesign.one/p/what-is-context-engineering) (Neo Kim, System Design Newsletter)
- [Azure OpenAI prompt engineering best practices](https://learn.microsoft.com/azure/foundry/openai/concepts/prompt-engineering)
- [Prompt caching no Azure OpenAI](https://learn.microsoft.com/azure/foundry/openai/how-to/prompt-caching)
- [Modelos de raciocínio no Azure OpenAI](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning)
- [Anthropic: Prompt engineering guide](https://docs.anthropic.com/en/docs/build-with-claude/prompt-engineering)
