---
slug: "system-design-youtube-streaming-de-video-em-escala"
aliases:
  - "/posts/system-design-youtube-streaming-de-video-em-escala/"
title: "System design: YouTube, streaming de vídeo em escala"
description: "Como projetar uma plataforma de vídeo que processa 500 horas de upload por minuto e entrega o primeiro frame em menos de 500ms. CDN, transcoding, adaptive bitrate, e pre-signed URLs na prática."
date: 2026-05-22T10:00:00-04:00
categories:
  - Carreira
  - Arquitetura
tags:
  - system-design
  - entrevista
  - streaming
  - cdn
  - arquitetura
series:
  - "System Design na Prática"
---

"Design a video-sharing platform like YouTube."

Essa é uma das perguntas mais clássicas de system design porque um sistema de vídeo encosta em quase tudo que costuma cair na entrevista: upload grande, processamento assíncrono, storage massivo, CDN global, adaptive streaming e leitura pesada com cache.

Nesse artigo, vamos aplicar o [framework do post anterior](/system-design-na-pratica-como-pensar-sistemas-em-escala/) pra projetar uma plataforma de vídeo do zero. Em cada decisão, a pergunta é qual número obriga a fazer daquele jeito.

**tl;dr:** o desenho vencedor separa upload e streaming desde o começo: upload direto no blob, transcoding assíncrono, metadata relacional e entrega via CDN com HLS/DASH.

## Fase 1: Esclarecer requisitos

Antes de desenhar qualquer coisa, precisamos entender o problema. Numa entrevista, essas são as perguntas que você faria:

### Requisitos funcionais

| Funcionalidade | Detalhe |
|---------------|---------|
| Upload de vídeo | Usuário envia arquivo de até 256 GB |
| Streaming de vídeo | Playback com qualidade adaptativa |
| Busca | Encontrar vídeos por título e descrição |
| Progresso | Salvar/retomar de onde parou |

### Requisitos não-funcionais

| Requisito | Target |
|-----------|--------|
| Escala | 1 milhão de uploads/dia, 100 milhões de DAU |
| Latência de streaming | Primeiro frame em < 500ms |
| Tempo de processamento | Upload disponível em 10-30 minutos |
| Disponibilidade | 99.9% (< 9 horas de downtime/ano) |
| Consistência | Eventual (upload não precisa aparecer instantaneamente) |
| Ratio leitura/escrita | ~500:1 (500M plays pra 1M uploads por dia) |

### Fora do escopo

- Livestreaming (arquitetura diferente: RTMP, ultra-low latency)
- Sistema de recomendação (ML pipeline separado)
- Comentários e likes (outro bounded context)
- Monetização/ads

YouTube completo não cabe em 45 minutos. Upload, streaming e busca cabem, e sobra tempo pra entrar no transcoding, que é onde está a maior parte do custo.

## Fase 2: Estimativas (back-of-the-envelope)

### Upload (write path)

```
Uploads/dia: 1.000.000
Uploads/segundo: 1M / 86.400 ≈ 12/s (média)
Pico: 12 × 3 = ~36/s

Tamanho médio de vídeo: 500 MB (antes de transcoding)
Storage bruto/dia: 1M × 500 MB = 500 TB/dia
Storage bruto/ano: 500 TB × 365 = ~180 PB/ano
```

180 petabytes por ano só de vídeo bruto. Isso sem contar as múltiplas resoluções geradas pelo transcoding.

### Streaming (read path)

```
DAU: 100.000.000
Vídeos assistidos/dia por usuário: ~5
Playbacks iniciados/dia: 500.000.000
Starts/segundo: 500M / 86.400 ≈ 5.800/s (média)
Pico de starts: ~15.000-20.000/s

Tempo médio assistido: ~15 minutos
Streams simultâneos médios: 500M × 900 / 86.400 ≈ 5.200.000
Pico simultâneo: ~10-15 milhões

Bitrate médio entregue: ~2.5 Mbps
Bandwidth de pico: 10M × 2.5 Mbps = ~25 Tbps
```

É essa conta de concorrência, não a de "starts por segundo", que mostra o tamanho do problema. Sem CDN global, a conta nem fecha.

### Storage total com transcoding

Cada vídeo é transcodificado em ~6 resoluções (240p, 360p, 480p, 720p, 1080p, 4K). Se o vídeo original tem 500 MB:

```
240p:  ~25 MB
360p:  ~50 MB
480p:  ~100 MB
720p:  ~200 MB
1080p: ~400 MB
4K:    ~1.5 GB

Resoluções: ~2.3 GB
Total por vídeo: ~2.8 GB (com o original)
Storage com transcoding/dia: 1M × 2.8 GB = ~2.8 PB/dia, ou ~1 EB/ano
```

Esse é o teto. Ninguém gera 4K a partir de um original em 1080p, porque só aumenta o arquivo sem criar detalhe. Um original em 1080p para nas cinco primeiras resoluções e fica em ~1.3 GB, menos da metade. A primeira regra do pipeline é nunca passar da resolução de origem.

