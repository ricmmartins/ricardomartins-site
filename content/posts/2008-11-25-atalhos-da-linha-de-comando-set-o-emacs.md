---
slug: "atalhos-da-linha-de-comando-set-o-emacs"
aliases:
  - "/2008/11/25/atalhos-da-linha-de-comando-set-o-emacs/"
  - "/posts/atalhos-da-linha-de-comando-set-o-emacs/"
title: 'Atalhos da linha de comando (set -o emacs)'
date: '2008-11-25T19:45:31-05:00'
tags:
    - shell
categories:
    - Linux
description: "Teclas de Atalho do BASH CTRL + P: equivale a seta para cima"
---

Teclas de Atalho do BASH

\* Histórico:

CTRL + P: equivale a seta para cima  
CTRL + N: equivale a seta para baixo  
CTRL + R: Busca por uma linha de forma descendente  
CTRL + S: Busca por uma linha de forma ascendente  
CTRL + J: Finaliza busca  
CTRL + G: Aborta a busca e retorna a linha original  
ALT + CTRL + Y: Mostra argumentos do último comando  
ALT + .: Mostra o último argumento do último comando  
ALT + \_: Mostra o último argumento do último comando  
ALT + &gt;: Busca pelos últimos argumentos  
ALT + &lt; + &gt;: “Cola o último argumento buscado e inicia nova busca  
!$: imprime na tela a última palavra do comando anterior  
!!: equivale ao CTRL + P +

\* Movendo o cursor:

CTRL + B: um caracter para esquerda  
CTRL + F: um caracter para direita  
ALT + B: uma palavra para esquerda  
ALT + B: uma palavra para direita  
CTRL + A: início da linha  
CTRL + E: fim da linha  
CTRL + X + X: se estiver no inicio vai para o fim e vice versa

\* Apagando Caracteres

CTRL + D: equivale a tecla DEL  
CTRL + U: todos a esquerda do cursor  
CTRL + K: todos a direita do cursor  
ALT + D: a primeira palavra a direita do cursor  
CTRL + W: a primeira palavra a esquerda do cursor  
CTRL + Y: cola a última palavra apagada  
ALT + Y: cola a penúltima palavra apagada

\* Completando linha:

ALT + ?: Equivale ao TAB  
ALT + \*: Equivale ao TAB porém escreve as opções na tela.  
ALT + /: Equivale pobremente ao TAB

\* Outras funções do TAB

: Completa nomes  
/: Mostra a estrutura de diretório  
\*: Mostra os sub-diretórios  
~: Mostra os usuários cadastrados em /etc/passwd  
$: Mostra as variáveis do sistema  
@: Mostra as entradas em /etc/hosts

\* Outros

CTRL + \_: Desfaz o último comando  
CTRL + X: Desfaz o último comando  
CTRL + U: Desfaz o último comando  
ALT + R: Desfaz todos os comandos  
CTRL + L: Limpa a tela  
CTRL + I: Limpa a tela imprimindo o último comando no topo  
CTRL + T: Troca a posição de 2 caracteres anteriores ao cursor  
ALT + T: Troca a posição das 2 palavras anteriores

\* Em ordem alfabética

Ctrl+A Move o cursor para o início da linha Home  
Ctrl+B Move o cursor uma posição à esquerda &lt;-  
Ctrl+C Envia sinal EOF() para o sistema  
Ctrl+D Apaga um caractere à direita Delete  
Ctrl+E Move o cursor para o fim da linha End  
Ctrl+F Move o cursor uma posição à direita -&gt;  
Ctrl+H Apaga um caractere à esquerda Backspace  
Ctrl+I Completa arquivos e comandos TAB  
Ctrl+J Quebra a linha Enter  
Ctrl+K Recorta do cursor até o fim da linha  
Ctrl+L Limpa a tela (igual ao comando clear)  
Ctrl+N Próximo comando  
Ctrl+P Comando anterior  
Ctrl+Q Destrava a shell (veja Ctrl+S)  
Ctrl+R Procura no histórico de comandos  
Ctrl+S Trava a shell (veja Ctrl+Q)  
Ctrl+T Troca dois caracteres de lugar  
Ctrl+U Recorta a linha inteira  
Ctrl+V Insere caractere literal  
Ctrl+W Recorta a palavra à esquerda  
Ctrl+X Move o cursor para o início/fim da linha (2x) Home/End  
Ctrl+Y Cola o trecho recortado
