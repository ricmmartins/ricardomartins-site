---
slug: "governanca-agentes-microsoft-foundry"
translationKey: "agent-governance-microsoft-foundry"
title: "Governança de Agentes no Microsoft Foundry"
description: "Como o Microsoft Foundry resolve identidade, RBAC, catálogo de tools e enforcement de políticas para agentes de IA em escala organizacional."
date: 2026-07-28T10:00:00-04:00
lastmod: 2026-12-30T17:00:00-05:00
categories:
  - AI
  - Azure
tags:
  - microsoft-foundry
  - governanca
  - rbac
  - azure-policy
  - agentes-ia
  - entra-id
series:
  - "MCP Agentes e Infraestrutura"
---

Os quatro posts anteriores construíram agents desenhados por mim, em que eu sei exatamente o que cada tool faz e lembro de cabeça qual flag restringe o quê. Isso funciona até o momento em que outro time, sem ter lido esta série, sobe o próprio agent na mesma plataforma. A partir daí, a pergunta deixa de ser "essa tool é segura?" e passa a ser "como eu sei, no nível organizacional, o que está rodando e com quais permissões?". É nesse momento que governança deixa de ser boa prática e vira pré-requisito.

A plataforma da Microsoft para isso é o **Microsoft Foundry**, nome atual do que já foi Azure AI Studio e Azure AI Foundry. Em parte da documentação você ainda vai encontrar o modelo clássico de hub/project ao lado do modelo atual, de recurso Foundry + projects. Este post é sobre o que essa camada resolve por você em identidade, catálogo de tools, observabilidade e policy, e o que continua sendo problema seu.

## Recurso Foundry e projects como unidade de isolamento

