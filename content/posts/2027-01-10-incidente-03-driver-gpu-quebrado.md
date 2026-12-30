---
slug: "incidente-03-driver-gpu-quebrado"
title: "Laboratório: o nvidia-smi parou de funcionar e ninguém fez deploy"
description: "Laboratório gratuito de infraestrutura de IA: conserte um nó com o erro Driver/library version mismatch em um servidor simulado. Só precisa de Python."
date: 2027-01-10T08:00:00-05:00
categories:
  - AI
tags:
  - ai
  - infraestrutura
  - gpu
  - nvidia
  - linux
  - laboratorio
  - troubleshooting
---

Este é o incidente 3 de uma série de cinco. Você recebe um servidor quebrado, investiga e corrige. Um verificador confere o resultado.

O servidor é simulado. Sem uma GPU não dá para quebrar o driver de verdade, então um programa em Python responde aos comandos como o nó responderia. As mensagens de erro seguem as do driver da NVIDIA, do DKMS e do Ubuntu. Nenhum comando roda no seu computador, nem o `reboot`.

**Tempo:** 20 a 30 minutos. **Nível:** você já administra Linux pelo terminal.

## O chamado

> **De:** Time de ML
> **Prioridade:** alta
>
> Nenhum job novo sobe no gpu-01 desde hoje cedo. O nvidia-smi dá erro. Ninguém fez deploy. Tem um treino nosso rodando lá desde ontem e ele parece normal. Por favor, não perca esse treino.

## Prepare o ambiente

Você só precisa de Python 3.

```bash
mkdir incidente-03 && cd incidente-03
curl -fsSLO https://ricardomartins.com.br/labs/incidente-03/no.py
python3 no.py
```

Aparece um prompt `gpu-01$`. Digite `ajuda` para ver os comandos que o nó entende. Para recomeçar do zero, digite `sair` e abra de novo.

## Sua missão

Deixe o nó funcionando, com três condições:

- o treino para sem perder trabalho;
- a GPU continua funcionando depois do próximo reboot;
- o driver não muda sozinho outra vez.

Comece por aqui:

```bash
nvidia-smi
```

Quando achar que resolveu, digite `verificar`.

## Pistas

Tente antes de abrir. Elas vão da mais leve para a mais direta.

<details><summary>Pista 1: o erro fala em duas versões</summary>

O driver tem uma parte no kernel e outra em bibliotecas. Compare a versão que está na memória com a que está no disco: `cat /proc/driver/nvidia/version` e `modinfo nvidia`.

</details>

<details><summary>Pista 2: antes de reiniciar</summary>

Olhe quem está usando a GPU com `fuser -v /dev/nvidia0`. Depois leia o que o dono do processo deixou escrito em `/srv/treino`.

</details>

<details><summary>Pista 3: o que mais mudou de madrugada</summary>

O `/var/log/apt/history.log` mostra outro pacote instalado junto com o driver. Compare `uname -r` com `ls /lib/modules` e com `dkms status`.

</details>

## Solução

<details><summary>Abrir a solução completa</summary>

**1. Compare as versões**

```bash
cat /proc/driver/nvidia/version
modinfo nvidia
```

A memória tem o módulo 535.183.01. O disco tem o 535.216.01. O `unattended-upgrades` trocou o driver de madrugada, com o módulo antigo ainda carregado. O treino segue vivo porque já estava com a biblioteca antiga aberta.

**2. Veja o que vai acontecer no próximo boot**

```bash
uname -r
ls /lib/modules
dkms status
```

O nó roda o kernel 6.8.0-45, e o 6.8.0-52 já está instalado. O DKMS só compilou o módulo para o 45. Reiniciar agora trocaria um erro por outro.

**3. Prepare o kernel novo**

```bash
sudo apt install linux-headers-generic
```

Faltavam os headers do kernel 52. Instalar esse pacote faz o DKMS compilar o módulo que faltava. O `linux-headers-generic` também traz os headers dos próximos kernels. O `linux-headers-$(uname -r)` não ajuda aqui, porque aponta para o kernel que está rodando agora.

**4. Pare o treino do jeito certo**

```bash
cat /srv/treino/LEIAME
kill -TERM 4242
```

O processo salva um checkpoint antes de sair. Com `kill -9` ou um reboot direto, seriam 5 horas perdidas.

**5. Reinicie e confira**

```bash
sudo reboot
nvidia-smi
```

**6. Trave a versão do driver**

```bash
sudo apt-mark hold nvidia-driver-535
verificar
```

**E sem reiniciar?** Também dá. Depois de parar o treino, pare o `nvidia-persistenced`, descarregue os módulos e carregue de novo:

```bash
sudo systemctl stop nvidia-persistenced
sudo rmmod nvidia_uvm nvidia_drm nvidia_modeset nvidia
sudo modprobe nvidia_uvm
```

O passo 3 continua necessário. Sem ele, o nó quebra no próximo reboot.

</details>

## O que levar para o trabalho

**Este erro costuma ser uma atualização pela metade.** `Driver/library version mismatch` quer dizer que a biblioteca no disco e o módulo na memória são de versões diferentes. Reiniciar resolve, desde que exista um módulo compilado para o kernel que vai subir.

**Confira o próximo boot antes de reiniciar.** Compare os kernels instalados com a saída do `dkms status`. São dois comandos.

**Trate o driver como mudança planejada.** Com o `hold`, o pacote deixa de receber atualização automática, inclusive as de segurança. Alguém precisa ser dono dessa atualização.

**Monitore a GPU, e não só a máquina.** O nó respondia a tudo normalmente. Só quem tentou usar a GPU percebeu.

Os nomes dos pacotes e a forma de instalar o driver variam. Este nó usa Ubuntu com DKMS. Em AKS ou com a extensão de driver do Azure, quem cuida disso é outra ferramenta.

O caso parecido, em que o kernel novo já subiu sem driver, está no [playbook de troubleshooting](/troubleshooting-playbook-os-incidentes-que-vao-te-acordar-as-2am/). O laboratório anterior é o [429 do Azure OpenAI](/incidente-02-azure-openai-429/).

*Este laboratório faz parte do guia de [infraestrutura de IA](/infraestrutura-de-ia/).*

*O cenário é fictício, mas o tipo de problema é real.*
