---
slug: "mcp-e-agentes-101-para-engenheiros-de-infra"
translationKey: "mcp-and-agents-101-for-infra-engineers"
title: "MCP e Agentes de IA 101 para Engenheiros de Infraestrutura"
description: "O que é MCP, como agentes de IA funcionam e o que muda operacionalmente, explicado para profissionais de infra/SRE com um exemplo real no AKS."
date: 2026-07-01T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - mcp
  - agentes-ia
  - azure
  - aks
  - infraestrutura
  - tool-calling
series:
  - "MCP Agentes e Infraestrutura"
---

Em algum momento nos últimos meses, alguém do seu time apareceu falando sobre um "AI agent" ou um "MCP server" e pediu acesso, um deploy ou uma explicação para o CISO sobre por que agora existe um processo não determinístico com permissão para encostar no cluster de produção. Este post é o modelo mental que eu gostaria de ter tido antes de tocar nisso pela primeira vez. Sem hype e com o MCP server oficial do AKS como exemplo ao longo do caminho.

**tl;dr:** Agent = modelo + tools + loop + guardrails. MCP padroniza esse acoplamento, e o exemplo no AKS mostra por que readonly, least privilege e auditoria não são opcionais.

## O que um agent realmente é

Na prática, um agent é a combinação de quatro coisas: um modelo que decide o próximo passo, um conjunto de tools que ele pode invocar, um loop de execução que orquestra essa ida e volta, e algum tipo de memória para sustentar o estado durante o processo.

A diferença entre um agent e um script de automação tradicional está em onde a decisão mora. Num script, você escreveu o fluxo: "se X, faça Y". Num agent, você descreve o objetivo e as tools disponíveis, e o modelo decide a sequência de chamadas em tempo real com base no que cada tool retorna. Na prática, o loop é sempre esta dança:

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 220" style="width:100%;height:auto" role="img" aria-label="Loop de execução de um agent: prompt entra, modelo decide, chama tool, host executa, resultado volta ao modelo">
<defs>
<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#555"/>
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<rect x="20" y="45" width="135" height="44" rx="7" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2"/>
<text x="87" y="64" text-anchor="middle" font-size="10" fill="#1a3a5c">User Prompt +</text>
<text x="87" y="78" text-anchor="middle" font-size="10" fill="#1a3a5c">Available Tools</text>
<line x1="155" y1="67" x2="195" y2="67" stroke="#555" stroke-width="2" marker-end="url(#arr)"/>
<rect x="200" y="45" width="120" height="44" rx="7" fill="#e1d5e7" stroke="#9673a6" stroke-width="2"/>
<text x="260" y="71" text-anchor="middle" font-size="11" font-weight="bold" fill="#4a235a">Model Decides</text>
<line x1="320" y1="67" x2="365" y2="67" stroke="#555" stroke-width="2" marker-end="url(#arr)"/>
<text x="342" y="59" font-size="9" fill="#555">tool call</text>
<rect x="370" y="45" width="130" height="44" rx="7" fill="#fff2cc" stroke="#d6b656" stroke-width="2"/>
<text x="435" y="64" text-anchor="middle" font-size="10" fill="#7c6200">Requests</text>
<text x="435" y="78" text-anchor="middle" font-size="10" fill="#7c6200">Tool Call</text>
<line x1="500" y1="67" x2="540" y2="67" stroke="#555" stroke-width="2" marker-end="url(#arr)"/>
<rect x="545" y="45" width="135" height="44" rx="7" fill="#d5e8d4" stroke="#82b366" stroke-width="2"/>
<text x="612" y="64" text-anchor="middle" font-size="10" fill="#1b5e20">Host Executes</text>
<text x="612" y="78" text-anchor="middle" font-size="10" fill="#1b5e20">the Tool</text>
<path d="M 612 89 L 612 120 C 612 135, 600 140, 580 140 L 280 140 C 265 140, 260 135, 260 125 L 260 95" stroke="#555" stroke-width="2" fill="none" marker-end="url(#arr)"/>
<text x="430" y="155" text-anchor="middle" font-size="10" fill="#555">result goes back</text>
<line x1="260" y1="89" x2="260" y2="170" stroke="#9673a6" stroke-width="2" stroke-dasharray="5,3" marker-end="url(#arr)"/>
<text x="275" y="130" font-size="9" fill="#9673a6">done</text>
<rect x="195" y="177" width="130" height="36" rx="7" fill="#f8cecc" stroke="#b85450" stroke-width="1.5"/>
<text x="260" y="193" text-anchor="middle" font-size="10" fill="#7a2020">Final Response</text>
<text x="260" y="206" text-anchor="middle" font-size="9" fill="#7a2020">or iteration limit</text>
</g>
</svg>

