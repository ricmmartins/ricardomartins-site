---
slug: "coreos-o-que-e-e-como-funciona"
aliases:
  - "/2015/05/05/coreos-o-que-e-e-como-funciona/"
  - "/posts/coreos-o-que-e-e-como-funciona/"
title: "CoreOS: o que era, o que aconteceu e o que usar hoje"
date: '2015-05-05T19:05:52-04:00'
lastmod: 2026-12-30T16:00:00-05:00
description: "O CoreOS Container Linux acabou em 2020. Veja o que aconteceu e como escolher entre Fedora CoreOS, Flatcar e RHEL CoreOS, com exemplo de configuração."
categories:
  - Linux
tags:
  - linux
  - containers
  - kubernetes
  - coreos
---

O CoreOS original, chamado Container Linux, [acabou em 26 de maio de 2020](https://www.redhat.com/en/technologies/cloud-computing/openshift/what-was-coreos) e não recebe mais correção de segurança. No lugar dele, use **Flatcar** se quer continuar com o mesmo modelo, **Fedora CoreOS** se prefere o mundo Fedora e Podman, e **RHEL CoreOS** se usa OpenShift.

Este post é de 2015, quando o CoreOS era novidade. Foi reescrito em dezembro de 2026.

## O que é o CoreOS

É um Linux mínimo, feito só para rodar containers. Ele muda três hábitos de quem administra servidor:

- **Não tem gerenciador de pacotes.** Não existe `apt` nem `yum`. O que você precisa roda em container.
- **O sistema é somente leitura.** Ninguém entra por SSH para ajustar um arquivo do sistema.
- **A atualização troca o sistema inteiro.** A versão nova fica guardada ao lado da atual e entra no próximo reboot. Se der errado, a máquina volta para a anterior.

O ganho é ter servidores iguais entre si. O preço é aprender a configurar tudo antes do primeiro boot.

## O que aconteceu

A Red Hat comprou a empresa CoreOS em 2018. Juntou a tecnologia com o Project Atomic, que era a resposta dela ao CoreOS, e lançou o Fedora CoreOS como sucessor oficial. O Container Linux foi encerrado em 2020.

Antes disso, a empresa alemã Kinvolk tinha criado o Flatcar, uma cópia compatível que continuou o projeto. Em 2024, o Flatcar [entrou na CNCF](https://www.cncf.io/blog/2024/10/29/flatcar-brings-container-linux-to-the-cncf-incubator/), a fundação que cuida do Kubernetes.

As ferramentas que vinham junto tiveram destinos diferentes:

| Em 2015 | Hoje |
|---|---|
| etcd | Vivo. É o banco de dados do Kubernetes |
| Flannel | Vivo. É uma das opções de rede do Kubernetes |
| fleet | [Encerrado](https://github.com/coreos/fleet). O Kubernetes faz esse papel |
| rkt | [Encerrado](https://github.com/rkt/rkt). O containerd e o CRI-O ocuparam o espaço |
| cloud-config | Trocado pelo Ignition |

## Qual usar hoje

| | Flatcar | Fedora CoreOS | RHEL CoreOS |
|---|---|---|---|
| Origem | Continuação do Container Linux | Projeto Fedora | Red Hat |
| Uso típico | Nós de Kubernetes e Docker | Containers com Podman | Só dentro do OpenShift |
| Escolha se | Vem do CoreOS antigo ou quer algo neutro | Já usa Fedora ou RHEL | Já usa OpenShift |

Se você usa um Kubernetes gerenciado, como AKS, EKS ou GKE, o provedor escolhe e atualiza o sistema dos nós. Nesse caso, a decisão raramente é sua.

## Como configurar

No CoreOS antigo, você escrevia um cloud-config. No Flatcar e no Fedora CoreOS, escreve um arquivo **Butane** em YAML e converte para **Ignition**, que o sistema lê uma única vez, no primeiro boot.

Este exemplo cria um usuário e sobe um nginx no Flatcar:

```yaml
variant: flatcar
version: 1.0.0
passwd:
  users:
    - name: core
      ssh_authorized_keys:
        - ssh-ed25519 AAAA...sua-chave
systemd:
  units:
    - name: web.service
      enabled: true
      contents: |
        [Unit]
        Description=nginx em container
        After=docker.service
        Requires=docker.service
        [Service]
        ExecStartPre=-/usr/bin/docker rm -f web
        ExecStart=/usr/bin/docker run --name web -p 80:80 docker.io/library/nginx:stable
        Restart=always
        [Install]
        WantedBy=multi-user.target
```

Converta e valide:

```bash
docker run --rm -i quay.io/coreos/butane:release --strict < servidor.bu > servidor.ign
```

Entregue o `servidor.ign` na criação da máquina. Na nuvem, é o campo de dados do usuário. Quem espera editar o arquivo depois e reiniciar se frustra: para mudar a configuração, você cria outra máquina.

## Ainda tenho CoreOS antigo rodando

Trate como sistema sem suporte. O caminho mais curto costuma ser o Flatcar, que nasceu como substituto compatível. Crie máquinas novas ao lado, mova os containers e desligue as antigas.

O post com a [instalação do CoreOS em cluster](/coreos-como-realizar-a-instalacao-basica/), de 2015, fica no ar só como registro. Os comandos dele não funcionam mais.
