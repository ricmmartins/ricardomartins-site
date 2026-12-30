"""Tráfego e relógio da simulação. Não edite este arquivo.

Um passo gera 1 token para cada pedido em andamento.
De manhã os prompts são curtos. À tarde chega gente colando documentos inteiros.
"""
import random
from collections import deque
from dataclasses import dataclass

from gpu import GPU, GIB, TOTAL, OutOfMemoryError


@dataclass(frozen=True)
class Pedido:
    id: int
    chegada: int
    prompt: int      # tokens do prompt
    max_saida: int   # limite de tokens da resposta


def criar_pedidos():
    r = random.Random(42)
    p, t = [], 0
    for i in range(160):
        tarde = i >= 80
        t += r.randint(10, 50) if not tarde else r.randint(60, 120)
        prompt = r.randint(8000, 14000) if tarde and r.random() < 0.6 else r.randint(300, 1500)
        p.append(Pedido(i, t, prompt, r.randint(200, 900) if not tarde else r.randint(500, 2000)))
    return p


def rodar(Servidor, limite=60000, mostrar=True):
    gpu = GPU()
    app = Servidor(gpu)
    chegando = deque(criar_pedidos())
    total = len(chegando)
    fila, andamento, prontos, passo, erro = deque(), {}, set(), 0, None
    espera = {}
    if mostrar:
        print("\n passo   na fila  gerando  prontos  memória")
    try:
        while len(prontos) < total and passo < limite:
            while chegando and chegando[0].chegada <= passo:
                fila.append(chegando.popleft())
            while fila and app.pode_entrar(fila[0]):
                req = fila.popleft()
                espera[req.id] = passo - req.chegada
                app.entrar(req)
                andamento[req.id] = [req, 0]
            for ident in list(andamento):
                item = andamento[ident]
                app.gerar_token(item[0])
                item[1] += 1
                if item[1] == item[0].max_saida:
                    app.terminar(item[0])
                    del andamento[ident]
                    prontos.add(ident)
            if mostrar and passo % 500 == 0:
                g = gpu.usado / GIB
                print(f" {passo:>5}   {len(fila):>7}  {len(andamento):>7}  {len(prontos):>7}  {g:4.1f} GiB {'#' * round(g)}")
            passo += 1
    except OutOfMemoryError as e:
        erro = str(e)
    return {"gpu": gpu, "prontos": len(prontos), "total": total, "passos": passo, "erro": erro,
            "pior_espera": max(espera.values(), default=0), "sobra": gpu.usado - gpu.base}


def resumo(r):
    if r["erro"]:
        print(f"\n torch.OutOfMemoryError: {r['erro']}")
        print(f" O servidor caiu no passo {r['passos']}.")
    print(f"\n Pedidos atendidos: {r['prontos']}/{r['total']}")
    print(f" Pico de memória:   {r['gpu'].pico / GIB:.1f} GiB de {TOTAL / GIB:.0f} GiB")
    print(f" Pior espera:       {r['pior_espera']} passos")
