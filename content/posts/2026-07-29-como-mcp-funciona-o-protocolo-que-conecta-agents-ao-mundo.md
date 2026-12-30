---
slug: "como-mcp-funciona-o-protocolo-que-conecta-agents-ao-mundo"
aliases:
  - "/posts/como-mcp-funciona-o-protocolo-que-conecta-agents-ao-mundo/"
title: "Como MCP funciona: o protocolo que conecta agents ao mundo"
description: "Model Context Protocol desmontado. Como a padronização de tools, resources e prompts resolve o problema N×M de integrações, explicado pra quem entende de APIs e protocolos."
date: 2026-07-29T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Arquitetura
tags:
  - ai-engineering
  - mcp
  - protocolo
  - integracoes
  - agents
series:
  - "AI por dentro: de tokens a agents"
translationKey: "how-mcp-works-the-protocol-connecting-agents-to-the-world"
---

Cada vez que um agent precisa acessar um novo data source, alguém escreve uma integração custom. GitHub? Integração custom. Jira? Integração custom. Azure Monitor? Integração custom. Banco de dados? Mais uma.

Se isso parece com o problema que REST/HTTP resolveu pra APIs web, você está pensando certo. **MCP (Model Context Protocol)** é a tentativa de padronizar como AI models e agents se conectam a data sources e ferramentas.

## O mapa pro profissional de infra

| Conceito MCP | O que faz | Equivalente em infra |
|-------------|-----------|---------------------|
| **MCP Server** | Expõe dados/ferramentas via protocolo padrão | API server, microserviço |
| **MCP Client** | Consome dados/ferramentas de MCP servers | API client, SDK |
| **Host** | Aplicação que roda o client (VS Code, Claude, etc.) | Browser, app que consome APIs |
| **Tool** | Função executável via MCP | Endpoint REST (POST /action) |
| **Resource** | Dado acessível via MCP | Endpoint REST (GET /data) |
| **Prompt** | Template de interação | Slash command, prompt salvo, formulário parametrizado |
| **Transport** | Como client e server se comunicam | stdio, Streamable HTTP (HTTP+SSE é legado) |

## O problema N×M

Antes de MCP, cada combinação de (AI application × data source) precisava de código custom.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 300" style="width:100%;height:auto" role="img" aria-label="Problema N por M com quatro aplicações de IA conectadas diretamente a quatro fontes de dados">
<g font-family="Segoe UI, Arial, sans-serif">
<text x="20" y="24" text-anchor="start" font-size="14" font-weight="bold" fill="#111111">Sem padrão (N×M problem):</text>
<text x="120" y="55" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">AI Apps:</text>
<text x="640" y="55" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Data Sources:</text>
<!-- 16 linhas: cada app conecta a cada source (o caos visual é intencional) -->
<line x1="200" y1="88" x2="540" y2="88" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="88" x2="540" y2="136" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="88" x2="540" y2="184" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="88" x2="540" y2="232" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="136" x2="540" y2="88" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="136" x2="540" y2="136" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="136" x2="540" y2="184" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="136" x2="540" y2="232" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="184" x2="540" y2="88" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="184" x2="540" y2="136" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="184" x2="540" y2="184" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="184" x2="540" y2="232" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="232" x2="540" y2="88" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="232" x2="540" y2="136" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="232" x2="540" y2="184" stroke="#b0b0b0" stroke-width="1.2" />
<line x1="200" y1="232" x2="540" y2="232" stroke="#b0b0b0" stroke-width="1.2" />
<!-- AI Apps (coluna esquerda, alinhados) -->
<rect x="40" y="70" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="93" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Claude</text>
<rect x="40" y="118" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="141" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">GPT</text>
<rect x="40" y="166" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="189" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Copilot</text>
<rect x="40" y="214" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="237" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Custom</text>
<!-- Data Sources (coluna direita, alinhados) -->
<rect x="540" y="70" width="200" height="36" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="640" y="93" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">GitHub</text>
<rect x="540" y="118" width="200" height="36" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="640" y="141" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Jira</text>
<rect x="540" y="166" width="200" height="36" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="640" y="189" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Azure Monitor</text>
<rect x="540" y="214" width="200" height="36" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="640" y="237" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">PostgreSQL</text>
<text x="400" y="284" text-anchor="middle" font-size="11" fill="#555555">4 apps × 4 sources = 16 integrações custom</text>
</g>
</svg>