Pense nisso como um runbook executado não por uma pessoa lendo o Confluence, mas por um LLM lendo as descrições das tools que ele tem disponíveis. Isso é poderoso porque generaliza: você não precisa de um script para cada cenário. E também é arriscado pelo mesmo motivo: o caminho percorrido não é 100% previsível.

## Tool calling: o mecanismo por trás de tudo

Quando você entrega para um modelo a definição de uma tool, com nome, descrição e schema de parâmetros, ele não executa nada. O que ele faz é emitir uma estrutura de dados dizendo: "quero chamar `get_pod_logs` com `namespace=prod, pod=checkout-7f9c`". Quem de fato executa isso é o seu código (o "host"), que pega esse JSON, roda a função real e devolve o resultado para o modelo continuar raciocinando. O modelo nunca toca diretamente em nada; ele só sugere chamadas.

Esse detalhe parece pequeno, mas é por isso que a **descrição** da tool importa tanto quanto o código por trás dela. Um cenário fácil de reproduzir: você sobe um agent com uma tool de logs cuja descrição não menciona limite de linhas nem paginação. Em produção, um pod em crash loop gera 40 mil linhas. O modelo chama a tool, recebe um payload grande demais para raciocinar direito, tenta de novo com outra janela de tempo, depois troca de pod, depois volta para o primeiro. Cada retorno fica no histórico e é reenviado na chamada seguinte. Com 50 mil tokens por retorno, dez rodadas somam 2,75 milhões de tokens de entrada, uns US$ 7 no `gpt-5.4` a preço de lista e sem cache, e ninguém está mais perto de entender por que o pod caiu. O defeito está na tool: ela não informa o limite na descrição e não impõe limite no código. O segundo ponto pesa mais, porque o modelo pode ignorar a descrição, mas não consegue passar de um teto que o servidor aplica.

## E é aí que entra o MCP

MCP (Model Context Protocol) é um protocolo aberto que padroniza **como** uma aplicação com LLM se conecta a data sources e tools externas. Na prática, ele usa JSON-RPC 2.0 como envelope de mensagem e hoje tem dois transports padrão: `stdio` para processos locais e `Streamable HTTP` para uso remoto. Se você viu documentação antiga falando em HTTP+SSE, era o formato anterior do transport remoto.

A analogia que costuma funcionar melhor para quem é de infra é a do LSP (Language Server Protocol). Antes do LSP, cada editor precisava da própria integração para cada linguagem. O LSP resolveu isso ao criar um protocolo comum: qualquer editor que fala LSP conversa com qualquer language server que fala LSP. O MCP faz o mesmo para agents: antes dele, toda aplicação de IA que quisesse integrar com GitHub, um banco de dados ou Azure precisava de uma integração proprietária. Com MCP, você escreve **um** servidor, e qualquer host compatível, como Claude, Copilot, Cursor ou VS Code, consegue falar com ele sem código custom.

