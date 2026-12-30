---
slug: "system-design-uber-geolocalizacao-e-matching-em-tempo-real"
aliases:
  - "/posts/system-design-uber-geolocalizacao-e-matching-em-tempo-real/"
title: "System design: Uber, geolocalização e matching em tempo real"
description: "Como projetar um sistema de ride-sharing que encontra o motorista mais próximo em segundos, rastreia milhões de veículos em movimento, e calcula ETAs precisos em tempo real."
date: 2026-05-26T10:00:00-04:00
categories:
  - Carreira
  - Arquitetura
tags:
  - system-design
  - entrevista
  - geolocation
  - matching
  - arquitetura
series:
  - "System Design na Prática"
---

"Design a ride-sharing platform like Uber."

Se YouTube é sobre **throughput de dados** e WhatsApp sobre **latência de mensagens**, Uber é sobre **dados em movimento**. Literalmente. Milhões de carros se movendo simultaneamente, e o sistema precisa saber onde cada um está, a cada segundo, pra conectar passageiros e motoristas em tempo real.

O desafio do Uber é único porque combina:
- **Geolocalização em tempo real** (milhões de pontos se movendo)
- **Matching otimizado** (encontrar o melhor motorista, não apenas o mais próximo)
- **Cálculo de rota e ETA** (com condições de tráfego variando)
- **Pricing dinâmico** (oferta e demanda flutuando por região e minuto)

Tudo isso com **menos de 3 segundos** entre o passageiro apertar "pedir corrida" e a oferta chegar no celular do melhor motorista. O aceite depende de uma pessoa e leva mais uns 10 a 15 segundos, então fica fora desse orçamento.

Vamos aplicar o [framework](/system-design-na-pratica-como-pensar-sistemas-em-escala/).

**tl;dr:** Uber é três sistemas juntos: ingestão massiva de localização, matching com consistência forte e tracking eventual por streaming. O desenho bom separa essas três pressões logo no começo.

## Fase 1: Esclarecer requisitos

### Requisitos funcionais

| Funcionalidade | Detalhe |
|---------------|---------|
| Solicitar corrida | Passageiro informa origem e destino, recebe motorista |
| Matching | Sistema encontra motorista ideal (próximo + disponível) |
| Tracking em tempo real | Passageiro vê motorista se movendo no mapa |
| ETA | Tempo estimado de chegada (pickup e destino) |
| Pricing | Estimativa de preço antes de confirmar, surge pricing |
| Histórico | Registro de corridas passadas, recibos |

### Requisitos não-funcionais

| Requisito | Target |
|-----------|--------|
| Escala | 100M+ usuários, 5M motoristas ativos |
| Corridas/dia | 20 milhões |
| Latência de matching | < 3 segundos até a oferta chegar no motorista (sem contar o aceite) |
| Location updates | A cada 3-4 segundos por motorista ativo |
| Disponibilidade | 99.99% (downtime = motoristas sem renda) |
| Consistência | Forte pra matching (1 corrida → 1 motorista), eventual pra tracking |

### Fora do escopo

- Uber Eats (delivery tem constraints diferentes)
- Pagamentos (gateway externo)
- Rating e review
- Chat in-app entre rider e driver
- Múltiplas paradas

### A restrição que muda tudo

Diferente de YouTube/WhatsApp onde dados são estáticos após serem criados (vídeo uploaded fica no mesmo lugar, mensagem enviada não muda), no Uber **os dados se movem**. A posição de cada motorista muda a cada 3-4 segundos. Um dado de 30 segundos atrás está errado: a 40 km/h, o carro já andou mais de 300 metros. Todo índice de posição precisa de prazo de validade.

## Fase 2: Estimativas

### Location updates (o fluxo mais intenso)

```
Motoristas ativos simultaneamente (pico): 2.000.000
Update de localização: a cada 4 segundos
Location writes/segundo: 2M / 4 = 500.000/s

Cada update: ~200 bytes (lat, lng, heading, speed, timestamp, driver_id)
Bandwidth de ingestão: 500K × 200 bytes = ~100 MB/s
```

500 mil writes geoespaciais por segundo. Esse é o heartbeat do sistema.

### Matching

```
Corridas/dia: 20.000.000
Corridas/segundo: 20M / 86.400 ≈ 230/s (média)
Pico (sexta à noite, chuva): 230 × 10 = ~2.300/s

Cada matching precisa:
  1. Query geoespacial: "motoristas disponíveis num raio de 3km"
  2. Ranking: quem é o melhor match
  3. Notify driver: enviar request
  4. Timeout: esperar aceite (10-15s)
  5. Fallback: se recusar, próximo da lista
```

### Storage

```
Corridas/dia: 20M × ~2 KB metadata = 40 GB/dia
Location history: 500K updates/s × 200 bytes × 86.400s = ~8.6 TB/dia (raw)
  → Geralmente só último ponto é guardado em real-time
  → Essa conta usa o pico o dia todo, então é o teto
  → Histórico é amostrado (1 ponto/30s vs 1/4s) = ~1.15 TB/dia
```

## Fase 3: High-level design

O sistema tem três fluxos principais:

1. **Location ingestion**: motoristas reportando posição continuamente
2. **Ride matching**: encontrar e atribuir motorista ao passageiro
3. **Real-time tracking**: passageiro acompanhando motorista no mapa