### Compute de transcoding

Essa conta quase sempre falta, e é ela que define o tamanho da frota:

```
500 MB a ~50 MB/min (720p) = ~10 minutos de vídeo por upload
1M uploads × 10 min / 1.440 min = ~7.000 minutos de vídeo por minuto
  (ou ~116 horas de vídeo por minuto)

6 resoluções × 7.000 = ~42.000 streams de encoding simultâneos
```

Se um worker codifica uma resolução em tempo real, são 42 mil workers só pra empatar com a média, sem pico. Por isso faz sentido gerar primeiro as resoluções baixas, publicar o vídeo, e deixar 1080p e 4K pra uma fila de prioridade menor.

## Fase 3: High-level design

O sistema tem dois fluxos principais completamente diferentes:

1. **Write path** (upload + processamento): assíncrono, tolerante a latência
2. **Read path** (streaming): síncrono, latency-sensitive, ~500 plays por upload

Vamos separar os dois.

### Arquitetura geral

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 429" role="img" aria-label="Write path de upload de vídeo" style="max-width:100%;height:auto;" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#666666" />
</marker>
</defs>
<rect x="10" y="10" width="900" height="389" rx="8" fill="#f5f5f5" stroke="#666666" />
<text x="30" y="35" font-size="14" font-weight="bold" fill="#333333">WRITE PATH (Upload)</text>
<g>
<rect x="40" y="140" width="110" height="52" rx="6" fill="#f5f5f5" stroke="#666666" />
<text x="95" y="170" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Client</text>
</g>
<g>
<rect x="190" y="140" width="140" height="52" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="260" y="170" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">API Server</text>
</g>
<g>
<rect x="370" y="140" width="160" height="52" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="450" y="162.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Blob Storage</text>
<text x="450" y="177.5" text-anchor="middle" font-size="10" fill="#555">raw</text>
</g>
<g>
<rect x="580" y="140" width="150" height="52" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="655" y="162.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Message Queue</text>
<text x="655" y="177.5" text-anchor="middle" font-size="10" fill="#555">fila de jobs</text>
</g>
<g>
<rect x="190" y="245" width="140" height="52" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="260" y="275" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Metadata DB</text>
</g>
<g>
<rect x="580" y="245" width="150" height="52" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="655" y="267.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Transcoding</text>
<text x="655" y="282.5" text-anchor="middle" font-size="10" fill="#555">Workers</text>
</g>
<g>
<rect x="370" y="245" width="160" height="52" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="450" y="267.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Blob Storage</text>
<text x="450" y="282.5" text-anchor="middle" font-size="10" fill="#555">processed</text>
</g>
<g>
<rect x="370" y="337" width="160" height="32" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="450" y="357" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">CDN</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="156" y1="166" x2="196" y2="166" />
<line x1="336" y1="166" x2="376" y2="166" />
<line x1="536" y1="166" x2="586" y2="166" />
<line x1="260" y1="198" x2="260" y2="251" />
<line x1="655" y1="198" x2="655" y2="251" />
<line x1="574" y1="271" x2="524" y2="271" />
<line x1="450" y1="303" x2="450" y2="343" />
</g>
</svg>

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 259" role="img" aria-label="Read path de streaming de vídeo" style="max-width:100%;height:auto;" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#666666" />
</marker>
</defs>
<rect x="10" y="10" width="900" height="219" rx="8" fill="#f5f5f5" stroke="#666666" />
<text x="30" y="35" font-size="14" font-weight="bold" fill="#333333">READ PATH (Streaming)</text>
<g>
<rect x="40" y="105" width="110" height="52" rx="6" fill="#f5f5f5" stroke="#666666" />
<text x="95" y="135" text-anchor="middle" font-size="12" font-weight="bold" fill="#333333">Client</text>
</g>
<g>
<rect x="220" y="55" width="160" height="52" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="300" y="77.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">CDN</text>
<text x="300" y="92.5" text-anchor="middle" font-size="10" fill="#555">cache hit?</text>
</g>
<g>
<rect x="450" y="55" width="180" height="52" rx="6" fill="#d5e8d4" stroke="#82b366" />
<text x="540" y="77.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Blob Storage</text>
<text x="540" y="92.5" text-anchor="middle" font-size="10" fill="#555">processed</text>
</g>
<g>
<rect x="220" y="147" width="160" height="52" rx="6" fill="#dae8fc" stroke="#6c8ebf" />
<text x="300" y="177" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">API Server</text>
</g>
<g>
<rect x="450" y="147" width="150" height="52" rx="6" fill="#fff2cc" stroke="#d6b656" />
<text x="525" y="169.5" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Cache</text>
<text x="525" y="184.5" text-anchor="middle" font-size="10" fill="#555">Redis</text>
</g>
<g>
<rect x="670" y="145" width="150" height="52" rx="6" fill="#e1d5e7" stroke="#9673a6" />
<text x="745" y="175" text-anchor="middle" font-size="12" font-weight="bold" fill="#4a235a">Metadata DB</text>
</g>
<g stroke="#666666" stroke-width="2" fill="none" marker-end="url(#arrow)">
<line x1="155.8" y1="116.2" x2="225.8" y2="99.1" />
<line x1="386" y1="81" x2="456" y2="81" />
<line x1="155.9" y1="143.5" x2="225.9" y2="157.8" />
<line x1="386" y1="173" x2="456" y2="173" />
<line x1="606" y1="172.3" x2="676" y2="171.6" />
</g>
</svg>

