---
slug: "top5-ferramentas-gratuitas-para-gerenciamento-de-redes"
aliases:
  - "/2009/09/30/top5-ferramentas-gratuitas-para-gerenciamento-de-redes/"
  - "/posts/top5-ferramentas-gratuitas-para-gerenciamento-de-redes/"
title: "Monitoramento de rede: 7 ferramentas gratuitas e quando usar cada uma"
date: '2009-09-30T00:34:10-04:00'
lastmod: 2026-12-30T16:00:00-05:00
description: "Software gratuito para monitorar rede, tráfego e servidores: Zabbix, LibreNMS, Checkmk, PRTG, ntopng, Uptime Kuma e Wireshark, com o caso de uso de cada um."
categories:
  - Networking
tags:
  - networking
  - monitoramento
  - zabbix
  - linux
---

Se você quer uma resposta só: para uma rede de empresa, comece pelo **Zabbix**. Se quase tudo é switch e roteador, o **LibreNMS** dá menos trabalho. Para saber se um site ou servidor caiu, o **Uptime Kuma** resolve em poucos minutos.

Este post é de 2009 e listava cinco utilitários da SolarWinds. Foi reescrito em dezembro de 2026 com o que faz sentido usar hoje.

## Qual ferramenta escolher

| Você quer | Use | Onde roda |
|---|---|---|
| Monitorar servidores, rede e aplicações em um lugar só | Zabbix | Linux |
| Monitorar switches, roteadores e links por SNMP | LibreNMS | Linux |
| Monitorar servidores com descoberta automática de serviços | Checkmk Community | Linux |
| Uma rede pequena, administrada pelo Windows | PRTG | Windows |
| Saber quem está usando a banda | ntopng | Linux |
| Receber um aviso quando algo sair do ar | Uptime Kuma | Docker |
| Investigar um problema pacote a pacote | Wireshark | Windows, Linux e macOS |

As cinco primeiras se sobrepõem. Ninguém precisa de todas.

## Zabbix

É a opção mais completa entre as gratuitas. Coleta por agente, SNMP e HTTP, tem alertas, gráficos e modelos prontos para muitos equipamentos. O código é aberto, sem versão paga com mais recursos.

A versão atual com suporte longo é a [8.0 LTS, de novembro de 2026](https://www.zabbix.com/life_cycle_and_release_policy), com suporte até 2031. Se você ainda usa a 6.0, o suporte acaba em 28 de fevereiro de 2027.

O custo é o tempo de configuração. Reserve alguns dias até os alertas pararem de incomodar.

## LibreNMS

É feito para equipamento de rede. Você informa a comunidade SNMP e o endereço de um switch, e ele descobre os vizinhos sozinho. Em seguida já mostra tráfego por porta, erros e temperatura.

Antes de cadastrar um equipamento, confirme que ele responde:

```bash
sudo apt install snmp
snmpwalk -v2c -c SUA_COMUNIDADE 192.168.0.1 1.3.6.1.2.1.1
```

Se vier o nome e o modelo, o LibreNMS também vai conseguir. Se não vier nada, o problema está no SNMP do equipamento ou no firewall. Troque a comunidade padrão `public` e, se o equipamento permitir, use SNMPv3.

## Checkmk Community

Antes se chamava Raw Edition. Você instala um agente no servidor, e ele encontra discos, serviços e interfaces para monitorar. Fica pronto mais rápido que o Zabbix e é menos flexível. Parte dos recursos só existe nas edições pagas.

## PRTG

É um produto comercial com uma [versão gratuita de até 100 sensores](https://www.paessler.com/monitoring/comparison/open-source-monitoring-alternative), sem prazo. Um sensor é uma medida, e não um equipamento: uma porta de switch é um sensor, o ping é outro. Contando de 5 a 10 sensores por equipamento, dá para uns 10 a 20 equipamentos.

É a escolha mais simples para quem só tem servidor Windows.

## ntopng

As ferramentas anteriores mostram que o link está cheio. O ntopng mostra quem encheu, por endereço, protocolo e aplicação. Para isso, ele precisa enxergar o tráfego: rode no gateway ou espelhe a porta do switch para a máquina dele.

## Uptime Kuma

Testa de fora se um site, uma porta ou um servidor responde, e avisa por Telegram, e-mail e outros canais. Para subir com Docker:

```bash
docker run -d --name uptime-kuma --restart unless-stopped \
  -p 127.0.0.1:3001:3001 -v uptime-kuma:/app/data \
  louislam/uptime-kuma:2
```

Abra `http://localhost:3001` e crie o usuário. Rode em uma máquina fora da rede que você monitora. Se ele cair junto, ninguém recebe o aviso.

## Wireshark

Não é monitoramento contínuo. É o que você abre depois que o alerta chegou e os gráficos não explicaram. Capture perto do problema e filtre por endereço, senão o arquivo fica grande demais para ler.

## Só quero ver o tráfego desta máquina

Você não precisa instalar um servidor para isso.

No Linux:

```bash
sudo apt install iftop nethogs
sudo iftop      # tráfego por conexão
sudo nethogs    # tráfego por processo
```

No Windows, aperte `Win + R`, digite `resmon` e abra a aba **Rede**. Ela mostra o tráfego por processo.

## Por onde começar

1. Liste o que não pode parar: link de internet, firewall, switch principal, servidores críticos.
2. Monitore só isso primeiro, com três medidas: está no ar, quanto do link está em uso e quanto disco sobra.
3. Crie alerta apenas para o que exige ação. Alerta que ninguém atende vira ruído.
4. Só depois adicione o resto.

Para métricas de aplicação e Kubernetes, o par mais usado é Prometheus com Grafana. E se o servidor tem GPU, as medidas mudam: veja [monitoramento e observabilidade para IA](/monitoramento-e-observabilidade-para-ai/).
