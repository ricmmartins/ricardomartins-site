---
slug: "desvendando-azure-reservations-e-savings-plans"
translationKey: "maximizing-cost-efficiency-in-azure-navigating-azure-reservations-and-savings-plans"
aliases:
  - "/2024/05/15/desvendando-azure-reservations-e-savings-plans/"
  - "/posts/desvendando-azure-reservations-e-savings-plans/"
title: "Azure Reservations ou Savings Plans: a conta que decide"
description: "Quando a reserva ganha do savings plan no Azure, em que mês ela se paga, o que acontece com a hora não usada e o que muda nas trocas em fevereiro de 2027."
date: 2024-05-15T10:00:00-00:00
lastmod: 2026-12-30T11:00:00-05:00
categories:
  - Azure
tags:
  - azure
  - economia
  - custos
  - finops
---

Os dois mecanismos dão desconto em troca de compromisso de um ou três anos. A diferença está no que você promete:

- Na **reserva**, você promete usar um recurso: tal família de VM, em tal região, tantas unidades.
- No **savings plan**, você promete gastar um valor por hora em compute, em qualquer família e região.

Quem promete mais ganha mais desconto. Este post mostra quanto, em que ponto o compromisso se paga e como sair dele se der errado.

*Reescrito em dezembro de 2026, com preços e regras atuais.*

> **Prazo próximo:** a partir de **1º de fevereiro de 2027**, reserva nova de serviço coberto por savings plan (VM, App Service, SQL Database e outros) não pode mais ser trocada. As compradas antes dessa data mantêm direito a uma última troca. Se o seu plano era "compro agora e troco de família depois", leia a seção sobre saída antes de comprar.

## Os números de uma VM de verdade

Uma `Standard_D4s_v5` Linux em East US, com preços públicos de dezembro de 2026:

| Modalidade | Custo efetivo por hora | Desconto | Compromisso total |
|------------|------------------------|----------|-------------------|
| Pay-as-you-go | $0,1920 | - | nenhum |
| Savings plan 1 ano | $0,1317 | 31% | $1.153 |
| Reserva 1 ano | $0,1185 | 38% | $1.038 |
| Savings plan 3 anos | $0,0884 | 54% | $2.322 |
| Reserva 3 anos | $0,0758 | 61% | $1.993 |

Os "até 72%" da reserva e "até 65%" do savings plan que aparecem na página da Microsoft são o teto. O desconto muda por SKU, região e prazo. Consulte o seu caso na [API de preços do Azure](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices), que é pública e não pede login.

## Em que ponto a reserva se paga

A VM do exemplo custa cerca de $140 por mês em pay-as-you-go. A reserva de um ano custa $1.038, e a de três anos, $1.993. Dividindo:

```
Reserva de 1 ano:  1.038 / 140 =  7,4 meses
Reserva de 3 anos: 1.993 / 140 = 14,2 meses
```

Se a VM for desligada antes do sétimo mês, o pay-as-you-go teria saído mais barato que a reserva de um ano. A de três anos precisa de pouco mais de 14 meses de uso. Tudo que vier depois é economia.

A mesma conta em horas por dia: a reserva de um ano só compensa se a VM ficar ligada mais de **62% do tempo**. Um ambiente de dev que roda 10 horas por dia, em dias úteis, fica ligado 30% do tempo. Pra ele, desligar fora do horário economiza mais que qualquer reserva.

## Quando o savings plan ganha

Olhando só a tabela, a reserva é sempre melhor. Só que ela depende de você continuar usando exatamente o que reservou.

Na de três anos, o custo da reserva é 86% do custo do savings plan. Se a reserva ficar sem VM compatível em mais de **14% das horas**, o savings plan com uso cheio sai mais barato. Na de um ano, essa margem é de 10%.

Então a pergunta é: nos próximos três anos, qual a chance de esse time migrar de Dsv5 para outra família, mudar de região ou passar para containers? Se a resposta for "alta", 14% de folga é pouco.

A reserva tem uma folga embutida, a **flexibilidade de tamanho**. Uma reserva de `D4s_v5` cobre duas `D2s_v5` ou metade de uma `D8s_v5`, porque estão no mesmo grupo. Ela não cobre uma `D4s_v6` nem uma `E4s_v5`.

## O que acontece com a hora que você não usa

Nos dois casos, ela some. O benefício é calculado hora a hora e não acumula.

Um exemplo com savings plan. Você roda dez `D4s_v5` e compra um compromisso de três anos de $0,884 por hora, que é o valor exato das dez:

| Hora | VMs ligadas | Coberto pelo plano | Resultado |
|------|-------------|--------------------|-----------|
| 14h | 10 | $0,884 | Uso cheio |
| 20h | 12 | $0,884 | As duas extras vão a pay-as-you-go: $0,384 |
| 3h | 4 | $0,353 | $0,530 perdidos |

As duas VMs extras das 20h não aproveitam a sobra das 3h. Por isso o compromisso deve ser dimensionado pelo **piso** de uso, e não pela média. Pela média, você perde à noite e paga preço cheio de dia.

## Em que ordem o Azure aplica os descontos

1. Primeiro a reserva, porque é mais restrita.
2. Depois o savings plan, começando pelo uso que tem o maior percentual de desconto.
3. O que sobrar vai a pay-as-you-go.

Isso permite combinar os dois sem desperdício: reserva para a base que não muda, savings plan para a camada que muda de família ou de região, pay-as-you-go para o pico.

## O que nenhum dos dois faz

- **Não garante capacidade.** São descontos na fatura. Pra garantir que a VM vai subir, existe [On-demand Capacity Reservation](https://learn.microsoft.com/azure/virtual-machines/capacity-reservation-overview), que é outro produto e pode ser combinado com a reserva.
- **A reserva de VM não cobre licença Windows, disco nem rede.** Licença se resolve com Azure Hybrid Benefit.
- **Nem todo SKU tem savings plan.** Na API de preços, a `ND96isr_H100_v5` em East US tem reserva, mas não tem preço de savings plan. Confira antes de contar com ele pra GPU.
- **Nem toda assinatura tem savings plan.** Ele vale para Enterprise Agreement, Microsoft Customer Agreement e Microsoft Partner Agreement.

Os savings plans também deixaram de ser só de compute. Existe um para bancos de dados, com desconto de até 35%, comprado separadamente.

## Como sair

| | Reserva | Savings plan |
|---|---------|--------------|
| Cancelar | Sim, com reembolso proporcional, até US$ 50 mil de compromisso cancelado em 12 meses | Não |
| Trocar por outra | Sim para as compradas até 31/01/2027, uma última vez. Depois disso, não, se o serviço tiver savings plan | Não |
| Converter | Pode virar savings plan (*trade-in*) | Não vira reserva |

Três detalhes:

- Os US$ 50 mil contam o compromisso **que falta**, não o que você já pagou. Uma reserva de $3.000 por mês por três anos só pode ser cancelada depois de $58 mil gastos.
- A Microsoft hoje não cobra multa por cancelamento, mas a documentação avisa que pode passar a cobrar 12%.
- No trade-in, o compromisso do savings plan novo tem que ser igual ou maior que o que restava na reserva.

A regra de 2027 muda a escolha do prazo. Com a troca garantida, uma reserva de três anos era pouco arriscada. Sem ela, sobram o cancelamento, com teto, e o trade-in para savings plan, que é um caminho sem volta.

## Uma ordem que funciona

1. **Dimensione antes de comprar.** Reservar VM superdimensionada é travar o desperdício por três anos.
2. **Desligue o que não precisa rodar 24 horas.** Isso tira do cálculo o uso que nunca chegaria aos 62%.
3. **Olhe 30 a 60 dias de uso por hora e ache o piso.** O Azure Advisor faz a simulação: `az advisor recommendation list --category Cost`.
4. **Reserve o que não vai mudar.** Banco de dados, controladores de domínio, nós de sistema do AKS.
5. **Cubra parte do resto com savings plan.** Comece abaixo da recomendação e complete depois. Dá pra comprar outro plano, mas não dá pra reduzir o primeiro.
6. **Espere sete dias entre uma compra e outra**, pra que as recomendações já considerem a anterior.
7. **Crie um alerta de utilização.** Reserva abaixo de 100% por semanas é dinheiro perdido que ninguém vê na fatura.

Se for GPU, a conta muda bastante, porque a hora ociosa custa muito mais. Fiz essa análise em [Cost engineering para IA](/cost-engineering-para-ai-quando-gpu-idle-custa-mais-que-seu-carro/).

## Leitura complementar

- [Trocas e reembolsos de reservas](https://learn.microsoft.com/azure/cost-management-billing/reservations/exchange-and-refund-azure-reservations)
- [Como o desconto do savings plan é aplicado](https://learn.microsoft.com/azure/cost-management-billing/savings-plan/discount-application)
- [Escolher entre savings plan e reserva](https://learn.microsoft.com/azure/cost-management-billing/savings-plan/decide-between-savings-plan-reservation)
- [Flexibilidade de tamanho de instância](https://learn.microsoft.com/azure/cost-management-billing/reservations/instance-size-flexibility)