### Arquitetura geral

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 780" role="img" aria-label="Arquitetura de ingestão de localização, matching e tracking em tempo real" style="max-width:100%;height:auto;" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#666666" />
</marker>
</defs>
<rect x="10" y="10" width="960" height="385" rx="8" fill="#f5f5f5" stroke="#666666" />
<text x="30" y="35" font-size="14" font-weight="bold" fill="#333333">LOCATION INGESTION (contínuo)</text>
<g>
<rect x="40" y="100" width="150" height="56" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="115" y="132" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Driver App</text>
</g>
<g>
<rect x="300" y="100" width="180" height="56" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="390" y="132" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Location Service</text>
</g>
<g>
<rect x="620" y="65" width="220" height="56" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="730" y="97" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Geospatial Index</text>
</g>
<g>
<rect x="620" y="161" width="220" height="56" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="730" y="193" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Location History DB</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="196" y1="128" x2="306" y2="128" />
<line x1="486" y1="118.1" x2="626" y2="103.7" />
<line x1="485.9" y1="145.2" x2="625.9" y2="170.3" />
</g>
<text x="245" y="114" text-anchor="middle" font-size="10" fill="#555">cada 4s</text>
<rect x="10" y="245" width="960" height="336" rx="8" fill="#f5f5f5" stroke="#666666" />
<text x="30" y="270" font-size="14" font-weight="bold" fill="#333333">RIDE MATCHING</text>
<g>
<rect x="40" y="385" width="150" height="56" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="115" y="417" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Rider App</text>
</g>
<g>
<rect x="230" y="385" width="150" height="56" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="305" y="417" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Ride Service</text>
</g>
<g>
<rect x="430" y="385" width="180" height="56" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="520" y="417" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Matching Service</text>
</g>
<g>
<rect x="690" y="315" width="210" height="50" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="795" y="336.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Geospatial Index</text>
<text x="795" y="351.5" text-anchor="middle" font-size="10" fill="#555">query</text>
</g>
<g>
<rect x="690" y="405" width="210" height="50" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="795" y="434" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">ETA Service</text>
</g>
<g>
<rect x="690" y="495" width="210" height="50" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="795" y="524" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Pricing Service</text>
</g>
<g>
<rect x="430" y="495" width="210" height="56" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="535" y="519.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Notify Driver</text>
<text x="535" y="534.5" text-anchor="middle" font-size="10" fill="#555">WebSocket / Push</text>
</g>
<g>
<rect x="230" y="495" width="150" height="56" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="305" y="527" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Ride DB</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="196" y1="413" x2="236" y2="413" />
<line x1="386" y1="413" x2="436" y2="413" />
<line x1="305" y1="447" x2="305" y2="501" />
<line x1="615.8" y1="387.6" x2="706.6" y2="363.5" />
<line x1="616" y1="418.9" x2="696" y2="423.9" />
<line x1="597.6" y1="443.2" x2="736.3" y2="497.2" />
<line x1="725.2" y1="492.8" x2="586.4" y2="438.8" />
<line x1="424" y1="523" x2="374" y2="523" />
</g>
<text x="390" y="515" font-size="10" fill="#555">Accept/Reject</text>
<rect x="10" y="605" width="960" height="145" rx="8" fill="#f5f5f5" stroke="#666666" />
<text x="30" y="630" font-size="14" font-weight="bold" fill="#333333">REAL-TIME TRACKING</text>
<g>
<rect x="70" y="665" width="160" height="52" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="150" y="695" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Rider App</text>
</g>
<g>
<rect x="400" y="665" width="180" height="52" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="490" y="695" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Tracking Service</text>
</g>
<g>
<rect x="730" y="665" width="180" height="52" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="820" y="695" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Location Service</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="724" y1="691" x2="574" y2="691" />
<line x1="394" y1="691" x2="224" y2="691" />
</g>
<text x="315" y="675" text-anchor="middle" font-size="10" fill="#555">WebSocket</text>
</svg>

### Componentes principais

| Componente | Responsabilidade |
|-----------|-----------------|
| **Location Service** | Ingere e armazena posições de motoristas |
| **Geospatial Index** | Busca rápida: "quem está perto de X?" |
| **Matching Service** | Algoritmo de atribuição driver↔rider |
| **ETA Service** | Calcula tempo estimado com base em rota + tráfego |
| **Pricing Service** | Calcula tarifa, surge pricing |
| **Ride Service** | Gerencia ciclo de vida da corrida |
| **Tracking Service** | Streaming de posição pro rider durante corrida |
| **Notification Service** | Push/WebSocket pra driver aceitar/recusar |

## Deep Dive 1: Geospatial Index - o coração do sistema

O problema mais importante: dado um ponto (localização do passageiro), encontrar rapidamente todos os motoristas disponíveis num raio.

### Naive approach (por que não funciona)

```sql
SELECT * FROM drivers
WHERE status = 'available'
  AND ST_Distance(location, POINT(-23.55, -46.63)) < 3000  -- 3km
ORDER BY ST_Distance(location, POINT(-23.55, -46.63))
LIMIT 10;
```

Com 2 milhões de motoristas e 2.300 queries/segundo no pico, jogar isso direto num índice espacial on-disk vira gargalo. PostGIS ajuda bastante em muitos cenários, mas aqui o custo de manter o índice atualizado 500K vezes por segundo pesa demais.

### Solução: dividir o mundo em células

Em vez de calcular distância pra todos os motoristas, **pré-organize** os motoristas em regiões geográficas. Assim a query vira: "quais motoristas estão na minha célula e nas adjacentes?": lookup local nas células vizinhas em vez de scan global.

### Opção 1: Geohash

Geohash converte coordenadas (lat, lng) num string que representa uma célula retangular:

```
(-23.5505, -46.6333) → "6gyf4b" (célula de ~1.1km × 0.6km com 6 chars)
(-23.5510, -46.6340) → "6gyf4b" (mesma célula, estão próximos)
(-23.5505, -46.5900) → "6gyf5b" (~4.4 km a leste, só o prefixo "6gyf" em comum)
```

