---
slug: "system-design-na-pratica-como-pensar-sistemas-em-escala"
aliases:
  - "/posts/system-design-na-pratica-como-pensar-sistemas-em-escala/"
title: "System design na prática: como pensar sistemas em escala"
description: "O framework completo pra abordar qualquer problema de system design: de capacity planning a trade-offs. O primeiro artigo da série System Design na Prática."
date: 2026-05-20T10:00:00-04:00
categories:
  - Carreira
  - Arquitetura
tags:
  - system-design
  - entrevista
  - arquitetura
  - escalabilidade
series:
  - "System Design na Prática"
---

Você está numa entrevista. O entrevistador vira e fala: "Design a video-sharing platform like YouTube." Você tem 45 minutos. O que faz primeiro?

Se você começar pelas caixinhas do diagrama, vai desenhar um sistema sem saber se ele recebe 10 ou 10.000 uploads por segundo. São arquiteturas diferentes, e o entrevistador vai perceber na primeira pergunta sobre escala.

O que ele avalia é como você decide com o problema ainda em aberto. Este artigo monta um roteiro pra isso, e o resto da série **System Design na Prática** aplica o mesmo roteiro em YouTube, WhatsApp, Uber, Twitter e um URL shortener.

**tl;dr:** em system design, você quase sempre acerta o rumo quando faz quatro coisas na ordem certa: esclarece requisitos, calcula a ordem de grandeza, separa write path e read path, e aprofunda no componente que quebra primeiro.

## Por que system design importa

Se você está mirando vaga sênior em empresa de tecnologia fora do Brasil, conte com uma entrevista de system design. A de código mostra se você programa. Esta mostra se você consegue construir algo que aguenta produção com restrição de tempo, custo e gente.

Dois candidatos podem chegar a designs diferentes e os dois passarem. O entrevistador quer ver:

- Como você **decompõe** um problema ambíguo
- Quais **trade-offs** você identifica e como decide entre eles
- Se você entende as **implicações** das suas escolhas em escala
- Se consegue **comunicar** decisões técnicas com clareza

## O framework: 4 fases em 45 minutos

O roteiro abaixo serve pra praticamente qualquer sistema. Vale decorar a ordem, porque em 45 minutos você não quer gastar tempo decidindo o que vem depois.

### Fase 1: Esclarecer requisitos (5-7 minutos)

Nunca comece a desenhar sem perguntar. O entrevistador deliberadamente deixa o problema vago pra ver se você busca clareza.

**Perguntas funcionais**: o que o sistema faz:

- Quais são as funcionalidades core? (upload, streaming, busca?)
- Quem são os usuários? (web, mobile, API?)
- Qual o fluxo principal? (upload → processamento → visualização?)

**Perguntas não-funcionais**: como o sistema se comporta:

- Qual a escala? (DAU, requests/segundo, volume de dados)
- Qual a latência aceitável? (real-time? segundos? minutos?)
- Qual o nível de disponibilidade? (99.9%? 99.99%?)
- Consistência é mais importante que disponibilidade, ou vice-versa?

**Perguntas de escopo**: o que NÃO fazer:

- Precisamos de feature X nesse design? (livestreaming, comentários, recommendations?)
- Qual é o out-of-scope explícito?

Cada resposta elimina uma parte do design. Se o entrevistador diz que o vídeo pode demorar 10 minutos pra ficar disponível, o processamento sai do caminho do request e vai pra uma fila. Se diz que precisa ser imediato, você acabou de ganhar o problema mais difícil da entrevista.

### Fase 2: Estimativas e capacity planning (5 minutos)

É conta de guardanapo. Errar por 2x não muda a arquitetura. Errar por 100x muda.

**Os números que você precisa ter na cabeça:**

| Recurso | Valor aproximado |
|---------|-----------------|
| 1 dia | 86.400 segundos (~100k pra facilitar) |
| 1 mês | ~2.6 milhões de segundos |
| QPS de 1M requests/dia | ~12 requests/segundo |
| 1 char (UTF-8) | 1-4 bytes |
| 1 tweet/post curto | ~1 KB |
| 1 foto (comprimida) | ~200 KB |
| 1 minuto de vídeo (720p) | ~50 MB |
| 1 TB | 1 trilhão de bytes |
| Leitura de SSD | ~0.1 ms |
| Round-trip na mesma região | ~1-5 ms |
| Round-trip cross-continent | ~100-150 ms |
| Leitura de disco (HDD) | ~5-10 ms |

**Como calcular:**

Exemplo: "1 milhão de uploads por dia"

