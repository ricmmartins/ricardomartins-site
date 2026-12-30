#!/usr/bin/env python3
"""Confere se o incidente foi resolvido sem atalhos. Leva cerca de 45 segundos."""
import sys

import app, servidor

s, estado = servidor.criar()
print("Testando a sua versão do app.py...")
chat, esperas, lote = app.rodar(f"http://127.0.0.1:{s.server_port}")
servidor.resumo(estado, chat, lote)

aceitos = {(o, i) for _, o, i, ok in estado.registros if ok}
total = len(estado.registros)
n_chat = sum(("chat", i) in aceitos for i in range(30))
n_lote = sum(("lote", i) in aceitos for i in range(60))
fim_chat = max((t for t, o, _, _ in estado.registros if o == "chat"), default=0)

# Com o serviço fora do ar, quantas requisições saem de um único pedido?
s2, fora = servidor.criar()
fora.recusar_tudo = True
desistiu = app.chamar(app.criar_cliente(f"http://127.0.0.1:{s2.server_port}"), "teste", "chat", 0) is False
por_pedido = len(fora.registros)

testes = [
    (servidor.RPM == 300 and servidor.POR_SEGUNDO == 5 and servidor.APERTO == (14, 18, 2),
     "o limite do serviço não foi alterado"),
    (n_chat == 30, f"todas as 30 perguntas do chat foram respondidas ({n_chat})"),
    (n_lote == 60, f"todos os 60 documentos foram processados ({n_lote})"),
    (max(esperas) <= 5, f"nenhum usuário esperou mais de 5 s ({max(esperas):.1f} s)"),
    (total <= 150, f"no máximo 150 requisições para 90 pedidos ({total})"),
    (desistiu and 2 <= por_pedido <= 7,
     f"com o serviço fora do ar, um pedido gera de 2 a 7 requisições ({por_pedido})"),
    (fim_chat >= 28, "o tráfego do chat não foi reduzido"),
]
print()
for ok, texto in testes:
    print(f"  {'ok    ' if ok else 'falta '}  {texto}")
falhas = sum(not ok for ok, _ in testes)
print("\nIncidente resolvido." if not falhas else f"\nAinda falta: {falhas}")
sys.exit(1 if falhas else 0)
