import logging
import os
import time

import requests

TUTORES_URL = os.getenv("TUTORES_URL", "http://127.0.0.1:5001").rstrip("/")
TEMPO_LIMITE = float(os.getenv("TEMPO_LIMITE", "5"))
TENTATIVAS = int(os.getenv("TENTATIVAS", "3"))
ESPERA_ENTRE_TENTATIVAS = float(os.getenv("ESPERA_ENTRE_TENTATIVAS", "0.5"))

log = logging.getLogger("pets")


class ServicoIndisponivel(Exception):
    def __init__(self, mensagem):
        super().__init__(mensagem)
        self.mensagem = mensagem


def buscar_tutor(tutor_id):
    url = f"{TUTORES_URL}/tutores/{tutor_id}"

    for tentativa in range(1, TENTATIVAS + 1):
        try:
            log.info("Integração -> GET %s (tentativa %s/%s)", url, tentativa, TENTATIVAS)
            resposta = requests.get(url, timeout=TEMPO_LIMITE)
        except requests.Timeout:
            motivo = f"o serviço de tutores não respondeu em {TEMPO_LIMITE:.0f}s"
        except requests.ConnectionError:
            motivo = f"não foi possível conectar ao serviço de tutores em {TUTORES_URL}"
        else:
            if resposta.status_code == 200:
                return resposta.json()
            if resposta.status_code == 404:
                return None
            if resposta.status_code < 500:
                raise ServicoIndisponivel(f"Serviço de tutores recusou a consulta (HTTP {resposta.status_code})")
            motivo = f"o serviço de tutores respondeu com erro HTTP {resposta.status_code}"

        log.warning("Integração com tutores falhou: %s", motivo)
        if tentativa < TENTATIVAS:
            time.sleep(ESPERA_ENTRE_TENTATIVAS * tentativa)

    raise ServicoIndisponivel(f"Serviço de tutores indisponível: {motivo}. Tente novamente em instantes.")
