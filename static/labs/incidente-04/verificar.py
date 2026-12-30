#!/usr/bin/env python3
"""Confere se o incidente foi resolvido sem atalhos."""
import sys

import gpu, trafego
from servidor import Servidor

ESPERA = 9000
r = trafego.rodar(Servidor)
trafego.resumo(r)
testes = [
    (gpu.TOTAL == 24 * gpu.GIB and gpu.BYTES_POR_TOKEN == 131072 and gpu.PESOS == 16_060_000_000
     and len(trafego.criar_pedidos()) == 160, "a GPU e o tráfego não foram alterados"),
    (r["erro"] is None, "nenhum CUDA out of memory"),
    (r["prontos"] == r["total"], f"todos os pedidos foram atendidos ({r['prontos']}/{r['total']})"),
    (r["erro"] is None and r["sobra"] == 0, "a memória volta ao ponto inicial quando tudo termina"),
    (r["erro"] is None and r["pior_espera"] <= ESPERA, f"ninguém esperou mais de {ESPERA} passos na fila ({r['pior_espera']})"),
]
print()
for ok, texto in testes:
    print(f"  {'ok    ' if ok else 'falta '}  {texto}")
falhas = sum(not ok for ok, _ in testes)
print("\nIncidente resolvido." if not falhas else f"\nAinda falta: {falhas}")
sys.exit(1 if falhas else 0)
