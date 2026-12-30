#!/usr/bin/env python3
"""O servidor que cai com CUDA out of memory. É aqui que você mexe.

gpu.livre() devolve os bytes livres agora.
BYTES_POR_TOKEN é quanto cada token ocupa no KV cache.
"""
from gpu import BYTES_POR_TOKEN, KVCache


class Servidor:
    def __init__(self, gpu):
        self.gpu = gpu
        self.ativos = {}
        self.caches = {}

    def pode_entrar(self, req):
        """O próximo pedido da fila pode começar agora?"""
        return len(self.ativos) < 10

    def entrar(self, req):
        self.caches[req.id] = KVCache(self.gpu, req.prompt)
        self.ativos[req.id] = req

    def gerar_token(self, req):
        self.caches[req.id].crescer()

    def terminar(self, req):
        del self.ativos[req.id]


if __name__ == "__main__":
    import trafego
    trafego.resumo(trafego.rodar(Servidor))
