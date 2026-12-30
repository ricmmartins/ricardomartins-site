---
slug: "instalando-o-oh-my-zsh-no-bash-do-windows"
aliases:
  - "/2017/09/15/instalando-o-oh-my-zsh-no-bash-do-windows/"
  - "/posts/instalando-o-oh-my-zsh-no-bash-do-windows/"
title: "Oh My Zsh no Windows com WSL: instalação passo a passo"
date: '2017-09-15T14:51:54-04:00'
lastmod: 2026-12-30T16:00:00-05:00
description: "Como instalar o Zsh e o Oh My Zsh no Windows com WSL, com o tema agnoster, a fonte certa no Windows Terminal e os plugins de sugestão e cores."
categories:
  - Windows
tags:
  - windows
  - wsl
  - linux
  - zsh
---

O Oh My Zsh roda no Windows dentro do WSL, que é um Linux de verdade ao lado do Windows. São quatro passos: WSL, Zsh, Oh My Zsh e a fonte. Leva uns 15 minutos.

Este post é de 2017, quando o WSL ainda se chamava Bash no Windows. Foi reescrito em dezembro de 2026, e os comandos do Linux foram testados no Ubuntu 24.04.

## 1. Instale o WSL

Abra o PowerShell como administrador:

```powershell
wsl --install
```

O comando [ativa o WSL e instala o Ubuntu](https://learn.microsoft.com/windows/wsl/install). Reinicie o computador, abra o **Ubuntu** no menu Iniciar e crie o usuário e a senha. Funciona no Windows 11 e no Windows 10 a partir da versão 2004.

O bash já vem pronto. Se era só isso que você procurava, pode parar aqui.

## 2. Instale o Zsh

Daqui em diante, os comandos rodam no Ubuntu:

```bash
sudo apt update
sudo apt install zsh git curl
```

## 3. Instale o Oh My Zsh

Baixe o instalador, dê uma olhada e execute:

```bash
curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh -o install.sh
less install.sh
sh install.sh
```

Ele pergunta se você quer trocar o shell padrão para o Zsh. Responda `Y`. O tutorial antigo colocava um `exec zsh` no `.bashrc`, e isso não é mais necessário.

## 4. Escolha o tema

Abra o `~/.zshrc` e troque a linha do tema:

```bash
ZSH_THEME="agnoster"
```

Recarregue:

```bash
exec zsh
```

Se aparecerem quadrados no lugar das setas, falta a fonte. É o próximo passo.

## 5. Instale a fonte certa

A fonte é do Windows, e não do Linux. Instalar dentro do Ubuntu não muda nada.

1. Baixe a **Cascadia Code** na [página de versões da Microsoft](https://github.com/microsoft/cascadia-code/releases). O arquivo zip traz a variante **Cascadia Code NF**, que tem os símbolos.
2. Abra o arquivo da fonte e clique em **Instalar**.
3. No Windows Terminal, vá em **Configurações**, escolha o perfil do **Ubuntu** e abra **Aparência**.
4. Em **Tipo de fonte**, escolha **Cascadia Code NF** e salve.

## 6. Adicione os dois plugins que mais ajudam

Um sugere comandos do seu histórico enquanto você digita. O outro pinta de vermelho o comando que não existe.

```bash
git clone https://github.com/zsh-users/zsh-autosuggestions \
  ~/.oh-my-zsh/custom/plugins/zsh-autosuggestions
git clone https://github.com/zsh-users/zsh-syntax-highlighting \
  ~/.oh-my-zsh/custom/plugins/zsh-syntax-highlighting
```

No `~/.zshrc`, troque a linha dos plugins:

```bash
plugins=(git zsh-autosuggestions zsh-syntax-highlighting)
```

Rode `exec zsh` de novo. Para aceitar uma sugestão, use a seta para a direita.

## Problemas comuns

**O terminal continua abrindo no bash.** Rode `chsh -s $(which zsh)`, feche todas as janelas do Ubuntu e abra de novo.

**O Zsh ficou lento.** Costuma ser projeto guardado em `/mnt/c`. O tema consulta o Git a cada comando, e o acesso aos arquivos do Windows é mais lento. Deixe os projetos em `~`, dentro do Linux.

**Quero desfazer.** Rode `uninstall_oh_my_zsh`.

Com o WSL pronto, você também consegue rodar Docker e Kubernetes no computador. Um uso prático é o [laboratório de pod com GPU em Pending](/incidente-01-pod-gpu-pending/).
