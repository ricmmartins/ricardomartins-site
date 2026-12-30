#!/usr/bin/env python3
"""API simulada que limita requisições como um deployment do Azure OpenAI.

Não edite este arquivo: o limite faz parte do problema.
Simplificação: 300 RPM avaliados em janelas de 1 segundo, ou seja, 5 por segundo.
Requisição recusada também conta.
"""
import json, threading, time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RPM = 300
POR_SEGUNDO = RPM // 60
# Entre 14 s e 18 s o serviço reduz o limite, como pode acontecer em horário de pico.
APERTO = (14, 18, 2)


class Estado:
    def __init__(self):
        self.trava = threading.Lock()
        self.inicio = time.monotonic()
        self.janela, self.contagem = -1, 0
        self.registros = []
        self.recusar_tudo = False

    def limite(self, t):
        if self.recusar_tudo:
            return 0
        return APERTO[2] if APERTO[0] <= t < APERTO[1] else POR_SEGUNDO

    def entrar(self, origem, ident):
        with self.trava:
            t = time.monotonic() - self.inicio
            if int(t) != self.janela:
                self.janela, self.contagem = int(t), 0
            self.contagem += 1
            lim = self.limite(t)
            ok = self.contagem <= lim
            self.registros.append((t, origem, ident, ok))
            return ok, lim, max(0, lim - self.contagem), int((1 - t % 1) * 1000) + 1


def criar(porta=0):
    estado = Estado()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            corpo = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
            ok, lim, resta, espera = estado.entrar(self.headers.get("x-origem", "?"), corpo.get("id", "?"))
            if ok:
                time.sleep(0.05)
                status, r = 200, {"choices": [{"message": {"role": "assistant", "content": "ok"}}]}
            else:
                status, r = 429, {"error": {"code": "429", "message": "Rate limit is exceeded. Try again later."}}
            dados = json.dumps(r).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(dados)))
            self.send_header("x-ratelimit-limit-requests", str(lim * 60))
            self.send_header("x-ratelimit-remaining-requests", str(resta))
            if not ok:
                self.send_header("retry-after-ms", str(espera))
            self.end_headers()
            self.wfile.write(dados)

    class S(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 256

    s = S(("127.0.0.1", porta), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, estado


def resumo(estado, chat, lote):
    por_seg = defaultdict(lambda: [0, 0])
    for t, _, _, ok in estado.registros:
        por_seg[int(t)][0 if ok else 1] += 1
    print("\n seg   aceitas  429")
    for s in sorted(por_seg):
        a, r = por_seg[s]
        print(f" {s:>3}   {a:>5}   {r:>5}  {'#' * min(60, r)}")
    distintos = {(o, i) for _, o, i, _ in estado.registros}
    total = len(estado.registros)
    print(f"\n Pedidos da aplicação:   {len(distintos)}")
    print(f" Requisições enviadas:   {total}")
    print(f" Respostas 429:          {sum(not r[3] for r in estado.registros)}")
    print(f" Chat atendido:          {sum(chat)}/{len(chat)}")
    print(f" Lote atendido:          {sum(lote)}/{len(lote)}")