```
1.000.000 uploads / 100.000 segundos = ~10 uploads/segundo (média)
Pico: 3-5x a média = ~30-50 uploads/segundo
Se cada vídeo tem em média 500 MB:
  Storage/dia = 1M × 500 MB = 500 TB/dia
  Storage/ano = ~180 PB
  Banda de entrada = 10 uploads/s × 500 MB = 5 GB/s = ~40 Gbps (média)
  Banda no pico: ~120-200 Gbps
```

O storage descarta disco local e pede blob storage. A banda decide outra coisa: se o vídeo passar pelos seus API servers, você vai dimensionar a frota inteira pra copiar bytes. Por isso o cliente sobe o arquivo direto no blob storage com uma pre-signed URL, e a API só autoriza e grava metadados. O [artigo do YouTube](/system-design-youtube-streaming-de-video-em-escala/) detalha esse fluxo.

Repare que essa conta não inclui réplicas nem as versões transcodificadas do vídeo. Diga isso em voz alta na entrevista, porque o número real é um múltiplo desse.

**A fórmula universal:**

```
QPS = (requests diários) / 86.400
Pico QPS = QPS médio × fator de pico (geralmente 2-5x)
Storage = (itens/dia) × (tamanho médio) × (retenção em dias)
Bandwidth = QPS × tamanho médio da resposta
Requests em voo = QPS × latência (Lei de Little)
```

A última linha liga latência a capacidade. Com 1.000 requests/segundo e 200 ms de latência, você tem 200 requests em voo. Se a dependência ficar lenta e a latência subir pra 2 segundos, são 2.000, com o mesmo tráfego. É assim que um banco lento esgota o connection pool de uma aplicação que não mudou nada.

### Fase 3: High-level design (15-20 minutos)

Agora desenhe, começando pelo fluxo de dados. "Load Balancer → API Server → Database" cabe em qualquer sistema e por isso não explica o seu.

Pergunte-se:
1. Quais são os **write paths**? (dados entrando no sistema)
2. Quais são os **read paths**? (dados saindo pro usuário)
3. Onde está a **assimetria**? (read-heavy? write-heavy? ambos?)

**Componentes que você vai usar em quase todo design:**

| Componente | Quando usar |
|------------|-------------|
| **Load Balancer** | Distribuir tráfego entre múltiplas instâncias |
| **API Gateway** | Rate limiting, autenticação, roteamento |
| **Cache (Redis/Memcached)** | Dados lidos com frequência que mudam pouco |
| **Message Queue (Kafka/SQS)** | Desacoplar producers de consumers, processar async |
| **CDN** | Conteúdo estático próximo do usuário (imagens, vídeos, JS) |
| **Blob Storage (S3)** | Arquivos grandes, mídia, backups |
| **Search Index (Elasticsearch)** | Full-text search, queries complexas |
| **Database SQL** | Dados relacionais, transações ACID, joins complexos |
| **Database NoSQL** | Alta escala de escrita, esquema flexível, key-value |

Desenhe o write path e o read path como fluxos separados. Num sistema com 100 leituras pra cada escrita, o read path ganha cache, réplica e CDN, e o write path ganha fila e particionamento. No mesmo desenho, você acaba escalando os dois juntos e pagando por capacidade que só um deles usa.

### Fase 4: Deep dives (15-20 minutos)

O entrevistador vai pedir pra aprofundar em uma ou duas áreas. As mais comuns:

- **Database schema e sharding strategy**: como particionar dados?
- **Caching strategy**: o que cachear, invalidação, cache stampede?
- **Failure handling**: o que acontece quando X falha?
- **Scaling bottlenecks**: onde o sistema quebra primeiro?
- **Consistency model**: eventual vs strong, e as implicações?

Se ele deixar você escolher, vá no componente que quebra primeiro com os números da fase 2, e diga como ele quebra. "O banco é o gargalo" é pouco. "Com 50 mil escritas por segundo numa chave só, a partição dessa chave satura enquanto as outras ficam ociosas" abre uma conversa sobre hot partition.

## Os trade-offs fundamentais

### Consistência vs. Disponibilidade (CAP Theorem)

O CAP costuma ser resumido como "escolha dois de três", e isso confunde. Você não escolhe ter ou não partição de rede, porque ela acontece. A escolha é o que o sistema faz durante a partição:

- **CP (Consistência + Partição):** o sistema prefere bloquear ou falhar algumas requests a responder com dados inconsistentes. Bom pra: transações financeiras, inventário.
- **AP (Disponibilidade + Partição):** o sistema continua respondendo mesmo com dados possivelmente stale. Bom pra: feeds, likes, view counts.

