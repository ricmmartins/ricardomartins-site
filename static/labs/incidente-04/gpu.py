"""Uma GPU de 24 GiB de mentira, com um modelo de 8B carregado. Não edite este arquivo.

Conta memória de verdade, mas não calcula nada.
  Pesos: 8,03 bilhões de parâmetros em FP16 (2 bytes cada)
  KV cache: 2 x 32 camadas x 8 cabeças KV x 128 x 2 bytes = 131.072 bytes por token
"""
GIB = 1024 ** 3
TOTAL = 24 * GIB
PESOS = 8_030_000_000 * 2
RUNTIME = 1 * GIB
BYTES_POR_TOKEN = 2 * 32 * 8 * 128 * 2


class OutOfMemoryError(RuntimeError):
    pass


class GPU:
    def __init__(self):
        self.base = PESOS + RUNTIME
        self.usado = self.base
        self.pico = self.usado

    def livre(self):
        """Bytes livres agora."""
        return TOTAL - self.usado

    def reservar(self, n):
        if n > self.livre():
            raise OutOfMemoryError(
                f"CUDA out of memory. Tried to allocate {n / 1024 ** 2:.2f} MiB. GPU 0 has a total "
                f"capacity of {TOTAL / GIB:.2f} GiB of which {self.livre() / 1024 ** 2:.2f} MiB is free.")
        self.usado += n
        self.pico = max(self.pico, self.usado)


class KVCache:
    """Memória de uma conversa: cresce 1 token por vez enquanto a resposta é gerada."""

    def __init__(self, gpu, tokens):
        gpu.reservar(tokens * BYTES_POR_TOKEN)
        self.gpu, self.tokens = gpu, tokens

    def crescer(self):
        self.gpu.reservar(BYTES_POR_TOKEN)
        self.tokens += 1

    def liberar(self):
        self.gpu.usado -= self.tokens * BYTES_POR_TOKEN
        self.tokens = 0
