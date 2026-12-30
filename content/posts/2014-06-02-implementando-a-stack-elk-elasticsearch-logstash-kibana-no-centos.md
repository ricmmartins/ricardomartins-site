---
slug: "implementando-a-stack-elk-elasticsearch-logstash-kibana-no-centos"
aliases:
  - "/2014/06/02/implementando-a-stack-elk-elasticsearch-logstash-kibana-no-centos/"
  - "/posts/implementando-a-stack-elk-elasticsearch-logstash-kibana-no-centos/"
title: "Stack ELK com Docker: Elasticsearch, Logstash e Kibana na prática"
date: '2014-06-02T17:47:12-04:00'
lastmod: 2026-12-30T16:00:00-05:00
description: "Suba Elasticsearch, Logstash e Kibana 9 com Docker Compose, envie um log do nginx, ache o erro 500 com uma consulta e veja o que muda em produção."
categories:
  - Linux
tags:
  - elasticsearch
  - linux
  - logs
  - docker
  - observabilidade
---

A stack ELK junta três ferramentas para trabalhar com logs. O **Logstash** lê e organiza, o **Elasticsearch** guarda e busca, e o **Kibana** mostra. Aqui você sobe as três com Docker, envia 500 linhas de log e descobre qual página está dando erro 500.

Este post é de 2014 e instalava a versão 1 no CentOS 6, com Redis e nginx no caminho. Foi reescrito em dezembro de 2026 com a versão 9.6, e tudo abaixo foi testado nela.

## Prepare o ambiente

Você precisa de Docker com Compose e de uns 4 GB de memória livre.

```bash
mkdir elk && cd elk
for f in compose.yaml logstash.conf gerar-logs.sh; do
  curl -fsSLO https://ricardomartins.com.br/labs/elk/$f
done
chmod +x gerar-logs.sh
./gerar-logs.sh
docker compose up -d
```

Leia os arquivos antes de rodar. O `gerar-logs.sh` cria um log de acesso de exemplo, no formato do nginx. **A segurança do Elasticsearch está desligada** para simplificar, e as portas só abrem em `127.0.0.1`. Não use essa configuração em servidor.

Depois de um ou dois minutos, confira se os registros chegaram:

```bash
curl -s localhost:9200/logs-web-lab/_count
```

O `count` deve mostrar 500.

## O que o Logstash faz

O arquivo `logstash.conf` tem três partes: de onde vem, o que fazer e para onde vai.

```ruby
input {
  file {
    path => "/logs/*.log"
    start_position => "beginning"
  }
}

filter {
  grok { match => { "message" => "%{COMBINEDAPACHELOG}" } }
  date { match => [ "timestamp", "dd/MMM/yyyy:HH:mm:ss Z" ] }
}
```

O `grok` transforma a linha de texto em campos, como página, status e endereço do cliente. O `date` usa a hora que está no log. Sem ele, todo registro fica com a hora em que o Logstash leu a linha, e um log de ontem aparece como se fosse de agora.

## Ache o problema

Abra `http://localhost:5601/app/discover`. O Kibana já mostra os registros. Se a tela estiver vazia, aumente o período no canto superior direito.

![Tela Discover do Kibana com os 500 registros de log carregados](/images/elk-kibana-discover.png)

Troque a consulta por esta e clique em **Search**:

```
FROM logs-web-lab
| WHERE http.response.status_code >= 500
| STATS erros = COUNT(*) BY url.original
| SORT erros DESC
```

O resultado aponta a página `/api/pedidos`, com 25 erros. No arquivo de texto, você teria que montar isso com `awk` e `sort`. Com dez servidores, teria que repetir em cada um.

## Se os registros não aparecerem

Siga o caminho do log, na ordem:

1. `docker compose ps`: os três containers estão de pé?
2. `docker compose logs logstash`: ele leu o arquivo ou reclamou da configuração?
3. `curl localhost:9200/_cat/indices?v`: o índice existe e tem documentos?
4. Procure a etiqueta `_grokparsefailure`. Ela marca as linhas que não casaram com o padrão.

Se o Elasticsearch reiniciar sozinho, quase sempre é falta de memória. Diminua o `-Xmx1g` do `compose.yaml` ou aumente a memória do Docker.

## O que muda em produção

- **Ligue a segurança.** A instalação normal já vem com senha e TLS. O laboratório desliga os dois.
- **Use pelo menos três nós.** Com um só, perder a máquina é perder os logs.
- **Defina por quanto tempo guardar.** Sem uma política de retenção, o disco enche. É a causa mais comum de parada em ambiente pequeno.
- **Coloque um coletor leve nos servidores.** O Elastic Agent ou o Filebeat leem o arquivo e enviam. O Logstash fica no meio, só quando você precisa transformar os dados.
- **Mantenha a mesma versão** em todos os componentes.

O Redis do tutorial antigo servia de fila entre o coletor e o Logstash. Hoje o Logstash tem fila em disco, e volumes grandes costumam usar Kafka.

## Preciso mesmo do ELK?

Depende da pergunta. O Elasticsearch indexa o conteúdo inteiro, então a busca é rápida e o custo de memória e disco é alto. Se você só filtra por servidor e horário, o Grafana Loki guarda mais por menos. Se já está no Azure, o Log Analytics evita operar o cluster.

Para limpar tudo:

```bash
docker compose down -v
```

O próximo passo é [enviar dados de outras fontes para o ELK](/enviando-dados-externos-para-a-stack-elk/). Esse post ainda é da versão antiga, mas a ideia é a mesma.