**Como isso aparece na entrevista:**

> "Quando um usuário posta um vídeo, ele precisa aparecer imediatamente pra todo mundo?"

Quase sempre a resposta é não, e consistência eventual basta. Mas o autor precisa ver o próprio vídeo na hora, senão ele posta de novo. Isso se chama read-your-writes, e você resolve lendo do primário só pra quem acabou de escrever, sem pagar consistência forte pra todo mundo.

Já num débito em conta, responder com saldo velho é pior do que recusar a transação. Aí é CP.

O CAP só fala do momento da partição. No resto do tempo, a troca é entre consistência e latência: esperar a confirmação de uma réplica em outro continente custa os 100-150 ms da tabela lá de cima, em toda escrita. O nome disso é PACELC, e é a pergunta que aparece no dia a dia.

### Latência vs. Throughput

- **Latência:** quanto tempo leva uma única request
- **Throughput:** quantas requests o sistema processa por segundo

Batching mostra a troca: juntar 100 escritas num commit só aumenta o throughput, mas a primeira escrita espera as outras 99.

O que derruba produção é a saturação. Perto de 100% de utilização, qualquer variação no tráfego vira fila, e a latência sobe muito mais rápido que a carga. Por isso você dimensiona com folga e olha p99, porque a média esconde a fila.

### SQL vs. NoSQL

A pergunta que decide é: você conhece todas as queries antes de modelar? Em NoSQL você desenha a chave em função do access pattern. Se uma query nova não cabe na chave, você cria um índice, duplica o dado ou faz um scan caro.

| Critério | SQL (PostgreSQL, MySQL) | NoSQL (DynamoDB, Cassandra, MongoDB) |
|----------|------------------------|--------------------------------------|
| Schema | Estruturado, definido upfront | Flexível, schemaless |
| Escala de escrita | Vertical por padrão; horizontal exige sharding | Horizontal, se a chave distribuir bem |
| Queries complexas | Excelente (JOINs, aggregations) | Limitado (denormalize tudo) |
| Transações | ACID nativo | Depende do banco (veja abaixo) |
| Melhor pra | Dados relacionais, financeiro, inventário | Alta escala, time-series, sessões, cache |

