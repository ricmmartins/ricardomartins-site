---
title: "Projetos"
description: "Projetos open-source, publicações oficiais, guias, ferramentas e contribuições de Ricardo Martins sobre Azure, AI, infraestrutura, Kubernetes e DevOps."
layout: "single"
url: "/projetos/"
aliases:
  - /projects/
summary: "Projetos, publicações e contribuições open-source"
date: 2024-01-01
lastmod: 2026-12-16
ShowToc: true
ShowBreadCrumbs: false
---

Catálogo dos meus projetos open-source, publicações oficiais na Microsoft, guias de estudo, contribuições à comunidade e ferramentas. Tudo que construí ao longo de quase 20 anos trabalhando com infraestrutura e cloud.

O log completo e sempre atualizado está no [Activity Log](https://github.com/ricmmartins/activitylog).

---

## Projetos open-source

| Projeto | Descrição | Link |
|---------|-----------|------|
| onduty | Diagnóstico de servidores Linux em modo somente leitura, em um único binário. Achados com evidências, próximos passos sugeridos e explicações opcionais por AI, com modo offline | [opsonduty.github.io](https://opsonduty.github.io/) · [GitHub](https://github.com/opsonduty/onduty) |
| AKS Learning | Do zero à produção no Azure Kubernetes Service. Networking, segurança, observabilidade, escalabilidade, GitOps, workloads AI/ML e boas práticas | [aks-learning.github.io](https://aks-learning.github.io/) |
| Decodifica.Tech | Resumo diário em PT-BR das principais notícias de tecnologia, com curadoria de fontes internacionais. Cloud, IA, DevOps, segurança e engenharia de software — com podcast diário no Spotify | [decodifica.tech](https://decodifica.tech) |
| Decode the Stack | Briefing diário de tecnologia em inglês, com curadoria de fontes internacionais, análise com IA e links às notícias originais. Cloud, IA, DevOps, segurança e engenharia de software — com podcast de três apresentadores no site e no Spotify. Projeto irmão do Decodifica.Tech, com edições geradas independentemente, não traduções | [decodethestack.com](https://decodethestack.com/) |
| AI for Infra | Handbook prático de AI para engenheiros de infraestrutura. 220+ páginas, 15 capítulos, 10 cenários de troubleshooting | [github.com/ricmmartins/ai-for-infra-pros](https://github.com/ricmmartins/ai-for-infra-pros) |
| AI for Architects | Handbook de system design e infraestrutura de AI para arquitetos. 17 capítulos sobre trade-offs, inferência em escala, RAG, agentes, padrões no Azure e matrizes de decisão, em português e inglês | [github.com/ricmmartins/ai-infrastructure-for-architects](https://github.com/ricmmartins/ai-infrastructure-for-architects) |
| AI Infra Visual | Guia visual e interativo sobre infraestrutura de AI no Azure. 26 lições com cenas animadas, calculadoras, quizzes e glossário visual, em português e inglês | [github.com/ricmmartins/ai-infra-visual](https://github.com/ricmmartins/ai-infra-visual) · [site](https://ricmmartins.github.io/ai-infra-visual/pt/) |
| From Server to Cluster | Ebook de Kubernetes para profissionais Linux. 15 capítulos mapeando conceitos Linux → K8s com labs práticos | [fromservertocluster.com](https://fromservertocluster.com) |
| K8s Hackathon | Hackathon hands-on de Kubernetes. 20 desafios cobrindo 100% dos domínios CKA + CKAD + CKS | [k8shackathon.com](https://k8shackathon.com) |
| Linux Hackathon | O 1º hackathon de Linux by Microsoft, parte do programa oficial "What The Hack" | [linuxhackathon.com](https://linuxhackathon.com) |
| PTU Calculator | Estimador de PTU para Azure OpenAI. Compara PAYGO, PTU e modelos híbridos de pricing | [ptucalc.com](https://ptucalc.com) |
| Azure Cert Prep | 327 desafios hands-on cobrindo 8 exames de certificação Microsoft (AZ-900, AZ-104, AZ-305, AZ-400, AZ-700, SC-500, AI-901, AI-103). 100% de cobertura dos exames com comandos validados, cenários break-and-fix e labs com um clique no GitHub Codespaces. Gratuito e open-source | [azurecertprep.github.io](https://azurecertprep.github.io/) |
| Azure Governance Made Simple | Ebook com 30 capítulos sobre identidade, policy, IaC, custo, observabilidade e governança em escala | [azgovernance.com](https://azgovernance.com) |
| Startup-Scale Landing Zone | Landing Zone opinada para startups no Azure. Deploy em menos de 1 hora (Bicep + Terraform) | [startupscalelanding.zone](https://startupscalelanding.zone) |
| AKS Newsletter | Curadoria mensal de novidades do Azure Kubernetes Service | [aksnewsletter.com](https://aksnewsletter.com) |
| Azure Digital Natives Guide | Checklist completo para startups e equipes digital-native no Azure | [azdnguide.com](https://azdnguide.com) |
| Azure Feed | Agregador diário de atualizações dos blogs do Azure | [azurefeed.news](https://azurefeed.news) |
| Azure SRE Agent Skills | Pack de skills proativas para o Azure SRE Agent. 8 skills cobrindo revisão WAF, compliance, planejamento de capacidade, FinOps, postmortems, Defender score, governança digital-native e postura AI | [github.com/ricmmartins/azure-sre-agent-skills](https://github.com/ricmmartins/azure-sre-agent-skills) |
| Azure Service Health to Slack | Pipeline seguro do Azure Service Health para o Slack. Uma mensagem por incidente, atualizada conforme ele evolui, com Secure Webhook autenticado pelo Entra, suporte a múltiplas subscriptions e Management Groups e deploy com Bicep no Azure Container Apps. Projeto da comunidade, não é um produto oficial da Microsoft | [github.com/ricmmartins/azure-service-health-slack-bot](https://github.com/ricmmartins/azure-service-health-slack-bot) · [artigo](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/know-before-your-customers-do-a-secure-azure-service-health-to-slack-pipeline/4566890) |

---

## Blog Startups at Microsoft

Artigos publicados no blog oficial [Startups at Microsoft](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog) no Tech Community:

### AI on Azure (série em cinco partes)

Série sobre como escolher modelos e serviços para aplicações de IA no Azure, de treinamento, fine-tuning e inferência até a operação da própria infraestrutura. Os cinco artigos estão em inglês.

1. [AI on Azure 101: training, fine-tuning, inference, and where everything lives](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/ai-on-azure-101-training-fine-tuning-inference-and-where-everything-lives/4569066/)
2. [AI on Azure: models as a service](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/ai-on-azure-models-as-a-service/4569083/)
3. [AI on Azure: platforms for apps and agents](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/ai-on-azure-platforms-for-apps-and-agents/4569086/)
4. [AI on Azure: managed ML](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/ai-on-azure-managed-ml/4569087/)
5. [AI on Azure: when you own the infrastructure](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/ai-on-azure-when-you-own-the-infrastructure/4569089)

**AI Infrastructure**
- [Your AI feature will hit Azure OpenAI 429s in week one](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/your-ai-feature-will-hit-azure-openai-429s-in-week-one/4584637)
- [Azure AI Foundry: from zero to production](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-ai-foundry-from-zero-to-production/4542960)
- [Your H100s on Azure won't do distributed training. Here's probably why.](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/your-h100s-on-azure-wont-do-distributed-training-heres-probably-why-/4537502)
- [Production-grade API Gateway patterns for Microsoft Foundry](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/production-grade-api-gateway-patterns-for-microsoft-foundry/4490494)
- [When and why startups add a Gateway in front of Azure AI Foundry](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/when-and-why-startups-add-a-gateway-in-front-of-azure-ai-foundry/4489490)
- [Monitoring Azure OpenAI without switching from your existing observability platform](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/monitoring-azure-openai-without-switching-from-your-existing-observability-platf/4458898)
- [Effective Monitoring of Azure PostgreSQL for Azure OpenAI Workloads](https://techcommunity.microsoft.com/t5/startups-at-microsoft/effective-monitoring-of-azure-postgresql-for-azure-openai/ba-p/4286550)

**Azure Kubernetes Service (AKS)**
- [AKS networking made easy: Your comprehensive guide](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/aks-networking-made-easy-your-comprehensive-guide/4398603)
- [Embracing AKS built-in upgrade features and exploring custom solutions](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/embracing-aks-built-in-upgrade-features-and-exploring-custom-solutions/4398230)
- [From zero to hero: Mastering storage in AKS](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/from-zero-to-hero-mastering-storage-in-azure-kubernetes-service-aks/4397734)
- [From zero to hero with identity and access control in AKS](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/from-zero-to-hero-with-identity-and-access-control-in-azure-kubernetes-service/4386350)
- [AKS Standard vs. AKS Automatic: A Comprehensive Comparison](https://techcommunity.microsoft.com/t5/startups-at-microsoft/aks-standard-vs-aks-automatic-a-comprehensive-comparison/ba-p/4264516)
- [Understanding Identity Concepts in AKS](https://techcommunity.microsoft.com/t5/startups-at-microsoft/understanding-identity-concepts-in-aks/ba-p/4256435)
- [Choosing the Right Networking Model for AKS: Azure CNI vs. Kubenet](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/choosing-the-right-networking-model-for-azure-kubernetes-service-aks-azure-cni-v/4351872)
- [Azure Kubernetes Service: A friendly guide for Startups](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-kubernetes-service-%E2%80%93-a-friendly-guide-for-startups/4374796)
- [Highlights from KubeCon North America 2024 and Microsoft Ignite 2024](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/highlights-from-kubecon-north-america-2024-and-microsoft-ignite-2024/4355189)

**Observabilidade e monitoramento**
- [Know before your customers do: a secure Azure Service Health to Slack pipeline](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/know-before-your-customers-do-a-secure-azure-service-health-to-slack-pipeline/4566890)
- [From reactive firefighting to proactive operations: custom skills for Azure SRE Agent](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/from-reactive-firefighting-to-proactive-operations-custom-skills-for-azure-sre-a/4542961)
- [Azure Service Health has four alert types. You probably configured one.](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-service-health-has-four-alert-types-you-probably-configured-one-/4537501)
- [Your startup doesn't have an SRE team. Now what?](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/your-startup-doesnt-have-an-sre-team-now-what/4540142)
- [Your Azure VM went down and nobody knew why. Here's how to fix that.](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/your-azure-vm-went-down-and-nobody-knew-why-heres-how-to-fix-that-/4513733)
- [Azure Monitor 101: The missing guide to understanding monitoring on Azure](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-monitor-101-the-missing-guide-to-understanding-monitoring-on-azure/4462799)
- [Advanced Alerting Strategies for Azure Monitoring](https://techcommunity.microsoft.com/t5/startups-at-microsoft/advanced-alerting-strategies-for-azure-monitoring/ba-p/4268698)
- [Azure Monitor & MELT: A Comprehensive Approach to Cloud Observability](https://techcommunity.microsoft.com/t5/startups-at-microsoft/azure-monitor-amp-melt-a-comprehensive-approach-to-cloud/ba-p/4251166)
- [Azure Workbooks: Advanced Customization and Data Visualization](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-workbooks-advanced-customization-and-data-visualization-in-azure/4369588)
- [The importance of setting up service and resource health monitoring](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/the-importance-of-setting-up-service-and-resource-health-monitoring-in-azure/4372478)
- [How Azure Advisor can help you to optimize cloud resources](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/how-azure-advisor-can-help-you-to-optimize-cloud-resources/4372082)
- [A practical guide to Azure VM SKU capacity monitoring](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/a-practical-guide-to-azure-vm-sku-capacity-monitoring/4415773)
- [Azure Quota Alerts (Preview): Still overlooked, but incredibly useful](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-quota-alerts-preview-still-overlooked-but-incredibly-useful/4447140)

**Governança e segurança**
- [The flat-subscription problem](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/the-flat-subscription-problem/4513777)
- [Azure has three permission systems, and you're probably confusing them](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-has-three-permission-systems-and-youre-probably-confusing-them/4471854)
- [Role Structures, Anti-Patterns, and the 10 Governance Principles](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/role-structures-anti-patterns-and-the-10-governance-principles/4510070)
- [Marketplace governance and the cross-plane bridge](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/marketplace-governance-and-the-cross-plane-bridge/4510067)
- [Introducing the Startup-Scale Landing Zone](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/introducing-the-startup-scale-landing-zone-get-azure-right-from-day-one/4501566)
- [From Zero to Hero with Azure Landing Zones](https://techcommunity.microsoft.com/t5/startups-at-microsoft/from-zero-to-hero-with-azure-landing-zones/ba-p/4229195)
- [Building a Secure and Scalable Foundation for Your Startup on Azure](https://techcommunity.microsoft.com/t5/startups-at-microsoft/building-a-secure-and-scalable-foundation-for-your-startup-on/ba-p/4146456)
- [Demystifying Microsoft Entra ID, Tenants and Azure Subscriptions](https://techcommunity.microsoft.com/t5/startups-at-microsoft/demystifying-microsoft-entra-id-tenants-and-azure-subscriptions/ba-p/4155261)

**Networking e infraestrutura**
- [Azure for AWS engineers: the concept differences that trip everyone up](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-for-aws-engineers-the-concept-differences-that-trip-everyone-up/4582085)
- [Azure routing preference: A hidden lever for performance vs. cost trade-offs](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-routing-preference-a-hidden-lever-for-performance-vs-cost-trade-offs/4451425)
- [Azure capacity planning: Quotas, reservations, VMSS instance mix, and compute fleet](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-capacity-planning-using-quotas-reservations-vmss-instance-mix-and-compute-/4464893)
- [Azure Support Slack Bot on Azure Container Apps](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/azure-support-slack-bot-on-azure-container-apps-production-ready-guide/4436423)
- [Dynamic Multi-Cloud Networking: BGP-Enabled VPN Between Azure and AWS](https://techcommunity.microsoft.com/t5/startups-at-microsoft/dynamic-multi-cloud-networking-configuring-a-bgp-enabled-vpn/ba-p/4281443)
- [How to easily set up a VPN between Azure and AWS using managed services](https://techcommunity.microsoft.com/t5/startups-at-microsoft/how-to-easily-set-up-a-vpn-between-azure-and-aws-using-managed/ba-p/4278966)
- [Key Architectural Differences Between AWS and Azure Explained](https://techcommunity.microsoft.com/t5/startups-at-microsoft/key-architectural-differences-between-aws-and-azure-explained/ba-p/4244702)

**Custo e primeiros passos**
- [Slash Your Azure Bill: Top Tips for Startups](https://techcommunity.microsoft.com/t5/startups-at-microsoft/slash-your-azure-bill-top-tips-for-startups/ba-p/4141839)
- [Building a cost-effective & resilient Azure Infrastructure](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/building-a-cost-effective--resilient-azure-infrastructure/4376152)
- [How to automatically shut down idle VMs in Azure](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/how-to-automatically-shut-down-idle-vms-in-azure/4376055)
- [Essential Steps to Kickstart Your Azure Journey](https://techcommunity.microsoft.com/t5/startups-at-microsoft/essential-steps-to-kickstart-your-azure-journey/ba-p/4227351)
- [The Digital Native's Checklist for Azure](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/the-digital-natives-checklist-for-azure-stuff-i-wish-every-startup-knew/4406669)
- [Getting started with Azure Developer CLI (azd)](https://techcommunity.microsoft.com/blog/startupsatmicrosoftblog/getting-started-with-azure-developer-cli-azd/4392010)

---

## Outros blogs oficiais Microsoft

**All Things Azure**
- [Azure OpenAI 429 errors: why they happen and how to fix them](https://devblogs.microsoft.com/all-things-azure/azure-openai-429-errors-why-they-happen-and-how-to-fix-them/)
- [Building an operations assistant on Azure that waits for approval before it acts](https://devblogs.microsoft.com/all-things-azure/building-an-operations-assistant-on-azure-that-waits-for-approval-before-it-acts/)
- [Build your own Microsoft Docs AI assistant with Azure Container Apps and Azure OpenAI](https://devblogs.microsoft.com/all-things-azure/build-your-own-microsoft-docs-ai-assistant-with-azure-container-apps-and-azure-openai/)

**FastTrack for Azure**
- [Deploying Apache Guacamole on Azure](https://techcommunity.microsoft.com/t5/fasttrack-for-azure/deploying-apache-guacamole-on-azure/ba-p/3269613)
- [Deploy a highly available and scalable Wordpress on Azure](https://techcommunity.microsoft.com/t5/fasttrack-for-azure/deploy-a-highly-available-and-scalable-wordpress-on-azure/ba-p/2507554)
- [Implementing your own ELK Stack on Azure through CLI](https://techcommunity.microsoft.com/t5/fasttrack-for-azure/implementing-your-own-elk-stack-on-azure-through-cli/ba-p/2282939)
- [How to create a VPN between Azure and AWS using only managed solutions](https://techcommunity.microsoft.com/t5/fasttrack-for-azure/how-to-create-a-vpn-between-azure-and-aws-using-only-managed/ba-p/2281900)

---

## Microsoft Learn

**Módulos oficiais**

| Módulo | Link |
|--------|------|
| Introduction to Azure Red Hat OpenShift | [learn.microsoft.com](https://learn.microsoft.com/en-us/training/modules/introduction-to-azure-red-hat-openshift/) |
| Introduction to Azure DNS Private Resolver | [learn.microsoft.com](https://learn.microsoft.com/en-us/learn/modules/intro-to-azure-dns-private-resolver/) |
| Introduction to Azure Blueprints | [learn.microsoft.com](https://learn.microsoft.com/en-us/learn/modules/intro-to-azure-blueprints/) |
| Introduction to Azure Policy | [learn.microsoft.com](https://learn.microsoft.com/en-us/learn/modules/intro-to-azure-policy/) |
| Introduction to Azure Service Health | [learn.microsoft.com](https://learn.microsoft.com/en-us/learn/modules/intro-to-azure-service-health/) |
| Introduction to Azure Advisor | [learn.microsoft.com](https://learn.microsoft.com/en-us/learn/modules/intro-to-azure-advisor/) |

**Collections**

| Collection | Link |
|------------|------|
| Azure for AWS Professionals | [aka.ms/Azure4AWSPros](https://aka.ms/Azure4AWSPros) |
| Exam AZ-305 (Azure Solutions Architect Expert) | [aka.ms/az-305-training](https://aka.ms/az-305-training) |
| Exam AZ-400 (DevOps Solutions) | [aka.ms/az-400-training](https://aka.ms/az-400-training) |

**Architecture Center**
- [Map threats to your IT environment](https://learn.microsoft.com/en-us/azure/architecture/solution-ideas/articles/map-threats-it-environment) (responsável pela manutenção do artigo; atualização do conteúdo e dos diagramas em revisão)
- [Implement an open-source jump server solution on Azure](https://learn.microsoft.com/en-us/azure/architecture/example-scenario/infrastructure/apache-guacamole)

---

## Guias de estudo

| Guia | Idioma | Link |
|------|--------|------|
| AKS Learning Path | EN | [aks-learning.github.io](https://aks-learning.github.io/learningpath/) |
| Azure Fundamentals Study Guide | EN | [github.com/ricmmartins/study-guide-az900](https://github.com/ricmmartins/study-guide-az900) |
| Guia de Estudo AZ-900 | PT-BR | [github.com/ricmmartins/guia-estudo-az900](https://github.com/ricmmartins/guia-estudo-az900) |
| Guia de Estudo AZ-900 | PT-BR | [aka.ms/guia-az900](https://aka.ms/guia-az900) |
| AWS Cloud Practitioner Study Guide | EN | [github.com/ricmmartins/study-guide-aws-ccp](https://github.com/ricmmartins/study-guide-aws-ccp) |
| Guia Estudo Fundamentos AWS | PT-BR | [github.com/ricmmartins/guia-estudo-fundamentos-aws](https://github.com/ricmmartins/guia-estudo-fundamentos-aws) |
| Azure Readiness | EN | [aka.ms/azreadiness](https://aka.ms/azreadiness) |
| Azure Certification Guide | EN | [aka.ms/azcertification](https://aka.ms/azcertification) |
| Capacitação Azure | PT-BR | [aka.ms/capacitacaoazure](https://aka.ms/capacitacaoazure) |

---

## Red Hat e OpenShift

Contribuições para o Red Hat Cloud Experts Blog e documentação oficial do ARO na Microsoft:

- [Prerequisites Checklist to Deploy ARO Cluster](https://cloud.redhat.com/experts/aro/prereq-list/)
- [Deploying ACM and ODF for ARO Disaster Recovery](https://cloud.redhat.com/experts/aro/acm-odf-aro/)
- [Considerations when using AAD as IDP](https://mobb.ninja/docs/idp/considerations-aad-ipd/)
- [Private ARO Cluster with access via JumpHost](https://cloud.redhat.com/experts/aro/private-cluster/)
- [Create an Azure Red Hat OpenShift 4 cluster](https://learn.microsoft.com/en-us/azure/openshift/tutorial-create-cluster) (Microsoft Docs)
- [ARO with Nvidia GPU Workloads](https://mobb.ninja/docs/aro/gpu/)
- [Use GPU workloads with Azure Red Hat OpenShift](https://learn.microsoft.com/en-us/azure/openshift/howto-gpu-workloads) (Microsoft Docs)
- [Configure ARO to use Azure AD](https://mobb.ninja/docs/idp/azuread-aro/)
- [Azure Front Door with ARO](https://mobb.ninja/docs/aro/frontdoor/)
- [Setup a VPN Connection into an ARO Cluster with OpenVPN](https://mobb.ninja/docs/aro/vpn/)
- [Configure ARO to use Microsoft Entra ID Group Claims](https://cloud.redhat.com/experts/idp/group-claims/aro/)

---

## Traduções Kubernetes (PT-BR)

Contribuições para a documentação oficial do Kubernetes em português:

- [Conectando um Frontend a um Backend usando Serviços](https://kubernetes.io/pt-br/docs/tasks/access-application-cluster/connecting-frontend-backend/)
- [Acessando serviços em execução em clusters](https://kubernetes.io/pt-br/docs/tasks/access-application-cluster/access-cluster-services/)
- [Configurar um provedor de credenciais de imagem para o kubelet](https://kubernetes.io/pt-br/docs/tasks/administer-cluster/kubelet-credential-provider/)
- [Padrão Operador](https://kubernetes.io/pt-br/docs/concepts/extend-kubernetes/operator/)
- [Use o redirecionamento de porta para acessar aplicativos em um cluster](https://kubernetes.io/pt-br/docs/tasks/access-application-cluster/port-forward-access-application-cluster/)
- [Limitar o consumo de armazenamento](https://kubernetes.io/pt-br/docs/tasks/administer-cluster/limit-storage-consumption/)
- [Glossário](https://kubernetes.io/pt-br/docs/reference/glossary/?workload=true#term-app-container)

---

## Repositórios e ferramentas

- [Apache Guacamole on Azure](https://github.com/ricmmartins/apache-guacamole-azure)
- [Highly available WordPress on Azure](https://github.com/ricmmartins/highly-available-scalable-wordpress-azure/)
- [Linux VMs with cloud-init and VMSS](https://github.com/ricmmartins/linuxvm-cloud-init-vmss)
- [Linux VMs with cloud-init and Load Balancers](https://github.com/ricmmartins/linuxvm-cloud-init-loadbalancer/)
- [Linux VM with Apache and PHP using cloud-init](https://github.com/ricmmartins/linuxvm-cloud-init/)
- [ELK Stack on Azure](https://github.com/ricmmartins/elk-stack-azure)
- [GlusterFS with Azure Shared Disks](https://github.com/ricmmartins/glusterfs-azure-shared-disks)
- [Azure Governance DevOps Generator](https://github.com/ricmmartins/azuredevopsgenerator/tree/master/azuregovernance)
- [WVD Guidance Generator](https://github.com/ricmmartins/wvdguidance)
- [Azure Automation scripts for Linux VMs](https://github.com/ricmmartins/azure-automation)
- [Azure VM creation/update alerts](https://github.com/ricmmartins/azure-alerts)
- [VPN between Azure and AWS](https://github.com/ricmmartins/azure-vpn-aws)
- [Azure for IT Pro & CloudOps](https://github.com/ricmmartins/azure-for-itpro)
- [Study guide for AZ-900](https://github.com/ricmmartins/study-guide-az900)
- [Azure Readiness](https://github.com/ricmmartins/AzureReadiness)
- [Azure Governance Made Simple](https://github.com/ricmmartins/azure-governance-made-simple)
- [FastTrack for Azure Sessions](https://github.com/ricmmartins/FTALive-Sessions)
- [Linux Training](https://github.com/ricmmartins/training)

---

## Palestras

- [IaC & DevOps no Azure - Automating Deployments](https://ricardomartins9888.blob.core.windows.net/arquivos/IaC&DevOpsNoAzure-AutomatizandoDeployments.pptx)
- [Docker Containers on Azure Web App](https://ricardomartins9888.blob.core.windows.net/arquivos/ContainersDockernoAzureWebApp.pptx)
- [Azure Functions](https://ricardomartins9888.blob.core.windows.net/arquivos/AzureFunctions.pptx)
- [Azure @ Rio Cloud Meetup](https://www.slideshare.net/rmmartins/azure-rio-cloud-meetp)
- [Reference Guide for Microsoft Exam 70-533](https://www.slideshare.net/rmmartins/guia-de-referncia-para-o-exame-de-certificao-70533)
- [Nginx, Apache and Varnish](https://www.slideshare.net/rmmartins/nginx-apache-e-varnish)
- [Cloud & AWS: Da teoria à prática](https://www.slideshare.net/rmmartins/cloud-aws-da-teoria-prtica)
- [Cloud Computing & Software Livre with CloudStack - Flisol 2015](https://www.slideshare.net/rmmartins/flisol-2015)
- [Cloud Computing & Cloudstack - VI FSLDC 2015](https://www.slideshare.net/rmmartins/cloud-computing-cloudstack-como-ter-sua-nuvem-sem-tempestades)

---

## Vídeos

- [IaC & DevOps at Azure: Automating Deployments](https://www.youtube.com/watch?v=Vx2AwqwucpI)
- [Azure File Sync](https://www.youtube.com/watch?v=6lDbvF31jik)
- [Azure ARM Template Deployment from Visual Studio](https://www.youtube.com/watch?v=joZvr-sP3xE)
- [Creating a Linux VM from Azure CLI](https://www.youtube.com/watch?v=yI5yh5ddtho)
- [Azure Container Instance creation](https://asciinema.org/a/131745)
- [Azure template deployment from CLI](https://asciinema.org/a/133924)
- [Creation of a Linux VM (Ubuntu) from Azure CLI](https://asciinema.org/a/126545)

---

> Todos os repositórios no meu [GitHub](https://github.com/ricmmartins?tab=repositories)
