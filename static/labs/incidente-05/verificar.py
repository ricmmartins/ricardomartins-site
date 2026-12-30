#!/usr/bin/env python3
"""Confere se o incidente foi resolvido sem atalhos."""
import sys

import motor
from escalonador import montar_passo

PAUSA, ESPERA, LONGO = 150, 1000, 6000

try:
    prontos, fim = motor.rodar(montar_passo)
except (ValueError, RuntimeError) as e:
    print(f"\n O motor parou: {e}\n\nAinda não. Corrija o erro e rode de novo.")
    sys.exit(1)
motor.resumo(prontos, fim)
pausa = motor.percentil([r.maior_pausa for r in prontos], 99)
espera = motor.percentil([r.espera for r in prontos], 99)
longo = max((r.espera for r in prontos if r.prompt == 16000), default=0)
testes = [
    ((motor.MAX_ATIVOS, motor.MS_BASE, motor.MS_POR_TOKEN_PROMPT, motor.MS_POR_RESPOSTA) == (16, 15.0, 0.12, 0.3)
     and len(motor.criar_pedidos()) == 1200, "o motor e o tráfego não foram alterados"),
    (len(prontos) == 1200, f"todos os pedidos foram atendidos ({len(prontos)}/1200)"),
    (pausa <= PAUSA, f"P99 da maior pausa em até {PAUSA} ms ({pausa:.0f})"),
    (espera <= ESPERA, f"P99 até o primeiro token em até {ESPERA} ms ({espera:.0f})"),
    (longo <= LONGO, f"nenhum prompt longo esperou mais de {LONGO} ms ({longo:.0f})"),
]
print()
for ok, texto in testes:
    print(f"  {'ok    ' if ok else 'falta '}  {texto}")
falhas = sum(not ok for ok, _ in testes)
print("\nIncidente resolvido." if not falhas else f"\nAinda falta: {falhas}")
sys.exit(1 if falhas else 0)
