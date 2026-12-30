"""Cliente HTTP que imita o SDK da OpenAI. Não edite este arquivo.

Como no SDK oficial, uma resposta 429 é repetida sozinha até `max_retries`
vezes (padrão: 2), esperando o tempo pedido em `retry-after-ms`.
"""
import json, time, urllib.error, urllib.request


class RateLimitError(Exception):
    def __init__(self, retry_after_ms):
        super().__init__("429 Too Many Requests")
        self.retry_after_ms = retry_after_ms


class Cliente:
    def __init__(self, base_url, max_retries=2):
        self.base_url, self.max_retries = base_url, max_retries

    def perguntar(self, texto, *, origem, ident):
        for tentativa in range(self.max_retries + 1):
            req = urllib.request.Request(
                self.base_url + "/chat/completions",
                data=json.dumps({"id": ident, "messages": [{"role": "user", "content": texto}]}).encode(),
                headers={"content-type": "application/json", "x-origem": origem},
            )
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.load(r)["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    raise
                espera = int(e.headers.get("retry-after-ms", "1000"))
                if tentativa == self.max_retries:
                    raise RateLimitError(espera) from None
                time.sleep(espera / 1000)