**Propriedade chave:** pontos com o mesmo prefixo estão próximos. Isso transforma uma query geoespacial numa **query de string prefix**, que qualquer banco faz rápido com B-tree.

O contrário não vale: dois carros a 10 metros um do outro, em lados opostos da borda de uma célula, podem ter prefixos bem diferentes. Por isso a busca sempre inclui as células vizinhas.

**Busca de motoristas próximos:**

```
1. Calcular geohash do passageiro com 5 chars: "6gyf4" (~4.5km × 4.9km em São Paulo)
2. Identificar as 8 células vizinhas
3. Buscar motoristas nessas 9 células
4. Filtrar por distância real (distância euclidiana/haversine)
5. Rankear
```

O tamanho da célula sai do raio da busca. Com 6 chars, as 9 células cobrem ~3.4 km × 1.8 km. Se o passageiro estiver perto da borda, a cobertura garantida pro norte e pro sul é de só ~600 metros, e a busca de 3 km perderia motoristas sem dar erro nenhum. Com 5 chars, qualquer ponto a até ~4.5 km está coberto, e o filtro por distância descarta o excesso.

### Opção 2: Quadtree

Uma árvore onde cada nó divide o espaço em 4 quadrantes. Áreas com mais motoristas são subdivididas mais finamente.

```
        [Mundo inteiro]
       /    |    |    \
    [NW]  [NE]  [SW]  [SE]
                  |
          /   |   |   \
        ...  ...  ...  [São Paulo Centro]
                            |
                    /    |    |    \
                 [Pinheiros][Consolação][Bela Vista][Liberdade]
```

**Vantagens sobre geohash:**
- Adapta granularidade à densidade (centro tem células menores que zona rural)
- Eficiente pra range queries (percorre a árvore, poda branches fora do raio)

**Desvantagens:**
- Mais complexo de implementar e distribuir
- Rebalanceamento quando densidade muda (eventos, horário de pico)

### Opção 3: H3 (Uber's choice)

