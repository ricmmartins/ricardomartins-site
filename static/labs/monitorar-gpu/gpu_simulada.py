#!/usr/bin/env python3
"""Simula o dcgm-exporter: publica métricas de 4 GPUs que não existem.

Os nomes e as unidades são os do dcgm-exporter 4.9 ou mais novo.
  GPU 0: treino trabalhando
  GPU 1: servidor de LLM, com uso variando
  GPU 2: reservada por um notebook parado
  GPU 3: livre
"""
import math, time
from http.server import BaseHTTPRequestHandler, HTTPServer

GIB = 1024 ** 3
INICIO = time.time()


def gpus():
    t = time.time() - INICIO
    onda = (math.sin(t / 20) + 1) / 2
    return [
        # pod, uso (0 a 1), memória usada, temperatura, watts
        ("treino-7b", 0.94 + 0.04 * onda, 21.5 * GIB, 74 + 3 * onda, 145 + 4 * onda),
        ("llm-api", 0.25 + 0.55 * onda, 19.2 * GIB, 55 + 12 * onda, 70 + 60 * onda),
        ("notebook-ana", 0.0, 6.1 * GIB, 33, 27),
        ("", 0.0, 0.0, 30, 16),
    ]


def pagina():
    metricas = [
        ("DCGM_FI_DEV_GPU_UTIL_RATIO", "GPU utilization as a ratio.", lambda g: g[1]),
        ("DCGM_FI_DEV_FB_USED_BYTES", "Used framebuffer memory in bytes.", lambda g: g[2]),
        ("DCGM_FI_DEV_FB_CAPACITY_BYTES", "Total framebuffer capacity in bytes.", lambda g: 24 * GIB),
        ("DCGM_FI_DEV_GPU_TEMP_CELSIUS", "GPU temperature (in C).", lambda g: g[3]),
        ("DCGM_FI_DEV_BOARD_POWER_WATTS", "Power draw (in W).", lambda g: g[4]),
        ("DCGM_FI_DEV_XID_ERROR", "Value of the last XID error encountered.", lambda g: 0),
    ]
    linhas = []
    for nome, ajuda, valor in metricas:
        linhas += [f"# HELP {nome} {ajuda}", f"# TYPE {nome} gauge"]
        for i, g in enumerate(gpus()):
            ns = "ml" if g[0] else ""
            linhas.append(f'{nome}{{gpu="{i}",hostname="gpu-01",modelName="NVIDIA A10",'
                          f'namespace="{ns}",pod="{g[0]}"}} {valor(g):.4f}')
    return "\n".join(linhas) + "\n"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        corpo = pagina().encode()
        self.send_response(200)
        self.send_header("content-type", "text/plain; version=0.0.4")
        self.send_header("content-length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 9400), H).serve_forever()
