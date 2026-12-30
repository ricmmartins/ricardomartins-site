"""Um motor de inferência de mentira. Não edite este arquivo.

O motor trabalha em passos. Em cada passo ele:
  1. processa os tokens de prompt que o escalonador mandou (prefill);
  2. gera 1 token para cada pedido cujo prompt já foi todo processado (decode).
Quem está no mesmo passo espera o passo inteiro acabar.
"""
import random
from collections import deque

MAX_ATIVOS = 16
MS_BASE = 15.0            # custo fixo de um passo
MS_POR_TOKEN_PROMPT = 0.12
MS_POR_RESPOSTA = 0.3


class Pedido:
    def __init__(self, ident, chegada, prompt, saida):
        self.id, self.chegada, self.prompt, self.saida = ident, chegada, prompt, saida
        self.falta_prompt = prompt   # tokens do prompt ainda não processados
        self.gerados = 0
        self.primeiro = self.ultimo = None
        self.maior_pausa = 0.0

    @property
    def espera(self):
        """Milissegundos até o primeiro token (TTFT)."""
        return self.primeiro - self.chegada


def criar_pedidos():
    r = random.Random(7)
    p, t = [], 0.0
    for i in range(1200):
        t += r.expovariate(1 / 330)
        longo = i % 150 == 75
        p.append(Pedido(i, t, 16000 if longo else r.randint(100, 800),
                        600 if i % 25 == 10 else r.randint(20, 150)))
    return p


def rodar(montar_passo):
    chegando = deque(criar_pedidos())
    fila, ativos, prontos, agora = deque(), [], [], 0.0
    parado = 0
    while chegando or fila or ativos:
        if not fila and not ativos:
            agora = max(agora, chegando[0].chegada)
        while chegando and chegando[0].chegada <= agora:
            fila.append(chegando.popleft())

        trabalho = montar_passo(tuple(fila), tuple(ativos))
        prefill = 0
        for req, tokens in trabalho:
            if req not in ativos:
                if req not in fila:
                    raise ValueError(f"pedido {req.id} não está na fila nem ativo")
                fila.remove(req)
                ativos.append(req)
            if not 0 < tokens <= req.falta_prompt:
                raise ValueError(f"pedido {req.id}: {tokens} tokens, mas faltam {req.falta_prompt}")
            req.falta_prompt -= tokens
            prefill += tokens
        if len(ativos) > MAX_ATIVOS:
            raise ValueError(f"{len(ativos)} pedidos ativos. O máximo é {MAX_ATIVOS}")

        gerando = [r for r in ativos if r.falta_prompt == 0]
        parado = 0 if gerando or prefill else parado + 1
        if parado > 100:
            raise RuntimeError("o motor está parado: há pedidos esperando e nenhum trabalho no passo")
        agora += MS_BASE + prefill * MS_POR_TOKEN_PROMPT + len(gerando) * MS_POR_RESPOSTA
        for r in gerando:
            if r.primeiro is None:
                r.primeiro = agora
            else:
                r.maior_pausa = max(r.maior_pausa, agora - r.ultimo)
            r.ultimo = agora
            r.gerados += 1
            if r.gerados == r.saida:
                ativos.remove(r)
                prontos.append(r)
    return prontos, agora


def percentil(valores, p):
    v = sorted(valores)
    return v[min(len(v) - 1, int(len(v) * p / 100))]


def resumo(prontos, fim):
    print(f"\n {'':<34}{'média':>8}{'P50':>8}{'P99':>8}")
    for nome, v in (("até o primeiro token (ms)", [r.espera for r in prontos]),
                    ("maior pausa na resposta (ms)", [r.maior_pausa for r in prontos])):
        print(f" {nome:<34}{sum(v) / len(v):>8.0f}{percentil(v, 50):>8.0f}{percentil(v, 99):>8.0f}")
    print(f"\n Pedidos atendidos: {len(prontos)}   Tempo total: {fim / 1000:.0f} s")