O Uber desenvolveu internamente o [H3](https://h3geo.org/), um sistema de indexação hexagonal hierárquico.

**Por que hexágonos?**

- Quadrados (geohash) têm vizinhos a distâncias desiguais (diagonal > lateral)
- **Hexágonos** têm todos os vizinhos à mesma distância do centro
- Isso elimina edge cases em boundary: "motorista está a 100m mas numa célula 'longe'"

```
Resoluções H3 (área média por célula):
  Res 7: ~5.16 km² (bom pra oferta/demanda por zona)
  Res 8: ~0.74 km² (bom pra buscar candidatos)
  Res 9: ~0.105 km² (bom pra agrupar pontos de embarque)
  Res 12: ~307 m² (tracking bem preciso)
```

Os valores são as [médias da documentação do H3](https://h3geo.org/docs/core-library/restable/).

**O fluxo com H3:**

```
1. Driver reporta (lat, lng)
2. Sistema calcula H3 index na resolução 8: "88a8100c03fffff"
3. Armazena: driver_id → h3_cell mapping
4. Rider pede corrida em (lat, lng)
5. Sistema calcula H3 cell do rider + k-ring (vizinhos num raio k)
6. Busca todos drivers nos cells do k-ring
7. Ranking por distância real + ETA
```

**Qual resolução e qual k?** Calculando com a biblioteca do H3 no centro de São Paulo, pra cobrir um raio de 3 km inteiro:

| Resolução | k necessário | Células consultadas |
|---|---|---|
| 8 | 5 | 91 |
| 9 | 11 | 397 |

Um `k=2` na resolução 9 cobre só ~2 km², um raio de uns 800 metros. É um erro silencioso: o sistema responde "nenhum motorista disponível" com um carro livre a 1 km. Na prática, comece com k pequeno e aumente até juntar candidatos suficientes. No centro, para no k=1. No subúrbio, vai até o limite.

### Implementação do index em memória

Com 2M de motoristas atualizando a cada 4 segundos, o geospatial index precisa ser **in-memory**. Disco é lento demais pra 500K updates/s.

```
Estrutura: HashMap<H3Cell, Map<DriverID, last_update>>

Update (driver moveu):
  1. Adiciona no cell novo, com o horário do update
  2. Remove do cell antigo
  
Query (rider quer corrida):
  1. Calcula as células do anel: h3.grid_disk("88a8100c03fffff", k)
  2. Pra cada célula: drivers com update nos últimos 15 segundos
  3. Junta, remove repetidos e ordena por distância
```

**Sharding do index:**

O mundo é grande demais pra um server. Shard por região geográfica:
- Shard "São Paulo": cobre as células H3 da região metropolitana
- Shard "Rio de Janeiro": cobre cells do Rio
- Cada shard é um cluster Redis ou serviço in-memory dedicado

Dividir por região tem um custo: os shards não recebem carga igual. São Paulo às 18h de sexta trabalha muito mais que uma região inteira de madrugada, então as metrópoles precisam ser subdivididas. E um passageiro perto da divisa precisa consultar os dois shards.

## Deep Dive 2: Matching Algorithm

Encontrar motorista não é simplesmente "o mais perto". O matching precisa otimizar múltiplos fatores.

### Fatores de ranking

| Fator | Peso | Motivo |
|-------|------|--------|
| Distância (ETA de pickup) | Alto | Passageiro não quer esperar |
| Rating do motorista | Médio | Qualidade do serviço |
| Direção do movimento | Médio | Motorista indo na direção certa é melhor que um parado |
| Taxa de aceitação | Médio | Motorista que cancela muito não recebe prioridade |
| Tipo do veículo | Filtro | UberX vs Black vs Pool |
| Tempo ocioso | Baixo | Justiça: motorista esperando há mais tempo tem prioridade |

### O fluxo de matching

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 866" role="img" aria-label="Fluxo de matching de corrida" style="max-width:100%;height:auto;" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#666666" />
</marker>
</defs>
<g>
<rect x="270" y="20" width="360" height="58" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="450" y="53" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">1. Rider solicita corrida</text>
</g>
<g>
<rect x="270" y="118" width="360" height="74" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="450" y="144" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">2. Query geospatial</text>
<text x="450" y="159" text-anchor="middle" font-size="10" fill="#555">candidatos num raio de 3-5 km</text>
<text x="450" y="174" text-anchor="middle" font-size="10" fill="#555">retorna ~20-50 drivers</text>
</g>
<g>
<rect x="270" y="232" width="360" height="82" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="450" y="262" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">3. Calcula ETA de pickup</text>
<text x="450" y="277" text-anchor="middle" font-size="10" fill="#555">ETA Service para cada candidato</text>
<text x="450" y="292" text-anchor="middle" font-size="10" fill="#555">filtra ETA &gt; 15 min</text>
</g>
<g>
<rect x="270" y="354" width="360" height="74" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="450" y="380" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">4. Score</text>
<text x="450" y="395" text-anchor="middle" font-size="10" fill="#555">weighted_sum(eta_score, rating_score,</text>
<text x="450" y="410" text-anchor="middle" font-size="10" fill="#555">direction_score, ...)</text>
</g>
<g>
<rect x="270" y="468" width="370" height="58" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="455" y="501" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">5. Envia request pro driver com maior score</text>
</g>
<g>
<path d="M390 560 L510 560 L570 620 L510 680 L390 680 L330 620 Z" fill="#fff2cc" stroke="#d6b656" stroke-width="2" />
<text x="450" y="614" text-anchor="middle" font-size="12" font-weight="bold" fill="#1f1f1f">Driver aceita</text>
<text x="450" y="630" text-anchor="middle" font-size="10" fill="#555">10-15s pra responder</text>
</g>
<g>
<rect x="620" y="590" width="210" height="56" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="725" y="622" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Corrida atribuída ✓</text>
</g>
<g>
<rect x="240" y="740" width="420" height="96" rx="6" fill="#f8cecc" stroke="#b85450" />
<text x="450" y="769.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#8a1c1c">Driver recusa ou timeout</text>
<text x="450" y="784.5" text-anchor="middle" font-size="10" fill="#555">Próximo da lista: step 5 com o #2 do ranking</text>
<text x="450" y="799.5" text-anchor="middle" font-size="10" fill="#555">Repete até 3-5 tentativas</text>
<text x="450" y="814.5" text-anchor="middle" font-size="10" fill="#555">Se ninguém aceita: nenhum motorista disponível</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="450" y1="84" x2="450" y2="124" />
<line x1="450" y1="198" x2="450" y2="238" />
<line x1="450" y1="320" x2="450" y2="360" />
<line x1="452" y1="434" x2="453.9" y2="474" />
<line x1="525.2" y1="528.5" x2="668" y2="592.5" />
<line x1="570" y1="610" x2="620" y2="618" />
<line x1="674.6" y1="649.2" x2="522.5" y2="743.2" />
<path d="M 450 734 V 633 H 455 V 532" />
</g>
<text x="585" y="602" font-size="10" font-weight="bold" fill="#555">SIM</text>
<text x="465" y="716" font-size="10" font-weight="bold" fill="#555">NÃO</text>
</svg>

### Batch matching vs Sequential matching

**Sequential (descrito acima):** envia pra um de cada vez. Simples mas lento se muitos recusam.

**Batch (Uber's approach em mercados densos):**

Em vez de matchear 1 rider com 1 driver por vez, o sistema acumula requests por 1-2 segundos e resolve como um problema de **otimização global**:

```
Riders pedindo: [R1, R2, R3, R4, R5]
Drivers disponíveis: [D1, D2, D3, D4, D5, D6, D7]

Otimização: minimizar ETA total de pickup do batch
  → R1↔D3, R2↔D1, R3↔D7, R4↔D5, R5↔D2
```

Um exemplo com dois riders e dois drivers mostra o ganho:

```
            D1      D2
R1        2 min   3 min
R2        3 min   9 min

Sequencial: R1 pega D1 (2), sobra D2 pro R2 (9) = 11 min
Batch:      R1↔D2 (3), R2↔D1 (3)             =  6 min
```

O R1 espera 1 minuto a mais e o R2 espera 6 a menos. É um problema de atribuição linear, e o Hungarian Algorithm resolve em O(n³). Por isso o batch é por região: mil pares numa cidade cabem no orçamento, e o país inteiro não. O custo é esperar 1 ou 2 segundos pra juntar pedidos, o que só compensa onde há densidade.

### Supply positioning (driver heat maps)

O matching não começa quando o rider pede corrida. Começa antes: o sistema sugere pra motoristas **onde se posicionar** baseado em predição de demanda.

```
ML Model:
  Input: hora, dia da semana, clima, eventos, dados históricos
  Output: previsão de demanda por cell H3 nos próximos 15 min

Se cell "Aeroporto GRU" vai ter alta demanda em 20min:
  → Notifica motoristas na região: "alta demanda prevista em GRU"
```

## Deep Dive 3: ETA Service

ETA (Estimated Time of Arrival) parece simples mas é surpreendentemente complexo. Não é distância/velocidade.

### Por que é difícil?

- Distância em linha reta ≠ distância de rota (ruas não são linhas retas)
- Velocidade varia por trecho (avenida ≠ rua local ≠ rodovia)
- Condições de tráfego mudam a cada minuto
- Semáforos, obras, acidentes
- Conversões à esquerda levam mais tempo que à direita
- Hora do dia (rush hour é 3x mais lento)

### Componentes do ETA

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 935 360" role="img" aria-label="Componentes internos do ETA Service" style="max-width:100%;height:auto;" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#666666" />
</marker>
</defs>
<rect x="10" y="10" width="895" height="320" rx="8" fill="#f5f5f5" stroke="#666666" />
<text x="30" y="35" font-size="14" font-weight="bold" fill="#333333">ETA Service</text>
<g>
<rect x="30" y="65" width="250" height="235" rx="8" fill="#dae8fc" stroke="#6c8ebf" />
<text x="155" y="156.5" font-size="12" font-weight="bold" fill="#1a3a5c" text-anchor="middle">1. Route calculation</text>
<text x="155" y="171.5" font-size="10" fill="#555" text-anchor="middle">graph algorithm</text>
<text x="155" y="186.5" font-size="10" fill="#555" text-anchor="middle">• Road network como grafo</text>
<text x="155" y="201.5" font-size="10" fill="#555" text-anchor="middle">• nós = interseções</text>
<text x="155" y="216.5" font-size="10" fill="#555" text-anchor="middle">• Dijkstra/A* pra shortest path</text>
</g>
<g>
<rect x="325" y="65" width="270" height="235" rx="8" fill="#fff2cc" stroke="#d6b656" />
<text x="460" y="164" font-size="12" font-weight="bold" fill="#7c6200" text-anchor="middle">2. Segment speed estimation</text>
<text x="460" y="179" font-size="10" fill="#555" text-anchor="middle">• Dados históricos por trecho por hora</text>
<text x="460" y="194" font-size="10" fill="#555" text-anchor="middle">• Dados real-time de motoristas ativos</text>
<text x="460" y="209" font-size="10" fill="#555" text-anchor="middle">• Machine learning pra predição</text>
</g>
<g>
<rect x="625" y="65" width="250" height="235" rx="8" fill="#d5e8d4" stroke="#82b366" />
<text x="750" y="156.5" font-size="12" font-weight="bold" fill="#1b5e20" text-anchor="middle">3. Aggregation</text>
<text x="750" y="171.5" font-size="10" fill="#555" text-anchor="middle">• Soma o tempo de cada segmento</text>
<text x="750" y="186.5" font-size="10" fill="#555" text-anchor="middle">• Adiciona overhead de semáforos</text>
<text x="750" y="201.5" font-size="10" fill="#555" text-anchor="middle">• Adiciona overhead de conversões</text>
<text x="750" y="216.5" font-size="10" fill="#555" text-anchor="middle">• Retorna ETA + confidence interval</text>
</g>
</svg>

### Road network como grafo

```
Nós (nodes): interseções, curvas, mudanças de velocidade
Arestas (edges): segmentos de rua entre dois nós

Cada edge tem:
  - distance_meters: 342
  - speed_limit_kmh: 60
  - current_speed_kmh: 25 (real-time, inferido de GPS dos drivers)
  - road_type: "arterial" | "local" | "highway"
  - weight (tempo): distance / current_speed = 342/25 × 3.6 = ~49s
```

O grafo de uma metrópole tem centenas de milhares de segmentos e cabe na memória de um server. Dijkstra puro explora o grafo em todas as direções. Contraction hierarchies pré-calcula atalhos entre os nós importantes e responde em milissegundos.

O problema é que esse pré-cálculo assume pesos fixos, e o trânsito muda os pesos o tempo todo. A saída é separar as duas coisas: a topologia é pré-processada uma vez, e só os pesos são atualizados a cada poucos minutos. O OSRM faz isso com o algoritmo MLD.

### Real-time speed estimation

O Uber tem uma vantagem massiva: **milhares de motoristas ativos são sensores de tráfego ambulantes**.

```
Driver D1 percorreu segmento S47 em 85 segundos (distância: 500m)
  → Velocidade observada: 500/85 × 3.6 = 21 km/h

Driver D2 percorreu S47 em 90 segundos
  → Velocidade: 20 km/h

Média ponderada recente (últimos 5 min): 20.5 km/h
Velocidade esperada (sem tráfego): 50 km/h
Congestion factor: 50/20.5 = 2.4x mais lento
```

Essa informação é agregada em real-time e alimenta o cálculo de ETA. Quando você tem frota própria gerando telemetria o tempo todo, consegue ajustar o modelo com muito mais contexto do que um mapa estático.

### Caching de ETA

ETAs entre cells H3 populares são pré-calculados e cacheados:

```
Cache key: eta:{origin_h3}:{destination_h3}:{time_bucket}
Cache value: {eta_seconds: 480, confidence: 0.85, route_polyline: "..."}
TTL: 2-5 minutos (tráfego muda)
```

No matching, a conta sem cache assusta: 2.300 pedidos/s × 50 candidatos = 115 mil ETAs por segundo no pico. Duas coisas reduzem isso. Calcule a rota só dos 10 melhores por distância, e use uma consulta de matriz (muitas origens pra um destino), que sai bem mais barata que 10 rotas separadas.

## Deep Dive 4: Location ingestion e tracking

### O pipeline de ingestão

500.000 updates por segundo. Não pode passar por um API server tradicional: precisa de um pipeline de streaming.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 502" role="img" aria-label="Pipeline de ingestão de localização dos motoristas" style="max-width:100%;height:auto;" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#666666" />
</marker>
</defs>
<g>
<rect x="390" y="20" width="200" height="52" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="490" y="35" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Driver App</text>
<text x="490" y="50" text-anchor="middle" font-size="10" fill="#555">cada 4s</text>
</g>
<g>
<rect x="390" y="112" width="200" height="52" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="490" y="142" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Load Balancer</text>
</g>
<g>
<rect x="330" y="204" width="320" height="70" rx="8" fill="#d5e8d4" stroke="#82b366" />
<text x="490" y="235.5" text-anchor="middle" font-size="14" font-weight="bold" fill="#1b5e20">Location Gateway</text>
<text x="490" y="250.5" text-anchor="middle" font-size="10" fill="#555">stateless, alto throughput</text>
</g>
<g>
<rect x="40" y="290" width="240" height="62" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="160" y="310" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Geospatial Index</text>
<text x="160" y="325" text-anchor="middle" font-size="10" fill="#555">in-memory, real-time</text>
<text x="160" y="340" text-anchor="middle" font-size="10" fill="#555">move driver de cell A pra cell B</text>
</g>
<g>
<rect x="375" y="290" width="230" height="62" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="490" y="317.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Kafka topic</text>
<text x="490" y="332.5" text-anchor="middle" font-size="10" fill="#555">driver-locations</text>
</g>
<g>
<rect x="710" y="290" width="230" height="62" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="825" y="310" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Redis</text>
<text x="825" y="325" text-anchor="middle" font-size="10" fill="#555">last_known_location:{driver_id}</text>
<text x="825" y="340" text-anchor="middle" font-size="10" fill="#555">pra queries pontuais</text>
</g>
<g>
<rect x="60" y="392" width="240" height="56" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="180" y="409" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Consumer</text>
<text x="180" y="424" text-anchor="middle" font-size="10" fill="#555">Location History DB</text>
<text x="180" y="439" text-anchor="middle" font-size="10" fill="#555">write-optimized</text>
</g>
<g>
<rect x="370" y="392" width="240" height="56" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="490" y="416.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Consumer</text>
<text x="490" y="431.5" text-anchor="middle" font-size="10" fill="#555">ETA Speed Aggregator</text>
</g>
<g>
<rect x="680" y="392" width="240" height="56" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="800" y="409" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Consumer</text>
<text x="800" y="424" text-anchor="middle" font-size="10" fill="#555">Tracking fanout</text>
<text x="800" y="439" text-anchor="middle" font-size="10" fill="#555">riders observando</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="490" y1="78" x2="490" y2="118" />
<line x1="490" y1="170" x2="490" y2="210" />
<line x1="380" y1="274" x2="245" y2="290" />
<line x1="490" y1="274" x2="490" y2="290" />
<line x1="600" y1="274" x2="735" y2="290" />
<line x1="420" y1="352" x2="250" y2="392" />
<line x1="490" y1="352" x2="490" y2="392" />
<line x1="560" y1="352" x2="730" y2="392" />
</g>
<text x="490" y="65" font-size="10" fill="#555" text-anchor="middle">gRPC/HTTP-2 ou QUIC com batching</text>
</svg>

### Por que Kafka no meio?

1. **Desacoplamento:** se o Location History DB ficar lento, não afeta o geospatial index
2. **Múltiplos consumers:** mesmo evento alimenta tracking, ETA, analytics, fraud detection
3. **Replay:** se um consumer crashar, pode reprocessar do offset

### Tracking: rider vendo motorista no mapa

Quando o rider está acompanhando a corrida, precisa ver a posição do motorista atualizar a cada poucos segundos.

**Approach: Fan-out on write via WebSocket**

```
1. Rider abre tela de tracking → conecta WebSocket ao Tracking Service
2. A instância registra num pub/sub que quer updates do driver_id
3. Consumers do Kafka leem driver-locations e publicam no canal do driver
4. A instância que tem o WebSocket recebe e envia pro rider
5. Rider vê o ícone do carro se movendo no mapa
```

Por que não assinar o Kafka direto? Porque o consumer não filtra por chave. Cada instância de tracking teria que ler as partições inteiras e jogar fora quase tudo. O topic é particionado por `driver_id`, pra manter a ordem dos pontos, e o pub/sub entrega só o que interessa a cada instância. Se um update se perder no pub/sub, o próximo chega em 4 segundos, então ele não precisa ser durável.

**Escala:** durante uma corrida, 1 rider observa 1 driver. Não é fan-out massivo (diferente de presença em WhatsApp). Mas, mesmo com algumas centenas de milhares de corridas ativas ao mesmo tempo em pico global, o Tracking Service ainda precisa segurar um volume grande de WebSockets.

### Otimização: client-side interpolation

Enviar posição a cada 4s faz o carro "pular" no mapa. Solução: o client interpola a posição entre updates:

```
Update T=0:  driver em (-23.550, -46.633), speed=30km/h, heading=90°
Update T=4:  driver em (-23.550, -46.630)

Entre T=0 e T=4, client anima o carro se movendo suavemente
usando speed + heading pra estimar posição intermediária
```

Isso é chamado **dead reckoning**: predizer posição baseado em velocidade e direção até o próximo update real. Resultado: animação suave sem aumentar a frequência de updates.

## Deep Dive 5: Pricing e Surge

### Pricing estático

```
fare = base_fare 
     + (distance_km × per_km_rate)
     + (duration_min × per_min_rate)
     + booking_fee
     - promotions

Exemplo São Paulo (UberX):
  fare = R$3.00 + (8.5 × R$1.20) + (22 × R$0.15) + R$1.50
       = R$3.00 + R$10.20 + R$3.30 + R$1.50
       = R$18.00
```

### Surge pricing (preço dinâmico)

Quando demanda > oferta numa região, o preço sobe pra:
1. Incentivar mais motoristas a irem pra região
2. Desincentivar corridas não-urgentes (equilibrar demanda)

**Implementação:**

```
Para cada cell H3 (resolução 7), a cada 2 minutos:

  demand = requests_nos_ultimos_5min
  supply = drivers_disponiveis_no_cell
  
  ratio = demand / supply
  
  if ratio > 1.5:
    surge_multiplier = f(ratio)  -- curva configurável
    -- ex: ratio 2.0 → surge 1.5x
    -- ex: ratio 4.0 → surge 2.5x
  else:
    surge_multiplier = 1.0

  fare_final = fare_base × surge_multiplier
```

**Visualização pro rider:** aquele mapa com zonas vermelhas/alaranjadas mostrando onde o surge está ativo.

### O dilema do surge

Surge alto demais → riders cancelam → demand cai → surge cai → mais riders pedem → demand sobe → surge sobe... Oscilação.

**Solução: smoothing.** O surge é calculado como média móvel (últimos 5-10 minutos), não instantâneo. Isso amortece oscilações e torna o preço mais previsível.

## Deep Dive 6: Database design

### Ride DB (PostgreSQL - relacional)

```sql
CREATE TABLE rides (
    id UUID PRIMARY KEY,
    rider_id UUID NOT NULL,
    driver_id UUID,
    status TEXT NOT NULL,
    -- 'requested','matched','driver_en_route','arrived',
    -- 'in_progress','completed','cancelled'

    pickup_lat DECIMAL(9,6),
    pickup_lng DECIMAL(9,6),
    dropoff_lat DECIMAL(9,6),
    dropoff_lng DECIMAL(9,6),

    pickup_eta_seconds INT,
    estimated_fare_cents BIGINT,
    actual_fare_cents BIGINT,
    surge_multiplier DECIMAL(3,2),

    requested_at TIMESTAMP,
    matched_at TIMESTAMP,
    pickup_at TIMESTAMP,
    dropoff_at TIMESTAMP
);

CREATE INDEX idx_rides_rider_requested_at ON rides (rider_id, requested_at DESC);
CREATE INDEX idx_rides_driver_requested_at ON rides (driver_id, requested_at DESC);
CREATE INDEX idx_rides_status ON rides (status);

CREATE TABLE drivers (
    id UUID PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    vehicle_type TEXT,        -- 'economy', 'comfort', 'black'
    license_plate VARCHAR(20),
    status TEXT,              -- 'available', 'offered', 'busy', 'offline'
    current_ride_id UUID,
    offer_expires_at TIMESTAMPTZ,
    rating DECIMAL(2,1),
    acceptance_rate DECIMAL(3,2)
);

CREATE INDEX idx_drivers_status ON drivers (status);
```

**Por que SQL?** Corridas têm relações claras (rider, driver), precisam de transações ACID (não pode atribuir mesmo driver a dois riders), e queries de histórico com filtros complexos.

### Location History (time-series DB - TimescaleDB ou InfluxDB)

```sql
CREATE TABLE location_updates (
    driver_id UUID,
    timestamp TIMESTAMPTZ,
    lat DECIMAL(9,6),
    lng DECIMAL(9,6),
    speed_kmh DECIMAL(5,1),
    heading DECIMAL(5,2),
    accuracy_meters DECIMAL(4,1),
    PRIMARY KEY (driver_id, timestamp)
);

SELECT create_hypertable('location_updates', 'timestamp');
SELECT set_chunk_time_interval('location_updates', INTERVAL '1 day');
```

**Por que time-series DB?** 500K writes/s de dados com timestamp que só cresce. Time-series DBs são otimizados exatamente pra esse pattern: append-only, compressão temporal, queries por janela de tempo.

### Geospatial Index (Redis + custom logic)

```
-- Sorted set por célula H3; o score é o horário do último update
-- O trecho entre chaves é a hash tag: a célula-pai na resolução 6 (~36 km²)
ZADD "cell:{86a8100c7ffffff}:88a8100c03fffff" 1716163200 "drv_123"

-- Driver mudou de célula: entra na nova, depois sai da antiga
ZADD "cell:{86a8100c7ffffff}:88a8100c07fffff" 1716163204 "drv_123"
ZREM "cell:{86a8100c7ffffff}:88a8100c03fffff" "drv_123"

-- Query: só quem mandou posição nos últimos 15 segundos
ZRANGEBYSCORE "cell:{86a8100c7ffffff}:88a8100c03fffff" 1716163189 +inf
```

Três detalhes que só aparecem em produção:

- **Motorista fantasma.** Com um `SET` simples, o driver que perde o sinal ou fecha o app continua na célula pra sempre, e o matching oferece corrida pra quem não está lá. O horário no score resolve: quem não atualiza em 15 segundos some da busca, e um job apaga os restos.
- **Ordem da troca.** Entrar na célula nova antes de sair da antiga faz o driver aparecer duas vezes por um instante, e a query remove o repetido. Na ordem inversa, ele some por um instante, e alguém fica sem carro.
- **Redis Cluster não conhece geografia.** Ele distribui as chaves por hash, então células vizinhas caem em nós diferentes, e um `SUNION` entre elas falha com [`CROSSSLOT`](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/). A hash tag com a célula-pai junta as vizinhas no mesmo slot, e a query fala com poucos nós. O preço é a carga desigual: o centro de São Paulo inteiro num slot só. Se esquentar, use uma célula-pai menor.

## Handling de cenários edge

### Driver aceita mas não se move

**Solução: timeout de pickup.** Se o driver não se move em direção ao rider por 2 minutos após aceitar, o sistema:
1. Pergunta ao driver se está a caminho
2. Se não responde: cancela automaticamente, reatribui, e penaliza o driver

Detecção: compara posição atual com posição no momento do aceite. Se distância ao pickup não diminuiu, flag.

### Dois riders pedem corrida ao mesmo tempo pra mesmo driver

**Solução: lock otimista no matching.**

```
1. Matching Service seleciona driver D1 pra rider R1
2. Tenta: UPDATE drivers SET status='busy', current_ride_id='ride_R1' 
         WHERE id='D1' AND status='available'
3. Se affected_rows = 1 → sucesso, driver locked
4. Se affected_rows = 0 → outro matching pegou primeiro → próximo candidato
```

É um compare-and-swap: o banco garante que só um `UPDATE` encontra o driver disponível. O Redis pode estar atrasado e sugerir um driver ocupado, mas quem decide é essa linha.

**E se o Matching Service cair logo depois do passo 2?** O driver fica `busy` sem corrida nenhuma, e ninguém mais oferece nada pra ele. A reserva precisa vencer sozinha:

```sql
UPDATE drivers
SET status = 'offered', current_ride_id = 'ride_R1',
    offer_expires_at = NOW() + INTERVAL '20 seconds'
WHERE id = 'D1'
  AND (status = 'available'
       OR (status = 'offered' AND offer_expires_at < NOW()));
```

O status só vira `busy` quando o motorista aceita, com outra condição no `WHERE`: a oferta ainda ser dele e não ter vencido. Sem isso, um aceite atrasado por 4G ruim rouba a corrida que já foi pra outro.

### GPS impreciso (túnel, garagem, prédios altos)

**Soluções:**
- **Snap-to-road:** ajustar coordenadas GPS pra rua mais próxima no road graph
- **Kalman filter:** suavizar série de posições, remover outliers impossíveis (carro não pode ir de 0 a 200km/h em 1 segundo)
- **Accuracy field:** cada update inclui margem de erro. Se accuracy > 50m, ignorar pra matching

### Surge descontrolado em evento grande (show, jogo)

100.000 pessoas saindo do estádio ao mesmo tempo:

```
Demand/min no cell do estádio: 5.000
Supply disponível: 200
Ratio: 25x → surge de 8x? Insustentável.
```

**Solução: cap + redistribuição.**
1. Surge tem cap (máximo 3-5x dependendo do mercado)
2. Sistema envia incentivos pra motoristas em raio de 10-20km
3. Fila virtual: "estimativa de espera: 15 minutos" em vez de preço absurdo
4. Geo-fence do evento: pre-posicionar motoristas antes do evento acabar (ML prevê fim)

## Trade-offs e decisões

| Decisão | Alternativa | Por que essa escolha |
|---------|-------------|---------------------|
| H3 (hexagonal) | Geohash (retangular) | Vizinhos equidistantes, menos edge cases |
| In-memory geospatial index | PostGIS | 500K updates/s é muito pra DB on-disk |
| Sequential matching (padrão) | Batch matching | Mais simples, bom pra mercados de baixa densidade |
| Batch matching (mercados densos) | Sequential | Ótimo global, evita conflitos |
| WebSocket (tracking) | Polling | Latência mínima, eficiente pra streaming contínuo |
| Kafka (location pipeline) | Ingestão direta no DB | Desacoplamento, múltiplos consumers, replay |
| Time-series DB (locations) | PostgreSQL | Otimizado pra append, compressão, janelas temporais |
| SQL (rides) | NoSQL | Transações ACID pra matching, queries de histórico |
| Dead reckoning (client) | Updates mais frequentes | UX suave sem aumentar carga no server |
| Surge smoothing (média móvel) | Surge instantâneo | Evita oscilação de preço |

## Como escalar além

1. **Predição de demanda:** ML que antecipa picos (chuva começando, show acabando) e pre-posiciona supply
2. **Multi-modal:** integrar transporte público no ETA (bike → metrô → UberX)
3. **Shared rides (Pool):** matching multi-party; otimizar rota que atende N riders com desvio mínimo
4. **Autonomous vehicles:** driver é um robô, mas a arquitetura de matching/tracking é a mesma
5. **Cross-region routing:** corrida que cruza boundary entre shards geográficos

## Resumo

| Componente | Tecnologia | Motivo |
|-----------|-----------|--------|
| Geospatial index | Redis + H3 (in-memory) | 500K updates/s, lookup local + filtro rápido |
| Location ingestion | Kafka pipeline | Desacoplamento, múltiplos consumers |
| Location history | TimescaleDB/InfluxDB | Time-series otimizado, compressão |
| Ride management | PostgreSQL | ACID, relações, queries complexas |
| Matching | Custom service + geospatial | Multi-factor ranking, batch optimization |
| ETA | Graph + real-time speeds | Dijkstra/A* com dados de tráfego live |
| Tracking | WebSocket + dead reckoning | Streaming de posição, animação suave |
| Pricing | Rule engine + ML demand forecast | Surge dinâmico por cell H3 |
| Driver communication | WebSocket + Push (FCM/APNs) | Aceitar/recusar em tempo real |

## Leitura complementar

- [H3 documentation](https://h3geo.org/)
- [OSRM](https://project-osrm.org/)
- [Valhalla routing engine](https://valhalla.github.io/valhalla/)

---

*Esse é o quarto artigo da série [System Design na Prática](/series/system-design-na-prática/). No próximo, vamos projetar o Twitter/X: feed de notícias com fan-out pra centenas de milhões de timelines, caching agressivo, e o dilema de trending topics em tempo real.*
