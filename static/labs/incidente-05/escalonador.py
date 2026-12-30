#!/usr/bin/env python3
"""Decide o que o motor faz em cada passo. É aqui que você mexe.

Cada pedido tem: id, prompt, saida, falta_prompt (tokens ainda não processados).
"""
from motor import MAX_ATIVOS


def montar_passo(fila, ativos):
    """Devolve uma lista de (pedido, tokens de prompt para processar agora).

    fila:   pedidos esperando, do mais antigo para o mais novo
    ativos: pedidos que já entraram (processando prompt ou gerando resposta)
    """
    vagas = MAX_ATIVOS - len(ativos)
    return [(req, req.falta_prompt) for req in fila[:vagas]]


if __name__ == "__main__":
    import motor
    motor.resumo(*motor.rodar(montar_passo))