"NoSQL não tem transação" é informação velha. O DynamoDB agrupa [até 100 ações numa operação tudo ou nada](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html), dentro de uma conta e região, e o MongoDB tem [transações entre documentos e shards](https://www.mongodb.com/docs/manual/core/transactions/). O limite prático é outro: elas custam mais e disputam as mesmas chaves, então não modele o caminho quente em cima delas.

**Regra de bolso:** se as queries ainda vão mudar ou precisam de JOIN, comece com SQL. Se o acesso é sempre key→value ou key→list e a escrita não cabe num primário, vá de NoSQL.

### Push vs. Pull (Fan-out)

Quando alguém posta conteúdo que followers precisam ver:

- **Fan-out on write (push):** no momento do post, escreve na timeline de cada follower. Leitura rápida, escrita cara. Bom quando número de followers é limitado.
- **Fan-out on read (pull):** na hora de ler, busca posts de quem você segue. Escrita rápida, leitura cara. Bom quando muita conta quase nunca abre a timeline, porque você não gasta escrita com quem não lê.
- **Híbrido:** push pra maioria, pull pra celebridades. Com push puro, um post de quem tem 30 milhões de followers vira 30 milhões de escritas, e a fila atrasa o post de todo mundo. O [artigo do Twitter](/system-design-twitter-feed-de-noticias-em-escala/) mostra a versão completa.

### Cache: onde, o que, e quando invalidar

Cache tira carga do banco e, em troca, cria uma segunda cópia do dado que pode divergir.

**Estratégias de caching:**

- **Cache-aside:** aplicação verifica cache → se miss, busca no DB → escreve no cache. Simples, flexível.
- **Write-through:** toda escrita passa pelo cache e pelo DB antes de confirmar. A leitura seguinte acerta o cache, mas a escrita fica mais lenta, e se uma das duas gravações falhar você precisa tratar a divergência.
- **Write-behind:** escreve no cache, confirma, e grava no DB depois. É rápido, e o que ainda não foi gravado se perde se o nó do cache cair.

**Invalidação (o problema difícil):**

- TTL (time-to-live): simples mas pode servir dados stale
- Event-driven: invalida quando dado muda. Mais complexo, mais correto.
- Versioning: cada write gera uma chave nova. Nunca invalida, mas ocupa memória até a versão antiga expirar.

**Duas falhas pra ter na ponta da língua:**

- **Cache stampede:** uma chave muito lida expira e milhares de requests vão ao banco ao mesmo tempo pra recalcular o mesmo valor. Deixe só um recalcular (lock ou lease por chave) e varie o TTL pra que as chaves não expirem juntas.
- **Escrita velha por cima da nova:** no cache-aside, a request A dá miss e lê o valor antigo do banco. Antes de A gravar no cache, B atualiza o banco e apaga a chave. Aí A grava o valor antigo, e ele fica lá até o TTL. Por isso até cache com invalidação por evento precisa de TTL. O Facebook resolveu as duas falhas com leases, no paper [Scaling Memcache at Facebook](https://www.usenix.org/conference/nsdi13/scaling-memcache-facebook).

## Números pra entrevista

| SLA | Downtime/ano |
|-----|-------------|
| 99% | 3.65 dias |
| 99.9% | 8.76 horas |
| 99.99% | 52.6 minutos |
| 99.999% | 5.26 minutos |

| Operação | Latência |
|----------|----------|
| L1 cache | ~1 ns |
| L2 cache | ~4 ns |
| RAM | ~100 ns |
| SSD random read | ~100 μs |
| HDD seek | ~10 ms |
| São Paulo → Virginia (round-trip) | ~120 ms |
| São Paulo → Tokyo (round-trip) | ~280 ms |

SLA de dependências em série se multiplica. Três serviços de 99,9% no mesmo request dão 99,7%, ou seja, umas 26 horas por ano em vez de 9. Se o requisito é 99,99%, essa cadeia já não atende, e você precisa de redundância, fallback ou menos dependência síncrona.

## Erros comuns (e como evitar)

**1. Pular pra solução sem entender o problema**
→ Gaste 5-7 minutos em requisitos. Descobrir aos 30 minutos que o sistema é read-heavy custa o design inteiro.

**2. Over-engineering**
→ Se o sistema tem 1000 usuários, você não precisa de Kafka, sharding, e 3 camadas de cache. Diga qual número faria você adicionar cada peça, por exemplo "separo leitura em réplica quando o primário passar de 70% de CPU".

**3. Ignorar failure modes**
→ Pra cada componente, pergunte: "o que acontece se isso cair?" Se não tem resposta, seu design tem um single point of failure.

**4. Não quantificar**
→ "Muito tráfego" não é um requisito. "50.000 requests/segundo com p99 < 200ms" é.

**5. Design perfeito que não cabe no tempo**
→ Feche o design completo até o minuto 30 e use o resto em um ou dois deep dives. Metade de um design perfeito não mostra como as peças se conectam.

## Template pra usar em qualquer problema

Copie isso no começo da entrevista, ou no topo do design doc:

```
1. REQUIREMENTS
   - Funcional: [o que o sistema faz]
   - Não-funcional: [escala, latência, disponibilidade]
   - Escopo: [o que NÃO fazer]

2. ESTIMATIVAS
   - QPS (média e pico)
   - Storage (total e crescimento)
   - Bandwidth

3. HIGH-LEVEL DESIGN
   - Write path: [fluxo de escrita]
   - Read path: [fluxo de leitura]
   - Componentes principais

4. DEEP DIVES
   - Database design + sharding
   - Caching strategy
   - Failure handling
   - Scaling plan

5. TRADE-OFFS E DECISÕES
   - Por que X e não Y?
   - Quais as limitações?
   - Como evoluir no futuro?
```

## Os outros artigos da série

- [YouTube](/system-design-youtube-streaming-de-video-em-escala/): CDN, transcoding pipeline, adaptive bitrate, pre-signed URLs
- [WhatsApp](/system-design-whatsapp-messaging-em-tempo-real/): WebSockets, message queues, presença online, criptografia E2E
- [Uber](/system-design-uber-geolocalizacao-e-matching-em-tempo-real/): geospatial indexes, matching em tempo real, ETA
- [Twitter/X](/system-design-twitter-feed-de-noticias-em-escala/): fan-out, timeline service, caching em escala
- [URL Shortener](/system-design-url-shortener-simplicidade-em-escala/): hashing, read-heavy optimization, analytics

Se for ler só um depois deste, leia o do YouTube e tente fazer a fase 2 sozinho antes de ver a conta do artigo.

## Leitura complementar

- [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/)
- [Designing Data-Intensive Applications](https://dataintensive.net/)
- [System Design Primer](https://github.com/donnemartin/system-design-primer)

---

*Esse artigo é o primeiro da série [System Design na Prática](/series/system-design-na-prática/). No próximo, vamos dissecar como o YouTube entrega 500 horas de vídeo por minuto pra bilhões de usuários.*