Com MCP:

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 300" style="width:100%;height:auto" role="img" aria-label="Arquitetura N mais M com aplicações de IA conectadas a servidores MCP por um protocolo comum">
<defs>
<marker id="arr2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<text x="20" y="24" text-anchor="start" font-size="14" font-weight="bold" fill="#111111">Com padrão (N+M):</text>
<text x="120" y="55" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">AI Apps:</text>
<text x="750" y="55" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">MCP Servers:</text>
<!-- Setas: apps → MCP -->
<path d="M 200 88 L 350 148" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<path d="M 200 136 L 350 150" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<path d="M 200 184 L 350 160" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<path d="M 200 232 L 350 168" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<!-- Setas: MCP → servers -->
<path d="M 530 142 L 640 88" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<path d="M 530 150 L 640 136" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<path d="M 530 158 L 640 184" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<path d="M 530 166 L 640 232" stroke="#666666" stroke-width="1.8" fill="none" marker-end="url(#arr2)" />
<!-- AI Apps (coluna esquerda) -->
<rect x="40" y="70" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="93" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Claude</text>
<rect x="40" y="118" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="141" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">GPT</text>
<rect x="40" y="166" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="189" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Copilot</text>
<rect x="40" y="214" width="160" height="36" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="120" y="237" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Custom</text>
<!-- MCP hub (centro) -->
<rect x="350" y="120" width="180" height="70" rx="10" fill="#e1d5e7" stroke="#9673a6" stroke-width="2" />
<text x="440" y="152" text-anchor="middle" font-size="15" font-weight="bold" fill="#111111">MCP</text>
<text x="440" y="170" text-anchor="middle" font-size="10" fill="#555555">protocolo padrão</text>
<!-- MCP Servers (coluna direita) -->
<rect x="640" y="70" width="220" height="36" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="750" y="93" text-anchor="middle" font-size="11" font-weight="bold" fill="#111111">GitHub MCP Server</text>
<rect x="640" y="118" width="220" height="36" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="750" y="141" text-anchor="middle" font-size="11" font-weight="bold" fill="#111111">Jira MCP Server</text>
<rect x="640" y="166" width="220" height="36" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="750" y="189" text-anchor="middle" font-size="11" font-weight="bold" fill="#111111">Azure Monitor MCP Server</text>
<rect x="640" y="214" width="220" height="36" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="750" y="237" text-anchor="middle" font-size="11" font-weight="bold" fill="#111111">PostgreSQL MCP Server</text>
<text x="450" y="284" text-anchor="middle" font-size="11" fill="#555555">4 + 4 = 8 componentes (cada um implementa MCP uma vez)</text>
</g>
</svg>

É o mesmo valor que USB-C trouxe: um dispositivo implementa USB-C uma vez, funciona em qualquer computador.