### Por que separar write e read?

- Write é **compute-intensive** (transcoding consome GPU/CPU) mas tolerante a atraso
- Read é **bandwidth-intensive** (streaming de vídeo) mas precisa de baixa latência
- Escalam com hardware diferente: write precisa de CPU/GPU, read precisa de rede e cache

## API Design

### 1. Iniciar upload

```
POST /v1/videos
```

```json
// Request
{
  "title": "System Design na Prática",
  "description": "Como projetar o YouTube",
  "file_size_bytes": 524288000,
  "content_type": "video/mp4"
}

// Response (201 Created)
{
  "video_id": "vid_abc123",
  "upload_id": "upl_789",
  "part_size_bytes": 5242880,
  "parts": [
    {"part_number": 1, "url": "https://storage.example.com/uploads/vid_abc123?partNumber=1&X-Signature=..."},
    {"part_number": 2, "url": "https://storage.example.com/uploads/vid_abc123?partNumber=2&X-Signature=..."}
  ],
  "urls_expire_at": "2026-05-19T15:00:00Z"
}
```

**Decisão de design: Pre-Signed URLs**

O client **não** faz upload através do nosso API server. Ele recebe URLs temporárias assinadas, uma por parte no caso do S3, e faz upload direto pro blob storage (S3, Azure Blob, GCS). No Azure, um SAS token no blob cobre todos os blocos.

Por quê?

1. **Elimina bottleneck:** se 36 uploads/s passassem pelo API server, cada um com 500 MB, seriam 18 GB/s, ou ~144 Gbps, atravessando servidores que só copiariam bytes de um lado pro outro.
2. **Escala independente:** blob storage é projetado pra receber petabytes. Seus API servers não.
3. **Resumable:** se a conexão cair, o client retoma de onde parou (multipart upload com chunk retry).