A arquitetura tem três peças:

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 400" style="width:100%;height:auto" role="img" aria-label="Arquitetura MCP mostrando um Host com múltiplos MCP Clients, cada um conectado 1:1 a um MCP Server diferente">
<defs>
<marker id="arr2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#555"/>
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<rect x="30" y="15" width="640" height="105" rx="10" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2"/>
<text x="350" y="38" text-anchor="middle" font-size="13" font-weight="bold" fill="#1a3a5c">HOST (Claude, Copilot, Cursor, seu agent)</text>
<rect x="60" y="52" width="170" height="42" rx="6" fill="#ffffff" stroke="#6c8ebf" stroke-width="1.5" stroke-dasharray="4,3"/>
<text x="145" y="77" text-anchor="middle" font-size="11" fill="#1a3a5c">MCP Client 1</text>
<rect x="265" y="52" width="170" height="42" rx="6" fill="#ffffff" stroke="#6c8ebf" stroke-width="1.5" stroke-dasharray="4,3"/>
<text x="350" y="77" text-anchor="middle" font-size="11" fill="#1a3a5c">MCP Client 2</text>
<rect x="470" y="52" width="170" height="42" rx="6" fill="#ffffff" stroke="#6c8ebf" stroke-width="1.5" stroke-dasharray="4,3"/>
<text x="555" y="77" text-anchor="middle" font-size="11" fill="#1a3a5c">MCP Client 3</text>
<line x1="145" y1="125" x2="145" y2="188" stroke="#555" stroke-width="1.5" marker-end="url(#arr2)"/>
<line x1="350" y1="125" x2="350" y2="188" stroke="#555" stroke-width="1.5" marker-end="url(#arr2)"/>
<line x1="555" y1="125" x2="555" y2="188" stroke="#555" stroke-width="1.5" marker-end="url(#arr2)"/>
<text x="350" y="160" text-anchor="middle" font-size="10" fill="#555">JSON-RPC 2.0 via stdio / Streamable HTTP</text>
<rect x="60" y="195" width="170" height="75" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2"/>
<text x="145" y="220" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">GitHub MCP</text>
<text x="145" y="250" text-anchor="middle" font-size="9" fill="#1b5e20">tools · resources · prompts</text>
<rect x="265" y="195" width="170" height="75" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2"/>
<text x="350" y="220" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">AKS-MCP</text>
<text x="350" y="250" text-anchor="middle" font-size="9" fill="#1b5e20">tools · resources · prompts</text>
<rect x="470" y="195" width="170" height="75" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2"/>
<text x="555" y="220" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Postgres MCP</text>
<text x="555" y="250" text-anchor="middle" font-size="9" fill="#1b5e20">tools · resources · prompts</text>
<line x1="145" y1="275" x2="145" y2="328" stroke="#555" stroke-width="1.5" marker-end="url(#arr2)"/>
<line x1="350" y1="275" x2="350" y2="328" stroke="#555" stroke-width="1.5" marker-end="url(#arr2)"/>
<line x1="555" y1="275" x2="555" y2="328" stroke="#555" stroke-width="1.5" marker-end="url(#arr2)"/>
<rect x="60" y="335" width="170" height="42" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="1.5"/>
<text x="145" y="360" text-anchor="middle" font-size="11" fill="#7c6200">GitHub REST API</text>
<rect x="265" y="335" width="170" height="42" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="1.5"/>
<text x="350" y="360" text-anchor="middle" font-size="11" fill="#7c6200">Azure / K8s API</text>
<rect x="470" y="335" width="170" height="42" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="1.5"/>
<text x="555" y="360" text-anchor="middle" font-size="11" fill="#7c6200">PostgreSQL</text>
<text x="350" y="395" text-anchor="middle" font-size="10" fill="#666">Cada client mantém conexão 1:1 com seu server</text>
</g>
</svg>