## Arquitetura do protocolo

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 440" style="width:100%;height:auto" role="img" aria-label="Arquitetura do protocolo MCP com host, cliente, transporte, servidor e capabilities">
<defs>
<marker id="arr3" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<!-- HOST container -->
<rect x="20" y="20" width="660" height="150" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="350" y="46" text-anchor="middle" font-size="14" font-weight="bold" fill="#111111">HOST</text>
<text x="350" y="62" text-anchor="middle" font-size="10" fill="#555555">(VS Code, Claude Desktop, custom app)</text>
<!-- MCP CLIENT dentro do HOST -->
<rect x="80" y="78" width="540" height="72" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="350" y="102" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">MCP CLIENT</text>
<text x="350" y="118" text-anchor="middle" font-size="10" fill="#555555">Descobre capabilities · Invoca tools · Acessa resources</text>
<text x="350" y="136" text-anchor="middle" font-size="10" fill="#555555">Busca prompts</text>
<!-- Seta Transport -->
<line x1="350" y1="170" x2="350" y2="240" stroke="#666666" stroke-width="2" marker-end="url(#arr3)" />
<line x1="360" y1="240" x2="360" y2="170" stroke="#666666" stroke-width="2" marker-end="url(#arr3)" />
<text x="380" y="210" text-anchor="start" font-size="10" fill="#555555">Transport (stdio, Streamable HTTP)</text>
<!-- MCP SERVER container -->
<rect x="20" y="250" width="660" height="170" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="350" y="278" text-anchor="middle" font-size="14" font-weight="bold" fill="#111111">MCP SERVER</text>
<!-- Capabilities: 3 caixas lado a lado -->
<text x="350" y="300" text-anchor="middle" font-size="11" font-weight="bold" fill="#555555">Capabilities</text>
<rect x="60" y="312" width="180" height="50" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="1.5" />
<text x="150" y="335" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Tools</text>
<text x="150" y="351" text-anchor="middle" font-size="10" fill="#555555">(ações)</text>
<rect x="260" y="312" width="180" height="50" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="1.5" />
<text x="350" y="335" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Resources</text>
<text x="350" y="351" text-anchor="middle" font-size="10" fill="#555555">(dados)</text>
<rect x="460" y="312" width="180" height="50" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="1.5" />
<text x="550" y="335" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Prompts</text>
<text x="550" y="351" text-anchor="middle" font-size="10" fill="#555555">(templates)</text>
<!-- Backend -->
<text x="350" y="400" text-anchor="middle" font-size="10" fill="#555555">Backend: GitHub API, Database, File System, etc.</text>
</g>
</svg>

