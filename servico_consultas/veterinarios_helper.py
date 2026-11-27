import os

from integracao import RespostaRecusada, mensagem_de_erro, requisitar

VETERINARIOS_URL = os.getenv("VETERINARIOS_URL", "http://127.0.0.1:5003").rstrip("/")


def buscar_veterinario(veterinario_id):
    resposta = requisitar("veterinários", "GET", f"{VETERINARIOS_URL}/veterinarios/{veterinario_id}")
    if resposta.status_code == 404:
        return None
    if resposta.status_code != 200:
        raise RespostaRecusada(
            f"Serviço de veterinários recusou a consulta: {mensagem_de_erro(resposta)}", resposta.status_code
        )
    return resposta.json()
