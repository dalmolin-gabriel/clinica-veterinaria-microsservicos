import os

from integracao import RespostaRecusada, mensagem_de_erro, requisitar

PETS_URL = os.getenv("PETS_URL", "http://127.0.0.1:5002").rstrip("/")


def buscar_pet(pet_id, incluir_tutor=False):
    sufixo = "" if incluir_tutor else "?incluir_tutor=false"
    resposta = requisitar("pets", "GET", f"{PETS_URL}/pets/{pet_id}{sufixo}")
    if resposta.status_code == 404:
        return None
    if resposta.status_code != 200:
        raise RespostaRecusada(f"Serviço de pets recusou a consulta: {mensagem_de_erro(resposta)}", resposta.status_code)
    return resposta.json()
