#!/usr/bin/env python3
"""A aplicação que está recebendo 429. É aqui que você mexe.

Duas cargas usam o mesmo deployment:
  - chat: 1 pergunta de usuário por segundo, durante 30 segundos
  - lote: 60 documentos para resumir, sem ninguém esperando
"""
import threading, time

from cliente import Cliente, RateLimitError

PERGUNTAS = 30
DOCUMENTOS = 60


def criar_cliente(base_url):
    return Cliente(base_url)


def chamar(cliente, texto, origem, ident):
    """Devolve True se conseguiu resposta."""
    for tentativa in range(5):
        try:
            cliente.perguntar(texto, origem=origem, ident=ident)
            return True
        except RateLimitError:
            continue
    return False


def rodar_lote(cliente, resultados):
    """Resume todos os documentos."""
    threads = []
    for n in range(DOCUMENTOS):
        t = threading.Thread(target=lambda n=n: resultados.__setitem__(
            n, chamar(cliente, f"Resuma o documento {n}", "lote", n)))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()


# Daqui para baixo não precisa mudar: é o tráfego dos usuários.
def rodar_chat(cliente, resultados, esperas):
    def uma(n):
        inicio = time.monotonic()
        resultados[n] = chamar(cliente, f"Pergunta {n}", "chat", n)
        esperas[n] = time.monotonic() - inicio

    threads = []
    for n in range(PERGUNTAS):
        t = threading.Thread(target=uma, args=(n,))
        t.start()
        threads.append(t)
        time.sleep(1)
    for t in threads:
        t.join()


def rodar(base_url):
    cliente = criar_cliente(base_url)
    chat, esperas, lote = [False] * PERGUNTAS, [0.0] * PERGUNTAS, [False] * DOCUMENTOS
    t1 = threading.Thread(target=rodar_chat, args=(cliente, chat, esperas))
    t1.start()
    time.sleep(3)
    t2 = threading.Thread(target=rodar_lote, args=(cliente, lote))
    t2.start()
    t1.join()
    t2.join()
    return chat, esperas, lote


if __name__ == "__main__":
    import servidor
    s, estado = servidor.criar()
    print("Rodando por cerca de 30 segundos...")
    chat, esperas, lote = rodar(f"http://127.0.0.1:{s.server_port}")
    servidor.resumo(estado, chat, lote)
    print(f" Pior espera no chat:    {max(esperas):.1f} s")
