"""Mede fila e vazão de um servidor com API compatível com a da OpenAI.

Uso: python3 carga.py <url> <modelo> <requisições simultâneas>
Ex.: python3 carga.py http://localhost:11434 qwen3:0.6b 8

Só usa a biblioteca padrão. Se o servidor exigir chave, exporte API_KEY.
"""
import json
import os
import statistics
import sys
import threading
import time
import urllib.request

if len(sys.argv) != 4:
    sys.exit(__doc__)

URL, MODELO, N = sys.argv[1].rstrip("/"), sys.argv[2], int(sys.argv[3])
TOKENS = 100
resultados, erros = [], []
largada = threading.Barrier(N)


def requisicao(i):
    corpo = {
        "model": MODELO,
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": TOKENS,
        "messages": [{"role": "user", "content": f"Pedido {i}. Escreva um texto longo sobre a história do Linux."}],
    }
    cabecalhos = {"Content-Type": "application/json"}
    if os.environ.get("API_KEY"):
        cabecalhos["Authorization"] = "Bearer " + os.environ["API_KEY"]
    req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(corpo).encode(), cabecalhos)
    largada.wait()
    inicio, primeiro, tokens = time.time(), None, 0
    try:
        with urllib.request.urlopen(req, timeout=600) as resposta:
            for linha in resposta:
                if not linha.startswith(b"data: {"):
                    continue
                dado = json.loads(linha[6:])
                if dado.get("usage"):
                    tokens = dado["usage"]["completion_tokens"]
                for escolha in dado.get("choices", []):
                    delta = escolha.get("delta", {})
                    # modelos que "pensam" mandam o raciocínio em outro campo
                    if primeiro is None and any(delta.get(c) for c in ("content", "reasoning", "reasoning_content")):
                        primeiro = time.time()
        if primeiro is None:
            raise RuntimeError("resposta sem texto")
        resultados.append((primeiro - inicio, tokens))
    except Exception as erro:
        erros.append(str(erro))


threads = [threading.Thread(target=requisicao, args=(i,)) for i in range(N)]
inicio = time.time()
for t in threads:
    t.start()
for t in threads:
    t.join()
total = time.time() - inicio

if erros:
    print(f"{len(erros)} de {N} requisições falharam. Primeiro erro: {erros[0]}")
if not resultados:
    sys.exit(1)
esperas = [r[0] for r in resultados]
print(f"requisições:              {len(resultados)}")
print(f"tempo total:              {total:.1f} s")
print(f"tokens por segundo:       {sum(r[1] for r in resultados) / total:.1f}")
print(f"primeiro token, mediana:  {statistics.median(esperas):.1f} s")
print(f"primeiro token, pior:     {max(esperas):.1f} s")
sys.exit(1 if erros else 0)