**O tamanho da parte não pode ser fixo.** O S3 aceita [no máximo 10.000 partes por upload](https://docs.aws.amazon.com/AmazonS3/latest/userguide/qfacts.html). Com partes de 5 MB, o maior arquivo possível fica em ~49 GB, e o nosso requisito é 256 GB. O upload falharia na parte 10.001, depois de horas. Por isso o server calcula a parte a partir do `file_size_bytes`: pra 256 GB, precisa de pelo menos 27 MB, e 32 MB dá uma folga boa.

Upload abandonado também custa: as partes ficam guardadas e cobradas até alguém completar ou cancelar. Configure uma regra de lifecycle pra abortar multipart incompleto depois de alguns dias.

O API server só lida com **metadata** (título, descrição, thumbnail): dados pequenos, rápidos de processar.

### 2. Stream de vídeo

```
GET /v1/videos/{video_id}
```

```json
// Response (200 OK)
{
  "video_id": "vid_abc123",
  "title": "System Design na Prática",
  "manifest_url": "https://cdn.example.com/videos/vid_abc123/manifest.m3u8",
  "thumbnail_url": "https://cdn.example.com/thumbnails/vid_abc123.jpg",
  "duration_seconds": 1847,
  "available_resolutions": ["240p", "360p", "480p", "720p", "1080p", "4K"]
}
```

O player do client usa o `manifest_url` pra iniciar **adaptive bitrate streaming** (mais sobre isso no deep dive).

### 3. Busca

```
GET /v1/search?q=system+design&cursor=eyJzY29yZSI6MTIuODEsImlkIjoidmlkX3h5ejc4OSJ9&limit=20
```

```json
// Response (200 OK)
{
  "results": [
    {
      "video_id": "vid_abc123",
      "title": "System Design na Prática",
      "thumbnail_url": "https://cdn.example.com/thumbnails/vid_abc123.jpg",
      "view_count": 142000,
      "duration_seconds": 1847
    }
  ],
  "next_cursor": "eyJzY29yZSI6MTEuMDcsImlkIjoidmlkX2FiYzEyMyJ9",
  "has_more": true
}
```

**Cursor-based pagination** em vez de offset. Com offset, o banco lê e descarta tudo o que vem antes da página, então a página 500 custa 500 vezes a primeira.

O cursor precisa carregar a posição do último item, e não um número de página disfarçado. Aqui ele é `{"score": 12.81, "id": "vid_xyz789"}` em base64, e a próxima query pede tudo que vem depois desse par. O `id` desempata vídeos com o mesmo score. Se você colocar `{"offset": 20}` em base64, continua com o custo do offset, só que mais difícil de perceber.

### 4. Progresso de visualização

```
POST /v1/progress/{video_id}
```

```json
// Request (fire-and-forget)
{
  "user_id": "usr_xyz",
  "position_seconds": 342,
  "timestamp": "2026-05-19T14:30:00Z"
}
```

Com 5 milhões de streams simultâneos reportando a cada 10 segundos, são ~500 mil writes/s em média e ~1 milhão no pico. O intervalo é a alavanca mais barata: reportar a cada 30 segundos corta a carga em 3x, e o usuário perde no máximo 30 segundos ao retomar. O player manda fire-and-forget e também envia a posição ao pausar ou fechar. O destino é um banco otimizado pra escrita (DynamoDB, Cassandra).

## Deep Dive 1: Pipeline de transcoding

Esse é o coração do write path. Quando alguém faz upload de um vídeo de 1 hora em 4K, o sistema precisa transformar isso em **dezenas de arquivos otimizados** pra qualquer device e velocidade de rede.

### O que é transcoding?

Converter um vídeo de um formato/resolução pra outro. Um upload de 4K precisa virar:

- 240p, 360p, 480p, 720p, 1080p, 4K (6 resoluções)
- Cada resolução é cortada em **segmentos** de 2-10 segundos
- Cada segmento é um arquivo independente que pode ser baixado separadamente

Um vídeo de 1 hora em 6 resoluções com segmentos de 4 segundos = **900 segmentos × 6 resoluções = 5.400 arquivos**. Por vídeo.

### Arquitetura do pipeline

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 720" width="100%" style="max-width:860px;height:auto;" role="img" aria-label="Pipeline de transcodificação de vídeo" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arr-pipe" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#555" />
</marker>
</defs>
<!-- Upload finalizado -->
<rect x="310" y="20" width="240" height="50" rx="6" fill="#ffffff" stroke="#999" stroke-width="1.5"/>
<text x="430" y="50" text-anchor="middle" font-size="13" font-weight="bold" fill="#333">Upload finalizado</text>
<!-- Arrow -->
<line x1="430" y1="70" x2="430" y2="98" stroke="#555" stroke-width="2" marker-end="url(#arr-pipe)"/>
<!-- Message Queue -->
<rect x="310" y="100" width="240" height="55" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2"/>
<text x="430" y="125" text-anchor="middle" font-size="13" font-weight="bold" fill="#4a235a">Message Queue</text>
<text x="430" y="143" text-anchor="middle" font-size="10" fill="#555">fila de jobs</text>
<!-- Arrow -->
<line x1="430" y1="155" x2="430" y2="183" stroke="#555" stroke-width="2" marker-end="url(#arr-pipe)"/>
<!-- Transcoding Orchestrator -->
<rect x="270" y="185" width="320" height="60" rx="8" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2"/>
<text x="430" y="213" text-anchor="middle" font-size="14" font-weight="bold" fill="#1a3a5c">Transcoding Orchestrator</text>
<text x="430" y="231" text-anchor="middle" font-size="10" fill="#555">divide em jobs</text>
<!-- Arrows from Orchestrator to Workers (fan-out, 7 distributed exit points) -->
<!-- Row 1: exit points distributed along bottom edge (x: 310, 360, 430, 500, 550) -->
<line x1="310" y1="245" x2="130" y2="278" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="360" y1="245" x2="310" y2="278" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="420" y1="245" x2="490" y2="278" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="500" y1="245" x2="670" y2="278" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<!-- Row 2: exit points for workers 5, 6, 7 -->
<line x1="350" y1="245" x2="190" y2="368" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="410" y1="245" x2="370" y2="368" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="530" y1="245" x2="640" y2="368" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<!-- Worker Row 1: 240p, 360p, 480p, 720p -->
<rect x="70" y="280" width="120" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5"/>
<text x="130" y="304" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Worker 1</text>
<text x="130" y="321" text-anchor="middle" font-size="10" fill="#555">gerar 240p</text>
<rect x="250" y="280" width="120" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5"/>
<text x="310" y="304" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Worker 2</text>
<text x="310" y="321" text-anchor="middle" font-size="10" fill="#555">gerar 360p</text>
<rect x="430" y="280" width="120" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5"/>
<text x="490" y="304" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Worker 3</text>
<text x="490" y="321" text-anchor="middle" font-size="10" fill="#555">gerar 480p</text>
<rect x="610" y="280" width="120" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5"/>
<text x="670" y="304" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Worker 4</text>
<text x="670" y="321" text-anchor="middle" font-size="10" fill="#555">gerar 720p</text>
<!-- Worker Row 2: 1080p, 4K, thumbnail -->
<rect x="130" y="370" width="120" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5"/>
<text x="190" y="394" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Worker 5</text>
<text x="190" y="411" text-anchor="middle" font-size="10" fill="#555">gerar 1080p</text>
<rect x="310" y="370" width="120" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="1.5"/>
<text x="370" y="394" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Worker 6</text>
<text x="370" y="411" text-anchor="middle" font-size="10" fill="#555">gerar 4K</text>
<rect x="550" y="370" width="180" height="55" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="1.5"/>
<text x="640" y="394" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Worker 7</text>
<text x="640" y="411" text-anchor="middle" font-size="10" fill="#555">thumbnail + preview</text>
<!-- Arrows from Workers to Blob Storage (fan-in, distributed entry points along top edge) -->
<line x1="130" y1="335" x2="330" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="310" y1="335" x2="370" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="490" y1="335" x2="450" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="670" y1="335" x2="530" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="190" y1="425" x2="350" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="370" y1="425" x2="410" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<line x1="640" y1="425" x2="490" y2="460" stroke="#555" stroke-width="1.5" marker-end="url(#arr-pipe)"/>
<!-- Blob Storage -->
<rect x="310" y="462" width="240" height="55" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2"/>
<text x="430" y="487" text-anchor="middle" font-size="13" font-weight="bold" fill="#1b5e20">Blob Storage</text>
<text x="430" y="505" text-anchor="middle" font-size="10" fill="#555">processed</text>
<!-- Arrow -->
<line x1="430" y1="517" x2="430" y2="538" stroke="#555" stroke-width="2" marker-end="url(#arr-pipe)"/>
<!-- Manifest -->
<rect x="310" y="540" width="240" height="45" rx="6" fill="#fff2cc" stroke="#d6b656" stroke-width="2"/>
<text x="430" y="568" text-anchor="middle" font-size="12" font-weight="bold" fill="#7c6200">Gerar manifest file (.m3u8)</text>
<!-- Arrow -->
<line x1="430" y1="585" x2="430" y2="608" stroke="#555" stroke-width="2" marker-end="url(#arr-pipe)"/>
<!-- Metadata DB -->
<rect x="280" y="610" width="300" height="50" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2"/>
<text x="430" y="633" text-anchor="middle" font-size="13" font-weight="bold" fill="#1a3a5c">Atualizar Metadata DB</text>
<text x="430" y="650" text-anchor="middle" font-size="10" fill="#555">status: ready</text>
<!-- Arrow -->
<line x1="430" y1="660" x2="430" y2="683" stroke="#555" stroke-width="2" marker-end="url(#arr-pipe)"/>
<!-- Push CDN -->
<rect x="310" y="685" width="240" height="50" rx="6" fill="#e1d5e7" stroke="#9673a6" stroke-width="2"/>
<text x="430" y="715" text-anchor="middle" font-size="13" font-weight="bold" fill="#4a235a">Origin pronto pro CDN</text>
</svg>

### Por que usar Message Queue aqui?

1. **Desacoplamento:** upload e transcoding são processos independentes. Se o transcoding está lento, uploads não são bloqueados.
2. **Retry automático:** se um worker falha no meio do job, o job volta pra fila e outro worker pega.
3. **Backpressure:** se há mais uploads que capacidade de transcoding, a fila absorve o pico. Nada é perdido.
4. **Priorização:** 360p de um vídeo novo passa na frente do 4K de outro, com uma fila por prioridade.

**Que tipo de fila?** Aqui eu usaria uma fila de jobs, como SQS, Service Bus ou RabbitMQ, em vez de Kafka. Um encoding de 10 minutos não combina com um consumer group tradicional: se o consumer passa mais de `max.poll.interval.ms` sem chamar `poll()`, e o [default são 5 minutos](https://docs.conduktor.io/learn/advanced/consumers/consumer-important-settings), o Kafka o considera morto e entrega a partição pra outro. O mesmo vídeo passa a ser codificado duas vezes, e o rebalance ainda interrompe os vizinhos.

Além disso, uma partição é consumida em ordem, então um 4K de 3 horas segura todo mundo que está atrás dele. Numa fila de jobs, cada mensagem tem seu próprio lock, que o worker renova enquanto trabalha. Kafka continua ótimo pra publicar o evento "vídeo pronto" pra busca, notificação e analytics.

### Paralelismo no transcoding

Cada resolução pode ser processada **em paralelo** (workers independentes). Mas podemos ir além: cada resolução pode ser dividida em **chunks temporais** e processada por workers diferentes.

Vídeo de 1 hora dividido em chunks de 5 minutos = 12 chunks × 6 resoluções = 72 jobs paralelos. Um vídeo de 1 hora que levaria 6 horas sequencialmente pode ficar pronto em **10-15 minutos** com paralelismo suficiente.

O corte precisa respeitar os keyframes. Cada segmento tem que começar num keyframe, e os keyframes têm que cair no mesmo instante em todas as resoluções. Se o 720p corta em 4,0s e o 1080p em 4,3s, o player troca de qualidade e o vídeo dá um salto ou trava. Por isso o orchestrator define os pontos de corte uma vez e manda os mesmos pra todos os workers.

## Deep Dive 2: CDN e Adaptive Bitrate Streaming

### O problema

Você está em São Paulo e quer ver um vídeo. O blob storage está em Virginia (us-east-1). Round-trip: ~120ms. O vídeo tem segmentos de 4 segundos a 2.5 Mbps.

Antes do primeiro frame, o player precisa abrir TCP, negociar TLS, baixar o manifest, baixar a playlist da resolução e só então o primeiro segmento. São pelo menos 5 round-trips:

```
Sem CDN: 5 × 120 ms = 600 ms, fora o download. O target de 500 ms já estourou.
Com CDN: 5 × 10 ms  = 50 ms. Sobram 450 ms pro download e pro decode.
```

Depois que o vídeo começa, 120 ms de latência quase não incomodam, porque o buffer absorve. O que mata sem CDN é o agregado: 25 Tbps saindo de uma região só.

### Como CDN funciona pra vídeo

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 380" width="100%" style="max-width:860px;height:auto;" role="img" aria-label="Fluxo de cache hit no streaming" font-family="Segoe UI, Arial, sans-serif">
<defs>
<marker id="arr-cdn" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth">
<path d="M0,0 L0,6 L9,3 z" fill="#555" />
</marker>
</defs>
<!-- Player -->
<rect x="40" y="140" width="220" height="60" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2"/>
<text x="150" y="166" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Player pede segmento 47</text>
<text x="150" y="184" text-anchor="middle" font-size="10" fill="#555">vídeo em 720p</text>
<!-- Arrow Player → CDN -->
<line x1="260" y1="170" x2="328" y2="170" stroke="#555" stroke-width="2" marker-end="url(#arr-cdn)"/>
<!-- CDN Edge (hexagon) -->
<polygon points="330,170 370,120 490,120 530,170 490,220 370,220" fill="#fff2cc" stroke="#d6b656" stroke-width="2"/>
<text x="430" y="165" text-anchor="middle" font-size="13" font-weight="bold" fill="#7c6200">CDN Edge</text>
<text x="430" y="183" text-anchor="middle" font-size="10" fill="#555">São Paulo: tenho no cache?</text>
<!-- Arrow CDN → Cache Hit (up-right) -->
<line x1="490" y1="135" x2="600" y2="80" stroke="#2e7d32" stroke-width="2" marker-end="url(#arr-cdn)"/>
<text x="540" y="95" font-size="11" font-weight="bold" fill="#2e7d32">SIM</text>
<!-- Cache Hit -->
<rect x="602" y="50" width="240" height="60" rx="6" fill="#d5e8d4" stroke="#82b366" stroke-width="2"/>
<text x="722" y="76" text-anchor="middle" font-size="12" font-weight="bold" fill="#1b5e20">Retorna imediatamente</text>
<text x="722" y="94" text-anchor="middle" font-size="10" fill="#555">cache hit</text>
<!-- Arrow CDN → Origin (down-right) -->
<line x1="490" y1="200" x2="600" y2="250" stroke="#c62828" stroke-width="2" marker-end="url(#arr-cdn)"/>
<text x="540" y="240" font-size="11" font-weight="bold" fill="#c62828">NÃO</text>
<!-- Busca no Origin -->
<rect x="602" y="225" width="240" height="60" rx="6" fill="#f8cecc" stroke="#b85450" stroke-width="2"/>
<text x="722" y="251" text-anchor="middle" font-size="12" font-weight="bold" fill="#8a1c1c">Busca no Origin</text>
<text x="722" y="269" text-anchor="middle" font-size="10" fill="#555">blob storage</text>
<!-- Arrow Origin → Retorna -->
<line x1="722" y1="285" x2="722" y2="313" stroke="#555" stroke-width="2" marker-end="url(#arr-cdn)"/>
<!-- Retorna pro player -->
<rect x="602" y="315" width="240" height="55" rx="6" fill="#dae8fc" stroke="#6c8ebf" stroke-width="2"/>
<text x="722" y="339" text-anchor="middle" font-size="12" font-weight="bold" fill="#1a3a5c">Retorna pro player</text>
<text x="722" y="357" text-anchor="middle" font-size="10" fill="#555">e cacheia localmente</text>
</svg>

**Cache hit ratio:** o acesso segue power law, com poucos vídeos concentrando a maior parte dos views, então 95% de hit é uma meta razoável pra entrevista.

Só que 5% de miss em 25 Tbps ainda são **1.25 Tbps batendo no origin**. E quando um vídeo estoura, centenas de edges dão miss no mesmo segmento ao mesmo tempo. A solução é uma camada intermediária (origin shield): os edges de uma região perguntam a um cache regional, que junta os pedidos iguais e faz um só ao blob storage.

### Adaptive Bitrate Streaming (ABR)

É isso que faz o YouTube mudar de qualidade automaticamente quando sua internet fica lenta.

**Como funciona:**

1. Quando o vídeo é transcodificado, geramos um **manifest file** (`.m3u8` pra HLS, `.mpd` pra DASH)
2. O manifest lista todos os segmentos disponíveis em cada resolução:

```
#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=500000,RESOLUTION=426x240
/videos/vid_abc123/240p/playlist.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=1000000,RESOLUTION=640x360
/videos/vid_abc123/360p/playlist.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1280x720
/videos/vid_abc123/720p/playlist.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=5000000,RESOLUTION=1920x1080
/videos/vid_abc123/1080p/playlist.m3u8
```

3. O player monitora a velocidade de download em tempo real
4. Se o segmento anterior demorou pra baixar → próximo segmento em resolução menor
5. Se está baixando rápido → aumenta resolução gradualmente

**O resultado:** muito menos buffering e quedas de qualidade mais suaves. O player se adapta em tempo real, e como os segmentos são curtos a troca costuma passar despercebida.

### HLS vs DASH

| | HLS (Apple) | DASH (MPEG) |
|---|------------|-------------|
| Formato manifest | .m3u8 | .mpd (XML) |
| Codec support | H.264, HEVC | Qualquer codec |
| Compatibilidade | iOS nativo, amplo | Android, browsers |
| DRM | FairPlay | Widevine, PlayReady |
| Segmentos | .ts ou .fmp4 | .m4s (fragmentos MP4) |

Na prática, players grandes suportam os dois. Browser e Android costumam funcionar muito bem com DASH; no ecossistema Apple, HLS continua forte. Netflix e outras plataformas misturam protocolos conforme o device.

## Deep Dive 3: Database design

### Metadata DB (PostgreSQL / MySQL - relacional)

```sql
CREATE TABLE videos (
    id           UUID PRIMARY KEY,
    user_id      UUID NOT NULL,
    title        VARCHAR(500) NOT NULL,
    description  TEXT,
    status       TEXT NOT NULL CHECK (status IN ('uploading', 'processing', 'ready', 'failed')),
    duration_ms  BIGINT,
    file_size    BIGINT,
    manifest_url VARCHAR(1000),
    created_at   TIMESTAMP DEFAULT NOW(),
    updated_at   TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_videos_user_id ON videos(user_id);
CREATE INDEX idx_videos_status ON videos(status);
CREATE INDEX idx_videos_created_at ON videos(created_at);

CREATE TABLE video_renditions (
    video_id      UUID REFERENCES videos(id),
    resolution    VARCHAR(10),  -- '720p', '1080p', etc
    bitrate_kbps  INT,
    segment_count INT,
    storage_url   VARCHAR(1000),
    PRIMARY KEY (video_id, resolution)
);
```

**Por que SQL aqui?** Metadata de vídeo é relacional (vídeo pertence a user, tem várias renditions). Volume de escrita é gerenciável (~12/s). Queries precisam de filtros complexos (por user, por status, por data).

### Sharding strategy

Com 1 milhão de vídeos/dia, após 3 anos temos ~1 bilhão de registros. Precisa shardear.

**Shard por video_id (hash-based):**
- ✅ Distribui uniformemente
- ✅ Lookup por ID é direto (sabe qual shard ir)
- ❌ Query "todos os vídeos do user X" precisa ir em todos os shards (scatter-gather)

**Shard por user_id:**
- ✅ "Meus vídeos" é query local num shard só
- ❌ Hot spots: um canal com 10M vídeos sobrecarrega um shard
- ❌ Distribuição desigual

**O que eu faria:** shard por `video_id`, porque abrir um vídeo é de longe a query mais frequente, e uma tabela `videos_by_user` shardeada por `user_id`, só com IDs e datas, pra listar o canal. O preço é manter as duas em sincronia: a segunda é atualizada por evento e pode atrasar alguns segundos, o que o requisito de consistência eventual permite.

### Search Index (Elasticsearch)

```json
{
  "video_id": "vid_abc123",
  "title": "System Design na Prática",
  "description": "Como projetar o YouTube em 45 minutos...",
  "tags": ["system-design", "arquitetura", "entrevista"],
  "channel_name": "Ricardo Martins",
  "upload_date": "2026-05-19",
  "view_count": 142000,
  "duration_seconds": 1847
}
```

Elasticsearch roda em paralelo ao banco principal. Toda vez que um vídeo fica "ready", um evento atualiza o índice de busca. Search queries nunca tocam o PostgreSQL.

Cuidado com a escrita dupla. Se o worker atualiza o banco e morre antes de publicar o evento, o vídeo existe mas nunca aparece na busca, e nenhum alerta dispara. Grave o evento numa tabela `outbox` na mesma transação do status e deixe um processo separado publicar a partir dela.

### Progress tracking (DynamoDB / Cassandra - NoSQL)

```json
{
  "partition_key": "usr_xyz",
  "sort_key": "vid_abc123",
  "position_seconds": 342,
  "updated_at": "2026-05-19T14:30:00Z"
}
```

**Por que NoSQL aqui?** ~1 milhão de writes/s no pico, access pattern simples, sem joins, e perder alguns segundos de progresso é aceitável. Com `user_id` como partition key, a lista "continue assistindo" lê uma partição só. Se a chave fosse `user#video`, essa tela exigiria um índice extra ou um scan.

## Deep Dive 4: Handling failures

### Upload falha no meio

**Solução: Multipart upload com resumable chunks**

O client divide o arquivo em chunks de 5 MB. Cada chunk é uploaded independentemente. Se um chunk falha, só aquele chunk é retransmitido.

```
Vídeo de 500 MB ÷ 5 MB/chunk = 100 chunks

Chunk 1  ✅ uploaded
Chunk 2  ✅ uploaded
...
Chunk 47 ❌ falhou (conexão caiu)
...
Reconecta → retoma do chunk 47
Chunk 47 ✅ uploaded
...
Chunk 100 ✅ uploaded → upload completo
```

O blob storage (S3/Azure Blob) suporta isso nativamente. O client guarda quais partes já foram confirmadas, ou pergunta ao storage com `ListParts` quando reabre o app.

### Transcoding worker morre no meio

O job volta pra fila (message queue garante at-least-once delivery). Outro worker pega. Mas e os segmentos já processados?

**Solução: idempotência por segmento.** Cada worker verifica se o segmento de output já existe no blob storage antes de processar. Se já existe, pula. Isso faz o retry ser barato.

Duas condições pra isso funcionar. O nome do segmento precisa incluir a versão do encoder e dos parâmetros, senão um reprocessamento com configuração nova reaproveita segmento velho. E o manifest só é publicado quando todos os segmentos daquela resolução existem, porque um manifest que aponta pra segmento faltando trava o player no meio do vídeo.

### CDN edge fica indisponível

**Solução: DNS-based failover.** O CDN provider (Cloudflare, CloudFront, Akamai) automaticamente roteia pra outro edge. É transparente pro client.

### Metadata DB fica indisponível

**Solução: Read replicas + cache.**

- Writes vão pro primary (com retry e circuit breaker)
- Reads vão pras replicas ou cache (Redis)
- Se tudo cair: o streaming continua funcionando (CDN tem os vídeos), apenas metadata/busca fica degradada

## Trade-offs e decisões

| Decisão | Alternativa | Por que essa escolha |
|---------|-------------|---------------------|
| Pre-signed URL (upload direto) | Upload via API server | ~144 Gbps no pico só copiando bytes |
| Transcoding async (queue) | Transcoding síncrono | Não dá pra bloquear upload por 30 min |
| CDN pra streaming | Streaming do origin | 25 Tbps de pico exige edge global |
| SQL pra metadata | NoSQL pra tudo | Metadata é relacional e volume de write é baixo |
| NoSQL pra progresso | SQL pra tudo | ~1M writes/s no pico, key-value simples |
| Cursor pagination | Offset pagination | Offset não escala com milhões de resultados |
| HLS/DASH segmentado | Download completo | Adaptive bitrate + inicio instantâneo |
| Eventual consistency | Strong consistency | Upload não precisa aparecer instantaneamente |

## Como escalar além

Se a entrevista permitir, mencione:

1. **Multi-region:** replicar metadata e vídeos populares em múltiplas regiões
2. **Cold storage tier:** vídeos com zero views há 1 ano vão pra storage mais barato (S3 Glacier)
3. **Pre-warming CDN:** vídeos de canais populares fazem push pro CDN antes de publicar
4. **ML pra transcoding:** nem todo vídeo precisa de 4K. Detectar conteúdo e gerar só as resoluções que fazem sentido
5. **Edge transcoding:** pra reduzir tempo de processamento, transcodar em servidores próximos ao uploader

## Resumo

| Componente | Tecnologia | Motivo |
|-----------|-----------|--------|
| API Server | Load-balanced stateless servers | Escalabilidade horizontal |
| Upload | Pre-signed URLs → Blob Storage | Elimina bottleneck |
| Processamento | Fila de jobs + workers pool | Async, retry, paralelismo |
| Storage (vídeo) | S3/Azure Blob + CDN | Escala de PBs + baixa latência |
| Storage (metadata) | PostgreSQL sharded por video_id | Lookup por ID, transação com outbox |
| Storage (progresso) | DynamoDB/Cassandra | Alta escrita, key-value |
| Busca | Elasticsearch | Full-text, relevância |
| Cache | Redis | Metadata hot, sessões |
| Streaming | HLS/DASH via CDN | Adaptive bitrate |

## Leitura complementar

- [HTTP Live Streaming](https://developer.apple.com/streaming/)
- [MPEG-DASH overview](https://dashif.org/)
- [How Netflix Works: Content Delivery](https://netflixtechblog.com/)

---

*Esse é o segundo artigo da série [System Design na Prática](/series/system-design-na-prática/). No próximo, vamos projetar o WhatsApp: messaging em tempo real com WebSockets, presença online, e criptografia end-to-end.*
