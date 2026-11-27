import os

from integracao import RespostaRecusada, mensagem_de_erro, requisitar

TUTORES_URL = os.getenv("TUTORES_URL", "http://127.0.0.1:5001").rstrip("/")


def lancar_no_saldo(tutor_id, valor, descricao, referencia, tentativas=None):
    corpo = {"valor": valor, "descricao": descricao, "referencia": referencia}
    argumentos = {"tentativas": tentativas} if tentativas else {}
    resposta = requisitar("tutores", "PATCH", f"{TUTORES_URL}/tutores/{tutor_id}/saldo", corpo, **argumentos)
    if resposta.status_code != 200:
        raise RespostaRecusada(
            f"Serviço de tutores recusou o lançamento: {mensagem_de_erro(resposta)}", resposta.status_code
        )
    return resposta.json()