No modelo atual, o recurso Foundry (`Microsoft.CognitiveServices/accounts`) concentra modelos, rede e administração, e cada project abaixo dele separa os agents, arquivos e conversas de um time. No modelo clássico, quem fazia esse papel era o hub, com storage e Key Vault próprios. Projects baseados em hub [não aparecem no portal novo](https://learn.microsoft.com/azure/foundry/how-to/navigate-from-classic), então eu não começaria nada por ali.

Aplicando isso aos agents da série: o watchdog de tokens e o diagnosticador de AKS poderiam morar no mesmo project, porque pertencem ao mesmo time de SRE. O agent do time de dados fica em outro. Essa separação só vale se as roles forem atribuídas no project. Quem recebe `Foundry User` no recurso inteiro enxerga todos os projects abaixo dele. E dentro do mesmo project a fronteira é fraca: [quem pode chamar um prompt agent consegue referenciar qualquer arquivo do project pelo ID](https://learn.microsoft.com/azure/foundry/concepts/rbac-foundry#agent-scope-role-assignments), mesmo que a permissão dele seja só naquele agent. Se dois grupos não podem ver os arquivos um do outro, use projects separados.

## RBAC granular: quem cria não é quem publica

O Foundry tem [roles próprias](https://learn.microsoft.com/azure/foundry/concepts/rbac-foundry): `Foundry Agent Consumer` só conversa com o agent, `Foundry User` cria e altera agents no project, e `Foundry Project Manager` é a mínima para publicar. São os antigos `Azure AI User` e `Azure AI Project Manager`, renomeados. Nos posts anteriores, eu fui ao mesmo tempo quem escreveu, testou e "publicou" cada agent. Em uma organização real, esses papéis precisam ser distintos.

O detalhe que muda o desenho é o que "publicar" quer dizer hoje. No [modelo atual](https://learn.microsoft.com/azure/foundry/agents/how-to/migrate-agent-applications), o agent já nasce com endpoint estável, e publicar passou a ser distribuir para Teams e Microsoft 365. O endpoint vem configurado com [`Always use latest`](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-agent#traffic-routing): quem cria uma versão nova já está atendendo os usuários com ela, sem passar por aprovação. Fixe a versão ativa em tudo que for produção. Como fixar e desafixar também é uma alteração no agent, eu não confiaria só nisso. O controle que segura é ter um project de produção em que desenvolvedores não têm `Foundry User`, e só a identidade do pipeline altera agents.

Vale também desligar a autenticação por chave no recurso. Quem tem a chave passa por cima de todas essas roles.

## Identidade por agent, não uma credencial compartilhada

Este é o ponto que resolve mais diretamente uma dor que eu carreguei ao longo da série inteira. No modelo atual, cada agent recebe a própria [Entra Agent Identity](https://learn.microsoft.com/azure/foundry/agents/concepts/agent-identity) na criação. Ela pertence ao agent, e as versões novas continuam com a mesma identidade. O que tem vida curta são os tokens, que o Agent Service obtém sem secret guardado em código ou prompt. Nos posts 1 a 4, eu insisti em least privilege e em nunca compartilhar credenciais entre agents como uma prática que você precisa lembrar de aplicar. Aqui, isso vem pronto para agents novos.

A identidade nasce sem permissão nenhuma nos recursos, e é você quem atribui as roles. Por ser a mesma entre versões, a permissão dada para a versão 3 vale para a 4, ainda que a 4 tenha tools que ninguém revisou. Três casos fogem da regra. Agents criados antes dessa mudança compartilham a identidade do project, e a migração cria outra identidade, sem levar as roles. Conexões configuradas com a managed identity do project usam essa identidade, e não a do agent. E tools com chave ou OAuth próprio seguem a credencial da conexão.

## Um catálogo governado de tools/MCP, não flags costuradas

O Foundry tem um catálogo de tools para registrar conexões e MCP servers e escolher qual subconjunto cada agent pode usar. É a versão em plataforma do que eu apliquei com `--access-level readonly` no `aks-mcp` lá no post 1. A resposta para "esse agent pode escalar um deployment?" fica na definição da versão, que é imutável e pode ser consultada daqui a seis meses.

O catálogo organiza, mas não impede. Para impedir, existem [dois controles, ambos em preview](https://learn.microsoft.com/azure/foundry/control-plane/govern-tools), e eles agem em momentos diferentes:

| Controle | Quando age | O que não cobre |
|----------|------------|-----------------|
| Azure Policy de tools aprovadas | Ao salvar um agent ou toolbox | Código de hosted agents e prompt agents com o harness do Copilot |
| `toolControls` do project | Quando a tool é chamada | Chamadas de rede que o código de um hosted agent faz por conta própria |

Você precisa dos dois, com listas alinhadas. Só com a policy, uma versão salva antes dela continua rodando. Só com o `toolControls`, o agent é salvo sem erro e quebra na execução. Na policy, aprove o endereço de cada MCP server. Incluir o tipo `mcp` na lista libera todos.

## Policy como gate de deploy, não revisão manual

Há policies nativas para [modelos permitidos](https://learn.microsoft.com/azure/foundry/how-to/model-deployment-policy), [tipos de agent](https://learn.microsoft.com/azure/foundry/how-to/agent-deployment-policy), tools e filtros de conteúdo. Nos posts anteriores, todo guardrail que eu construí era código meu, revisável só por mim. Aqui a regra vale para qualquer time, tenha ele lido esta série de blog ou não.

Confira o efeito antes de contar com o bloqueio. A policy de tools vem em `Audit`, que registra a violação e deixa salvar. Só `Deny` barra. A mudança leva até 30 minutos para valer, e o relatório de conformidade até 12 horas. Comece em `Audit`, veja quem seria afetado e depois passe para `Deny`. Nenhuma dessas policies lê o system prompt para saber se o agent trata dados do jeito certo. Isso continua sendo revisão e teste.

## Observabilidade nativa em vez de logging artesanal

No post 3, o guardrail que eu propus para o watchdog era registrar manualmente cada decisão, para depois auditar por que algo virou `info` em vez de `urgent`. O Foundry tem [tracing baseado em OpenTelemetry](https://learn.microsoft.com/azure/foundry/observability/concepts/trace-agent-concept), que mostra chamadas de modelo e de tool, e evaluators para coherence, relevance, groundedness e safety.

Ele só começa a gravar depois que você conecta um Application Insights ao project. A partir daí, decida quem lê esse workspace, por quanto tempo os dados ficam e se o conteúdo das mensagens deve ir junto, porque prompt e resposta podem ter dado de cliente. Os evaluators baseados em LLM consomem tokens e também erram, então servem melhor para apontar o que uma pessoa deve olhar. O trace mostra o que o agent chamou. A regra de negócio que decidiu `info` ainda precisa ser registrada pelo seu código.

## CI/CD com versionamento de verdade

Cada alteração em um agent cria uma versão imutável, e o endpoint aponta para uma delas. O rollback é apontar de volta para a versão anterior. O endpoint manda 100% do tráfego para uma versão, sem [divisão gradual](https://learn.microsoft.com/azure/foundry/agents/how-to/deploy-hosted-agent-production), então teste a candidata chamando a versão diretamente antes de trocar. O pipeline usa identidade própria e um project por ambiente.

Voltar a versão restaura prompt, modelo e lista de tools. Não desfaz a role que você deu à identidade do agent, a mudança no MCP server que ele chama nem o que ele já executou. A versão antiga também continua acessível para quem pode chamar o agent. Se ela tinha um problema de segurança, apague a versão.

## Provisionando o recurso e o project via Terraform

> **Nota (dezembro de 2026):** exemplo conferido com a documentação do provider `azurerm` 5.16. A superfície do Foundry muda rápido, então fixe a versão do provider e leia o `terraform plan` antes de aplicar.

No provider `azurerm`, o recurso Foundry é um `azurerm_cognitive_account` com `project_management_enabled = true`, e cada project é um `azurerm_cognitive_account_project`. Os recursos `azurerm_ai_foundry` e `azurerm_ai_foundry_project` criam o modelo clássico de hub, que [a documentação do provider](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/ai_foundry) já chama de legado:

```hcl
resource "azurerm_cognitive_account" "foundry" {
  name                       = "foundry-sre-ai"
  location                   = azurerm_resource_group.ai.location
  resource_group_name        = azurerm_resource_group.ai.name
  kind                       = "AIServices"
  sku_name                   = "S0"
  custom_subdomain_name      = "foundry-sre-ai"
  project_management_enabled = true
  local_auth_enabled         = false # só Entra ID, sem chave de API

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_account_project" "watchdog" {
  name                 = "project-watchdog-429"
  cognitive_account_id = azurerm_cognitive_account.foundry.id
  location             = azurerm_resource_group.ai.location

  identity {
    type = "SystemAssigned"
  }
}
```

O `custom_subdomain_name` é obrigatório para o Agent Service e precisa ser único no Azure, então troque o valor. Cada time novo vira mais um bloco, revisável em pull request. O Terraform cria o recurso e o project, mas as definições dos agents ficam fora do state: elas são dados do project, versionadas pelo seu pipeline com o SDK ou o `azd`.

## O que a plataforma ainda não resolve sozinha

Existem limites, porém, e "a plataforma cuida disso" é uma das frases que mais geram falsa sensação de segurança. A [proteção de serviços de IA do Defender for Cloud](https://learn.microsoft.com/azure/defender-for-cloud/ai-threat-protection) está em disponibilidade geral e alerta sobre jailbreak e vazamento de credencial, entre outros. A detecção específica para agents está em preview e [depende do Microsoft Agent 365](https://learn.microsoft.com/defender-xdr/security-for-ai/ai-agent-detection-protection). São alertas: chegam depois que alguém tentou.

Eles também não sabem se um documento gravado ontem no container do seu RAG deveria estar lá. Quem escreve na fonte de grounding consegue influenciar a resposta do agent, por isso restrinja e audite essa escrita como você faz com código. E a plataforma não pensa por você sobre quais tools um agent específico realmente precisa. Esse continua sendo o seu trabalho de design, no mesmo exercício tool-by-tool que fizemos ao longo dos quatro posts anteriores.

Para fechar com algo prático: você pode acompanhar mudanças nos filtros de conteúdo pelo Log Analytics e tratar isso como mudança de configuração de segurança. O Activity Log precisa estar sendo enviado para o workspace por uma diagnostic setting da subscription:

```kql
AzureActivity
| where ResourceProviderValue =~ "MICROSOFT.COGNITIVESERVICES"
| where OperationNameValue has_any ("raiPolicies", "raiBlocklists", "deployments")
| where OperationNameValue has_any ("write", "delete")
| where ActivityStatusValue in~ ("Success", "Succeeded")
| project TimeGenerated, Caller, OperationNameValue, _ResourceId, ActivityStatusValue
| order by TimeGenerated desc
```

O `deployments` está na lista porque trocar o filtro associado a um modelo altera o deployment, sem tocar na policy de conteúdo. A consulta não mostra versões novas de agents. Essas operações passam pelo endpoint do project, e o Activity Log só registra o que passa pelo Azure Resource Manager.

## O que pode dar errado

- **Falsa sensação de segurança**: "a plataforma cuida" é perigoso quando ninguém verifica o que a plataforma realmente está fazendo. RBAC mal configurado com roles amplas demais anula o benefício do isolamento.
- **Mudança fora do pipeline**: um agent criado pelo portal não aparece no `terraform plan`, porque agents não estão no state. Liste os agents e as versões ativas pela API do project e compare com o que o pipeline publicou.
- **Managed identity com escopo amplo demais**: cada agent ganha identity própria, mas se essa identity tiver role `Contributor` no resource group inteiro, o isolamento é ilusão.
- **Observabilidade sem ação**: tracing e evaluators geram dados. Se ninguém olha os dashboards ou configura alertas sobre eles, os dados existem mas não protegem nada.
- **Mudanças na plataforma**: o modelo de publicação e o nome das roles mudaram neste ano, e parte dos controles daqui está em preview. No código, use o ID da role em vez do nome. Reserve tempo a cada trimestre para reler essa parte do Terraform.

## Fechando a série

Cinco posts, do conceito à governança: o que é MCP e como um agent decide sozinho a sequência de chamadas; um watchdog que começou como script determinístico e só depois ganhou raciocínio, com o guardrail de nunca ganhar poder para agir; um orquestrador que correlaciona dois agents sem criar uma nova superfície de ataque; e agora a camada de plataforma que formaliza tudo isso para além do que cabe na memória de quem escreveu o código.

O fio condutor dos cinco posts é sempre o mesmo: autonomia para decidir, sim; autonomia para agir em produção, não. A menos que isso seja uma escolha explícita, auditável e revisada, nunca um acidente de configuração. Isso vale para o `--access-level readonly` em uma flag de linha de comando, e vale para o catálogo de tools de uma plataforma inteira da Microsoft, numa escala completamente diferente.

O desenho claro de escopo, tools e guardrails que fundamenta tudo isso está na série "AI por dentro", especialmente em [como projetar um AI agent do zero](/como-projetar-um-ai-agent-do-zero/) e [padrões agentic](/padroes-agentic-os-building-blocks/).

Se a sua empresa está exatamente nesse ponto, com vários times subindo agents sem coordenação e ninguém ainda sabe como olhar isso centralmente, esse é o tipo de desenho em que eu gosto de ajudar. Fico feliz em conversar se isso for útil.

**Companion repo**: o Terraform usado do post 2 ao post 5 está em um único arquivo comentado por post, em `infra/terraform/main.tf`. A parte do Foundry lá ainda usa os recursos clássicos (`azurerm_ai_foundry`) e o provider 4.x. Para um ambiente novo, use o bloco deste post.

---

*Este é o post 5 da série "MCP, Agentes e Times de Agentes para Engenheiros de Infraestrutura":*

1. [MCP e Agentes 101](/mcp-e-agentes-101-para-engenheiros-de-infra/)
2. [O Watchdog 429 Determinístico](/watchdog-429-deterministico-azure-openai/)
3. [De Script a Agente](/watchdog-agente-autonomia-decisao-guardrails/)
4. [Orquestração Multi-Agentes](/orquestracao-multi-agentes-aks-openai-correlacao/)
5. **[Governança no Microsoft Foundry](/governanca-agentes-microsoft-foundry/)**

*Repositório companion: [agentic-infra-handbook](https://github.com/ricmmartins/agentic-infra-handbook)*

*Read this post in [English](https://rmmartins.com/2026/07/28/agent-governance-microsoft-foundry/).*