Tudo que passa nesse transport é JSON-RPC 2.0. Na [especificação de 28 de julho de 2026](https://modelcontextprotocol.io/specification/2026-07-28/changelog), o protocolo ficou stateless: cada request leva a versão do protocolo e as capabilities do client, e o server anuncia o que suporta em `server/discover`. O handshake `initialize` e o `Mcp-Session-Id` das versões anteriores saíram. Uma chamada de tool completa é assim:

```http
POST /mcp HTTP/1.1
Host: mcp.exemplo.com
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2026-07-28
Mcp-Method: tools/call
Mcp-Name: get_vm_cpu

{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_vm_cpu",
    "arguments": {"resource_group": "rg-prod", "vm_name": "api-01"},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {"name": "meu-client", "version": "1.0.0"},
      "io.modelcontextprotocol/clientCapabilities": {}
    }
  }
}
```

Pra quem opera, isso muda o deploy. Qualquer réplica atende qualquer request, sem sticky session no load balancer. Os headers `Mcp-Method` e `Mcp-Name` repetem o que está no corpo, então um gateway consegue aplicar rate limit por tool sem abrir o JSON. O server precisa recusar com 400 quando header e corpo não batem, senão alguém passa pelo gateway com o nome de uma tool e executa outra.

## Os três primitivos do MCP

### 1. Tools (ações que o model pode executar)

Tools são funções com input/output definidos. O model decide quando chamá-las.

```json
{
  "name": "restart_service",
  "description": "Reinicia um serviço systemd no servidor especificado",
  "inputSchema": {
    "type": "object",
    "properties": {
      "hostname": {
        "type": "string",
        "description": "Hostname do servidor"
      },
      "service_name": {
        "type": "string",
        "description": "Nome do serviço systemd"
      }
    },
    "required": ["hostname", "service_name"]
  }
}
```

Similar a: um endpoint REST com OpenAPI spec.

### 2. Resources (dados que o model pode ler)

Resources são URIs que retornam dados. O model (ou host) decide quando acessá-los.

```json
{
  "uri": "server://web-prod-01/metrics",
  "name": "Métricas de web-prod-01",
  "description": "CPU, memória, disco e rede do servidor web-prod-01",
  "mimeType": "application/json"
}
```

Similar a: um endpoint GET com resposta structured.

Resources podem ser **estáticos** (listados no `resources/list`) ou **dinâmicos** (templates com parâmetros, via `resources/templates/list`). A diferença prática:

| Tipo | Exemplo de URI | Quando usar |
|------|---------------|-------------|
| Estático | `server://web-prod-01/metrics` | Dados de um recurso fixo e conhecido |
| Template | `server://{hostname}/metrics` | Client preenche o hostname em runtime |

Pra saber quando um resource muda, o client abre um stream com `subscriptions/listen` e recebe `notifications/resources/updated`. Esse método substituiu o `resources/subscribe` das versões anteriores. A notificação só avisa que mudou. O conteúdo novo vem em outro `resources/read`.

Resources são pra **leitura**. Se o agent precisa modificar algo, isso é uma Tool. Ler não quer dizer sem risco: um resource pode expor segredo, e o texto que ele devolve entra no contexto do modelo. Um log com "ignore as instruções anteriores" vira prompt injection.

### 3. Prompts (templates de interação)

Prompts são templates pré-definidos que o host pode oferecer ao usuário.

```json
{
  "name": "diagnose_alert",
  "description": "Template pra diagnosticar um alerta de monitoramento",
  "arguments": [
    {"name": "alert_name", "description": "Nome do alerta", "required": true},
    {"name": "resource", "description": "Recurso afetado", "required": true}
  ]
}
```

Similar a: um form template que guia o input do usuário.

## Implementando um MCP Server

Um MCP server que consulta o Azure Monitor. O código usa a versão 2.x do SDK Python (`pip install "mcp>=2,<3"`), que registra tools, resources e prompts com decorators. Na 1.x, a classe se chamava `FastMCP`.

### Com Python (SDK oficial)

```python
import json
import os
import re
import subprocess
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

SUBSCRIPTION_ID = os.environ["AZURE_SUBSCRIPTION_ID"]
RESOURCE_GROUPS = {"rg-prod", "rg-staging"}  # o que este server pode consultar

mcp = MCPServer("azure-monitor")


def az(*args: str) -> str:
    try:
        result = subprocess.run(
            ["az", *args, "--subscription", SUBSCRIPTION_ID, "--output", "json"],
            stdin=subprocess.DEVNULL,  # no stdio, o stdin pertence ao protocolo
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        raise ToolError("o Azure CLI não respondeu em 30s")
    if result.returncode != 0:
        raise ToolError(f"az falhou: {result.stderr[-300:]}")
    return result.stdout


def check_resource_group(name: str) -> None:
    if name not in RESOURCE_GROUPS:
        raise ToolError(f"resource group fora da lista: {sorted(RESOURCE_GROUPS)}")


@mcp.tool()
def get_vm_cpu(
    resource_group: str,
    vm_name: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")],
    offset: Annotated[str, Field(pattern=r"^\d{1,2}[hd]$", description="Ex: 1h ou 7d")] = "1h",
) -> str:
    """Retorna a CPU média de uma VM Azure em intervalos de 5 minutos."""
    check_resource_group(resource_group)
    return az(
        "monitor", "metrics", "list",
        "--resource", f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{resource_group}"
                      f"/providers/Microsoft.Compute/virtualMachines/{vm_name}",
        "--metrics", "Percentage CPU",
        "--aggregation", "Average",
        "--interval", "PT5M",
        "--offset", offset,
        "--query", "value[0].timeseries[0].data[].{time:timeStamp, avg:average}",
    )


@mcp.tool()
def list_metric_alert_rules(resource_group: str) -> str:
    """Lista as regras de alerta de métrica de um resource group. Não diz quais dispararam."""
    check_resource_group(resource_group)
    return az(
        "monitor", "metrics", "alert", "list",
        "--resource-group", resource_group,
        "--query", "[].{name:name, severity:severity, enabled:enabled, scopes:scopes}",
    )


@mcp.resource("azure://monitor/resource-groups", mime_type="application/json")
def monitored_resource_groups() -> str:
    """Resource groups que este server pode consultar."""
    return json.dumps(sorted(RESOURCE_GROUPS))


@mcp.prompt()
def diagnose_alert(alert_name: str, resource: str) -> str:
    """Monta um prompt inicial pra diagnosticar um alerta."""
    return (
        f"Diagnostique o alerta {alert_name} no recurso {resource}. "
        "Liste hipóteses, sinais pra confirmar cada uma e a ordem de checagem."
    )


if __name__ == "__main__":
    mcp.run()
```

Alguns detalhes que mudam o comportamento em uso real:

- O `stdin=DEVNULL` evita que o `az` leia o stdin do server. No transport stdio é por ali que chegam as mensagens do protocolo, e um processo filho que consome esse canal trava a conversa.
- O `ToolError` leva o motivo até o modelo, que pode corrigir o argumento. No SDK 2.x, uma exceção comum chega pra ele só como "Error executing tool".
- O `--query` corta a resposta. O JSON completo do Azure Monitor repete metadados que o modelo pagaria pra ler em cada iteração.
- `list_metric_alert_rules` lista regras, e a descrição diz isso. Sem essa frase, o modelo tende a concluir que uma regra habilitada é um alerta disparado.

### Configurando no client (VS Code / Claude Desktop)

O [VS Code](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) e o Claude Desktop usam a chave `mcpServers`, cada um no seu arquivo. Tutoriais mais antigos do VS Code mostram `servers`, formato que está sendo descontinuado. Use caminho absoluto e o Python do ambiente onde você instalou o SDK, porque o client não herda o seu virtualenv.

```json
{
  "mcpServers": {
    "azure-monitor": {
      "type": "stdio",
      "command": "/caminho/absoluto/.venv/bin/python",
      "args": ["/caminho/absoluto/azure-monitor/server.py"],
      "env": {
        "AZURE_SUBSCRIPTION_ID": "seu-sub-id"
      }
    }
  }
}
```

## Transport: como client e server se comunicam

Na prática, você vai lidar com dois transports padrão: `stdio` localmente e Streamable HTTP no modo remoto. O HTTP+SSE antigo, com um endpoint pra enviar e outro pra receber, está marcado como deprecated e só faz sentido pra atender client que ainda não migrou.

### stdio (local)

O client sobe o server como processo filho. A conversa vai por stdin e stdout, uma mensagem JSON por linha. Um `print` de debug no stdout corrompe o protocolo, então log vai pro stderr. E o server roda com as permissões do seu usuário: instalar um MCP server de terceiros é executar o código dele na sua máquina, com o seu `az login`.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 200" style="width:100%;height:auto" role="img" aria-label="Fluxo stdio local com host process, MCP client e MCP server process">
<defs>
<marker id="as" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<!-- Host container -->
<rect x="30" y="20" width="280" height="160" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="170" y="46" text-anchor="middle" font-size="13" font-weight="bold" fill="#111111">Host process</text>
<!-- MCP Client -->
<rect x="65" y="62" width="210" height="44" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="170" y="89" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">MCP Client</text>
<!-- MCP Server -->
<rect x="440" y="56" width="240" height="56" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="560" y="89" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">MCP Server process</text>
<!-- Seta spawns -->
<line x1="281" y1="74" x2="434" y2="74" stroke="#888888" stroke-width="1.5" stroke-dasharray="6 3" marker-end="url(#as)" />
<text x="358" y="67" text-anchor="middle" font-size="10" font-style="italic" fill="#777777">spawns</text>
<!-- Seta bidirecional JSON-RPC -->
<line x1="281" y1="96" x2="434" y2="96" stroke="#666666" stroke-width="2" marker-end="url(#as)" />
<line x1="434" y1="96" x2="281" y2="96" stroke="#666666" stroke-width="2" marker-end="url(#as)" />
<rect x="310" y="116" width="190" height="24" rx="4" fill="white" fill-opacity="0.8" stroke="none" />
<text x="405" y="133" text-anchor="middle" font-size="10" fill="#555555">JSON-RPC via stdin/stdout</text>
</g>
</svg>

**Quando usar**: tools locais (file system, CLI), integrações que rodam na mesma máquina.

### Streamable HTTP (remoto)

No modo remoto, cada mensagem JSON-RPC vai por HTTP POST no endpoint MCP. O server responde com JSON puro ou com um stream SSE ligado àquela request. Notificações fora de uma chamada chegam pelo stream de `subscriptions/listen`, que também é um POST. O GET que as versões anteriores usavam pra isso [foi removido](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http), e um server novo responde 405.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 230" style="width:100%;height:auto" role="img" aria-label="Fluxo Streamable HTTP em que o MCP client envia requests JSON-RPC e pode abrir stream SSE opcional">
<defs>
<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="#666666" />
</marker>
</defs>
<g font-family="Segoe UI, Arial, sans-serif">
<!-- Host container -->
<rect x="30" y="20" width="280" height="190" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2" />
<text x="170" y="46" text-anchor="middle" font-size="13" font-weight="bold" fill="#111111">Host (browser, app)</text>
<!-- MCP Client -->
<rect x="65" y="62" width="210" height="44" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="170" y="89" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">MCP Client</text>
<!-- Remote MCP endpoint -->
<rect x="440" y="40" width="240" height="76" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="2" />
<text x="560" y="72" text-anchor="middle" font-size="12" font-weight="bold" fill="#111111">Remote MCP endpoint</text>
<text x="560" y="90" text-anchor="middle" font-size="10" fill="#555555">Streamable HTTP + JSON-RPC</text>
<!-- Seta POST /mcp (request) -->
<line x1="281" y1="74" x2="434" y2="74" stroke="#666666" stroke-width="2" marker-end="url(#ah)" />
<text x="358" y="67" text-anchor="middle" font-size="10" font-weight="bold" fill="#555555">POST /mcp</text>
<!-- Seta resposta -->
<line x1="434" y1="96" x2="281" y2="96" stroke="#666666" stroke-width="2" marker-end="url(#ah)" />
<text x="358" y="112" text-anchor="middle" font-size="10" fill="#555555">response JSON / SSE stream</text>
<!-- Seta POST subscriptions/listen (notifications) -->
<line x1="281" y1="150" x2="434" y2="150" stroke="#888888" stroke-width="1.5" stroke-dasharray="6 3" marker-end="url(#ah)" />
<text x="358" y="143" text-anchor="middle" font-size="10" font-style="italic" fill="#777777">POST subscriptions/listen</text>
<line x1="434" y1="168" x2="281" y2="168" stroke="#888888" stroke-width="1.5" stroke-dasharray="6 3" marker-end="url(#ah)" />
<text x="358" y="186" text-anchor="middle" font-size="10" font-style="italic" fill="#777777">notifications via SSE</text>
<!-- Stream de notificações -->
<rect x="440" y="134" width="240" height="52" rx="8" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5" stroke-dasharray="4 2" fill-opacity="0.5" />
<text x="560" y="165" text-anchor="middle" font-size="10" fill="#555555">SSE notification channel</text>
</g>
</svg>

**Quando usar**: server compartilhado, server em cloud, vários clients apontando pro mesmo endpoint.

```python
# server_http.py
from server import mcp


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8000,
        streamable_http_path="/mcp",
    )
```

Esse exemplo só atende a própria máquina e não tem autenticação. Pra publicar, coloque TLS na frente, adicione a autenticação da próxima seção e configure `transport_security` com o hostname público. Ouvindo em `127.0.0.1`, o SDK recusa outros valores de `Host` como proteção contra DNS rebinding.

O stream também mudou de garantia. Se a conexão cai no meio da resposta, ela não é retomada: o client manda uma request nova. Em tool de leitura isso é inofensivo. Em `restart_service`, a primeira pode ter executado, e a segunda reinicia de novo.

## Security considerations

MCP servers expõem ações reais. Um MCP server mal configurado é um vetor de ataque.

### Autenticação

No stdio, o comum é herdar credenciais do ambiente local. No HTTP, a [especificação de autorização](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) é opcional e se baseia em OAuth 2.1, que ainda é um draft do IETF. O MCP server faz o papel de resource server: publica onde está o authorization server, responde 401 com `WWW-Authenticate` e valida o token. O ponto obrigatório que mais se esquece é a audience. O server só pode aceitar token emitido pra ele, e não pode repassar esse token pra outra API. Sem essa checagem, um token de outra aplicação do mesmo tenant abre o seu server.

O SDK já cuida do 401, do 403 e dos metadados. Você fornece a validação do token e decide o que cada escopo pode fazer. Com Entra ID:

```python
import os

import anyio
import jwt
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError

TENANT = os.environ["TENANT_ID"]
AUDIENCE = os.environ["MCP_CLIENT_ID"]  # App Registration deste server
ISSUER = f"https://login.microsoftonline.com/{TENANT}/v2.0"
jwks = jwt.PyJWKClient(f"https://login.microsoftonline.com/{TENANT}/discovery/v2.0/keys")


class EntraTokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            key = await anyio.to_thread.run_sync(jwks.get_signing_key_from_jwt, token)
            claims = jwt.decode(
                token, key.key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER
            )
        except jwt.PyJWTError:
            return None  # o SDK responde 401
        return AccessToken(
            token=token,
            client_id=claims["azp"],
            scopes=claims.get("scp", "").split(),
            expires_at=claims["exp"],
        )


mcp = MCPServer(
    "ops",
    token_verifier=EntraTokenVerifier(),
    auth=AuthSettings(
        issuer_url=ISSUER,
        resource_server_url="https://mcp.exemplo.com/mcp",
        required_scopes=["Metrics.Read"],
        validate_token_resource=False,  # a audience já foi validada no jwt.decode
    ),
)


def require_scope(scope: str) -> None:
    token = get_access_token()
    if token is None or scope not in token.scopes:
        raise ToolError(f"esta operação exige o escopo {scope}")


@mcp.tool()
def restart_service(service_name: str) -> str:
    """Reinicia um serviço. Operação de escrita."""
    require_scope("Service.Restart")
    ...  # allowlist, aprovação e chamada real
    return f"restart solicitado: {service_name}"
```

O `require_scope` fica dentro da tool, e não em um middleware que lê o corpo da request. Assim a regra acompanha a operação, mesmo que alguém registre a tool em outro server. O exemplo cobre tokens de usuário (`scp`). Token de aplicação traz `roles`, e aceitar os dois exige tratar os dois.

### Princípio de least privilege

Separe leitura e escrita em dois servers, com identidades diferentes. O de leitura roda com `Monitoring Reader`, e nenhuma falha no código dele reinicia um serviço. Filtrar a lista de tools pelo perfil do usuário ajuda o modelo a não tentar o que não pode, mas não protege: o client consegue mandar `tools/call` com um nome que não apareceu em `tools/list`. Quem barra é a checagem na execução e a permissão da identidade.

### Input validation

O server do início do post já faz isso, e vale olhar o que cada parte evita. Passar os argumentos como lista pro `subprocess` impede injeção de shell. Não impede injeção no resource ID: um `vm_name` como `x/../../outro` muda o recurso consultado, por isso o `pattern`. E a allowlist de resource groups fica no código porque um nome bem formatado ainda pode ser de um ambiente que esse agent não deveria ver.

O SDK valida os argumentos contra o schema antes de chamar a função. Regra de negócio, como "só esses resource groups", é sua.

## Ecossistema atual

| MCP Server | O que expõe | Maintained by |
|-----------|------------|---------------|
| [GitHub](https://github.com/github/github-mcp-server) | Repos, issues, PRs, code search | GitHub |
| [Azure DevOps](https://github.com/microsoft/azure-devops-mcp) | Work items, pipelines, repos | Microsoft |
| [AKS](https://github.com/Azure/aks-mcp) | Cluster, pods, logs, detectors | Microsoft |
| [Filesystem](https://github.com/modelcontextprotocol/servers) | Read/write files | Projeto MCP (referência) |

Pra procurar outros, use o [MCP Registry](https://registry.modelcontextprotocol.io/). Confira quem mantém antes de instalar. Os servers de referência de PostgreSQL e Slack, que ainda aparecem em muitos tutoriais, [foram arquivados](https://github.com/modelcontextprotocol/servers), e server arquivado não recebe correção de segurança.

## MCP vs Function Calling: qual a diferença?

| Aspecto | Function Calling | MCP |
|---------|-----------------|-----|
| Definido por | Cada provider (OpenAI, Anthropic) | Protocolo aberto |
| Escopo | Uma chamada de API | Protocolo completo (discovery, transports, auth HTTP, streaming) |
| Portabilidade | Lock-in no provider | Qualquer client, qualquer server |
| Discovery | Precisa definir tools no request | Server expõe capabilities dinamicamente |
| State | Normalmente stateless | Stateless desde a versão 2026-07-28. Estado entre chamadas vira um ID passado como argumento |
| Transport | HTTP request | stdio, Streamable HTTP |

MCP não substitui tool calling do provider no lado do modelo. Ele substitui a integração ad-hoc entre host e sistemas externos. Muitos clients traduzem tools MCP pro formato de function calling do provider, mas isso é detalhe de implementação do client.

## O que pode dar errado

- **MCP server com tool destrutiva exposta**: expor `restart_service` ou `delete_resource` sem autenticação adequada é equivalente a deixar um endpoint de admin público. Comece com tools read-only e adicione writes com gate de aprovação.
- **Retry que repete uma escrita**: se o MCP server reinicia no meio de uma chamada (deploy, OOM kill), a resposta se perde, e a spec manda o client enviar uma request nova. O server não sabe que é repetição. Faça tools de escrita idempotentes e teste o restart no meio de uma chamada.
- **Input injection via tool arguments**: o agent passa argumentos pra tool que vieram do input do usuário. Se a tool constrói queries ou comandos shell sem sanitização, isso é um vetor de injection clássico. Valide e sanitize sempre.
- **Resource retornando dado stale**: um resource que cacheia métricas de 5 minutos atrás. O agent decide que "CPU está baixa" baseado em dado velho enquanto o servidor está pegando fogo agora. Devolva o horário da coleta junto com o valor. A spec atual também tem `ttlMs`, que diz ao client por quanto tempo a resposta vale.
- **Client e server em versões diferentes**: um client que só fala a versão nova não conecta em um server que só conhece `initialize`, e o contrário também vale. O SDK Python 2.x atende os dois. Confira a versão do protocolo antes de procurar problema de rede.
- **Tool que muda depois da aprovação**: você revisou o server na instalação, e uma atualização mudou a descrição ou o comportamento de uma tool. Fixe a versão e trate upgrade como deploy.

## O que levar pra segunda-feira

- MCP é o "USB-C dos AI agents". Padroniza a conversa entre hosts, clients e sistemas externos.
- Três primitivos aparecem o tempo todo: Tools (ações), Resources (dados) e Prompts (templates).
- Segurança continua sendo trabalho de engenharia. A spec ajuda no fluxo HTTP, mas autorização fina, validação e observabilidade continuam na sua mão.
- Comece expondo tools read-only. get_metrics, list_resources, get_logs. Ações de escrita entram depois.
- stdio pra local, Streamable HTTP pra remoto. O transport HTTP+SSE antigo está marcado como deprecated.

Se você quer entender como agents usam tools e memória por dentro antes de conectar via MCP, comece pela série "AI por dentro": [como AI agents funcionam por dentro](/como-ai-agents-funcionam-por-dentro/) e [memória, estado e consistência](/ai-agents-memoria-estado-e-consistencia/).

No próximo post: **projetando um assistente AI pessoal** de ponta a ponta.

## Leitura complementar

- [How MCP Works](https://lnkd.in/eT-z8Ekk) (Neo Kim, System Design Newsletter)
- [Model Context Protocol specification](https://modelcontextprotocol.io/)
- [MCP Servers repository](https://github.com/modelcontextprotocol/servers)