- **Host**: a aplicação que orquestra o loop e apresenta a interface para o usuário.
- **MCP Client**: vive dentro do host e mantém uma conexão 1:1 com cada servidor.
- **MCP Server**: o processo que expõe capacidades, localmente via `stdio` ou remotamente via `Streamable HTTP`. Quando ele fica exposto fora da máquina local, autenticação e autorização precisam entrar no desenho também.

A [especificação de 28 de julho de 2026](https://modelcontextprotocol.io/specification/2026-07-28/changelog) tornou o protocolo stateless. Cada requisição leva a versão do protocolo e as capabilities do client, e o server anuncia o que suporta (`tools`, `resources`, `prompts`) em `server/discover`. Nas versões anteriores, isso era negociado uma vez por conexão, com `initialize` e `notifications/initialized`. Você ainda vai encontrar esse handshake por um bom tempo, porque clients e servers migram em ritmos diferentes. Quando um client novo não conecta em um server antigo, a versão do protocolo é o primeiro item a conferir.

E o que um servidor expõe são três tipos de primitivas: **tools** (ações, verbos como `scale_deployment`), **resources** (dados que podem virar contexto, substantivos como um log ou um documento) e **prompts** (templates reutilizáveis que o servidor sugere para o modelo usar em uma tarefa específica).

## Um exemplo concreto: um agent de SRE falando com AKS via MCP

Para sair da teoria: a própria Microsoft mantém um MCP server open source para AKS, o `aks-mcp`, dentro da organização Azure no GitHub. Ele expõe componentes que você ativa individualmente. Na v0.0.24, são sete: `aks`, `kubernetes`, `monitor`, `advisor`, `detectors`, `fleet` e `gadget`. Você o sobe assim:

```bash
./aks-mcp --transport stdio \
  --access-level readonly \
  --enabled-components monitor,detectors,kubernetes \
  --default-aks-resource-id "$AKS_RESOURCE_ID"
```

Os componentes `monitor` e `detectors` consultam o Azure, por isso precisam do resource ID do cluster. O `kubernetes` usa o contexto atual do seu kubeconfig, que pode apontar pra outro cluster. Confira os dois antes de confiar no diagnóstico.

> **Versão importa aqui.** A [v0.0.24](https://github.com/Azure/aks-mcp) reescreveu o contrato. Os componentes antigos `az_cli`, `kubectl`, `helm`, `network`, `compute`, `cilium` e `hubble` são recusados na inicialização, e só sobrou o transport `stdio`. Tutoriais com `call_az` e `call_kubectl` descrevem as versões anteriores. Fixe a versão que você validou.

A partir daí, qualquer host compatível com MCP, como a extensão oficial de AKS para VS Code, Claude, Copilot Chat ou Cursor, enxerga essas capacidades como tools disponíveis para o modelo.

Cenário: 3 da manhã, alerta de pod em crash loop em produção. Em vez de abrir cinco abas: Azure Monitor, um terminal com `kubectl`, Resource Health, Advisor, você pergunta para o agent: "por que o pod de checkout caiu de novo?". O modelo, vendo as tools disponíveis, decide sozinho a sequência: usa as tools de `kubernetes` para ler os eventos e os logs do pod, as de `detectors` para verificar se o AKS já sinalizou algum problema conhecido no cluster, e as de `monitor` para puxar métricas do node. Você nunca escreveu esse script: ele emergiu da combinação entre a pergunta e as tools disponíveis naquele momento.

O detalhe mais importante do ponto de vista operacional é o `--access-level readonly`. Ele é o padrão, e vale deixar explícito para ninguém mudar sem perceber. Com `readwrite` ou `admin`, esse mesmo agent poderia decidir "corrigir" o problema alterando o deployment por conta própria.

Essa flag limita as tools que o servidor oferece, e não o que a credencial pode fazer. Se o kubeconfig é de cluster-admin, a proteção depende só do processo do MCP. Dê a ele uma identidade com RBAC de leitura, e a escrita falha mesmo que alguém troque a flag. Leitura também tem risco: log e variável de ambiente podem conter segredo, e o que a tool lê vai para o modelo.

## Construindo um agent do zero

Coloque de lado, por um instante, qual framework usar: a arquitetura é a mesma, seja LangChain, um agent SDK ou código bruto chamando a API.

Tudo começa pela escolha do modelo, sempre um trade-off entre custo, latência e qualidade de raciocínio, e isso pesa mais aqui do que em um chatbot simples, porque um agent faz múltiplas chamadas por tarefa, não uma só. Em cima disso vem o system prompt, que define o papel, os limites do que o agent pode fazer e o formato de resposta esperado. É o documento de onboarding do seu "funcionário" não determinístico.

A parte que mais determina se o agent vai funcionar bem ou mal, porém, são as definições das tools. A descrição de cada tool é literalmente o manual que o modelo lê para decidir se e como deve usá-la, como vimos no exemplo do log gigante. "Update resource" convida ao uso errado; "scale a Kubernetes deployment to N replicas, requires namespace and deployment name, do not use on StatefulSets" conduz ao uso certo.

```python
# pip install "mcp>=2,<3" kubernetes
from kubernetes import client, config
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("k8s-ops")
MAX_REPLICAS = 20  # teto do servidor, não da descrição


@mcp.tool()
def scale_deployment(
    namespace: str, deployment: str, replicas: int, dry_run: bool = True
) -> str:
    """Scales a Kubernetes Deployment to the given number of replicas.
    Do not use on StatefulSets. Requires the exact namespace and name.
    With dry_run=true the API server validates the change without applying it."""
    if not 1 <= replicas <= MAX_REPLICAS:
        raise ToolError(f"replicas must be between 1 and {MAX_REPLICAS}")
    config.load_config()  # kubeconfig local ou service account do pod
    client.AppsV1Api().patch_namespaced_deployment_scale(
        name=deployment,
        namespace=namespace,
        body={"spec": {"replicas": replicas}},
        dry_run="All" if dry_run else None,
        _request_timeout=10,
    )
    action = "validated" if dry_run else "requested"  # aceito pela API, ainda não convergiu
    return f"{action}: {deployment} in {namespace} with {replicas} replicas"


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

Esse é o padrão do SDK oficial em Python na versão 2.x (`mcp.server.MCPServer`). Na 1.x, a mesma classe se chamava `FastMCP` e ficava em `mcp.server.fastmcp`, um import que falha se você instalar a versão atual. O decorator captura automaticamente o nome da função, os type hints e a docstring para gerar o JSON schema que o modelo lê; por isso, trate a docstring como interface. Você registra a função, escolhe um transport (`stdio` para uso local, `streamable-http` para uso remoto e multiusuário, com OAuth se ficar exposto externamente), e qualquer host compatível passa a enxergar essa capability.

Repare no que o retorno afirma. A API do Kubernetes aceita a mudança e responde antes de os pods novos existirem. Se a tool devolvesse "escalado com sucesso", o modelo seguiria em frente com um rollout que pode estar parado por falta de node. O texto diz "requested", e confirmar o resultado fica para uma tool de leitura.

O `ToolError` também é proposital. No SDK 2.x, o texto de uma exceção comum fica no log do servidor e o modelo recebe só "Error executing tool". Com `ToolError`, ele lê o motivo e consegue corrigir o argumento.

Acima de tudo isso está o próprio loop de execução: o orquestrador que envia prompt e tools para o modelo, recebe a intenção de chamar algo, executa isso de verdade, devolve o resultado e repete, sempre com limite de iterações, porque sem isso um agent confuso pode ficar chamando a mesma tool de novo e de novo, e cada chamada é uma requisição de API faturada. E, por fim, memória: quanto da conversa cabe na context window, se você precisa buscar informação externa (RAG), se precisa persistir estado entre sessões.

## Construindo um servidor MCP

Construir um servidor é mais simples do que parece e, na prática, você raramente vai começar do zero. Hoje existem [SDKs oficiais](https://modelcontextprotocol.io/docs/sdk) em Python, TypeScript, C#, Go, Rust, Ruby, Swift, Java, PHP e Kotlin, e um ecossistema grande de servidores públicos: bancos de dados, GitHub, Slack e, no seu caso específico, Azure, com o `aks-mcp` e o Azure MCP Server. Antes de escrever uma linha de código, vale checar se o que você precisa já existe. Confira também quem mantém: um MCP server de terceiros roda com a credencial que você der a ele.

Quando realmente faz sentido construir o seu, o trabalho é repetir o padrão acima para cada operação e impor os limites no código. Esta é a tool de logs do cenário anterior, agora com teto. Ela entra no mesmo arquivo, antes do `mcp.run`:

```python
@mcp.tool()
def get_pod_logs(
    namespace: str, pod: str, tail_lines: int = 200, previous: bool = False
) -> str:
    """Returns the last log lines of a pod, at most 500 lines or 64 KB.
    Set previous=true to read the container that crashed before the last restart.
    To see older lines, narrow the search with another tool. Do not repeat this call
    with the same arguments."""
    config.load_config()
    return client.CoreV1Api().read_namespaced_pod_log(
        name=pod,
        namespace=namespace,
        tail_lines=max(1, min(tail_lines, 500)),  # o modelo pode pedir 40 mil; recebe 500
        limit_bytes=65536,  # linhas de log não têm tamanho fixo
        previous=previous,
        _request_timeout=10,
    )
```

O `previous` está ali por causa do crash loop: sem ele, você lê o log do container que acabou de subir, e não o do que morreu.

Se você quiser testar isso hoje à noite sem sequer subir um host, o caminho mais rápido é o MCP Inspector: `npx @modelcontextprotocol/inspector` aponta para qualquer servidor, o seu ou um pronto, como o `aks-mcp`, e deixa você navegar pelas tools, chamar cada uma manualmente e ver o JSON-RPC cru indo e voltando. É o jeito mais direto de entender o protocolo antes de colocar um modelo dentro do loop.

## Times de agents (sistemas multi-agent)

Um único agent começa a quebrar quando a tarefa é grande demais para uma única context window, ou quando ela se beneficia de especialização. Voltando ao cenário do crash loop: em vez de um agent com acesso a tudo, você pode ter um orquestrador que delega para sub-agents especializados. Um chama `aks-mcp` para diagnosticar o cluster. Outro consulta o histórico de deploy no Azure DevOps para ver se uma mudança recente coincide com o incidente. Um terceiro só redige o resumo no formato que o seu time usa. No fim, o orquestrador junta tudo.

Esse desenho é o padrão supervisor-worker, uma forma simples de arquitetura hierárquica. O oposto é um swarm, em que agents pares trocam mensagens e decidem entre si quem faz o quê. Eu quase sempre começaria pelo modelo hierárquico, porque debug, custo e governança ficam bem mais claros.

A analogia mais honesta para o seu dia a dia é: microservices versus monolito. Dividir em sub-agents dá isolamento de contexto e reduz o blast radius por componente, mas adiciona latência, custo e complexidade de coordenação. Depurar "por que o time de agents chegou a essa conclusão" é mais difícil do que depurar um único agent, pelo mesmo motivo que depurar uma cadeia de microservices é mais difícil do que depurar um monolito. Essa complexidade só vale a pena quando a tarefa realmente ganha com paralelismo ou especialização que um único system prompt não cobre bem. Caso contrário, é overhead.

Um comentário lateral: existe também o A2A (Agent-to-Agent Protocol), que resolve um problema diferente de MCP: comunicação entre agents, não entre agent e tool. MCP dá mãos ao agent. A2A deixa agents conversarem entre si sem um orquestrador central. Para o padrão supervisor-worker descrito acima, você nem precisa disso. Um orquestrador chamando sub-agents como funções já resolve. O A2A entra em cena quando os agents pertencem a sistemas ou times diferentes e precisam negociar sem hierarquia compartilhada.

## O que isso muda operacionalmente

O exemplo do `aks-mcp` já deu a pista do que muda do seu lado: um MCP server frequentemente carrega credenciais reais: kubeconfig, API keys, tokens de banco, e merece exatamente o mesmo rigor que qualquer outro serviço com acesso privilegiado: segredos em vault, rotação e escopo mínimo necessário por tool. As flags `--access-level readonly` e `--enabled-components` no servidor, somadas a uma identidade só de leitura, são a aplicação literal desse princípio: você não entrega ao agent mais capability do que a tarefa pede, do mesmo jeito que não daria a um service principal mais do que ele precisa.

Também aparece um vetor de ataque que não existe na automação tradicional: se uma tool retorna conteúdo vindo de fora, como um log, um email ou o body de uma página web, esse conteúdo pode conter instruções que o modelo tente seguir como se viessem do usuário. Trate todo dado externo como não confiável, do mesmo jeito que você trataria input de usuário numa aplicação web. E qualquer tool com poder destrutivo, como `delete_resource`, `scale_to_zero` ou reiniciar um node, não deveria ser autônoma; pense nela como um approval gate em pipeline, não como um botão que o agent aperta sozinho.

Por fim, custo é métrica operacional, não só financeira. Cada iteração do loop é uma chamada de modelo, e chamada de modelo significa token, e token significa dinheiro. Sem limite de iterações e sem alerta de custo, o cenário do log gigante descrito acima deixa de ser exceção e vira rotina. E nada disso é depurável se você não registra cada tool call com o mesmo rigor com que registraria qualquer chamada de API: quem pediu, o que o modelo decidiu, o que realmente rodou, o que voltou.

## Fechando

MCP é o protocolo que padroniza como agents se conectam a tools e dados: o LSP do mundo dos agents. Um agent é modelo, tools, loop de execução e guardrails. É uma arquitetura com um componente não determinístico no meio. Um time de agents é composição: vários agents especializados coordenados, com os mesmos trade-offs de qualquer sistema distribuído. E, como o `aks-mcp` mostra, isso já é tooling oficial rodando contra clusters de produção, com os mesmos riscos e as mesmas exigências de qualquer outro componente que toca infraestrutura crítica: least privilege, observabilidade, limites de custo e approval gates sempre que a ação for irreversível.

Se você curte conteúdo aplicado de infraestrutura como este, eu sigo escrevendo sobre Azure, AKS e SRE em [rmmartins.com](https://rmmartins.com). Há mais material hands-on de Kubernetes em [k8shackathon.com](https://k8shackathon.com) e [fromservertocluster.com](https://fromservertocluster.com).

*Esta série tem um repositório companion com todo o Terraform usado do post 2 ao post 5; o link está no fim do post 5.*

---

*Este é o post 1 da série "MCP, Agentes e Times de Agentes para Engenheiros de Infraestrutura":*

1. **[MCP e Agentes 101](/mcp-e-agentes-101-para-engenheiros-de-infra/)**
2. [O Watchdog 429 Determinístico](/watchdog-429-deterministico-azure-openai/)
3. [De Script a Agente](/watchdog-agente-autonomia-decisao-guardrails/)
4. [Orquestração Multi-Agentes](/orquestracao-multi-agentes-aks-openai-correlacao/)
5. [Governança no Microsoft Foundry](/governanca-agentes-microsoft-foundry/)

*Repositório companion: [agentic-infra-handbook](https://github.com/ricmmartins/agentic-infra-handbook)*

*Read this post in [English](https://rmmartins.com/2026/07/01/mcp-and-agents-101-for-infra-engineers/).*
