import logging
import os
import time

import requests

TEMPO_LIMITE = float(os.getenv("TEMPO_LIMITE", "5"))
TENTATIVAS = int(os.getenv("TENTATIVAS", "3"))
ESPERA_ENTRE_TENTATIVAS = float(os.getenv("ESPERA_ENTRE_TENTATIVAS", "0.5"))

log = logging.getLogger("consultas")


class ServicoIndisponivel(Exception):
    def __init__(self, mensagem):
        super().__init__(mensagem)
        self.mensagem = mensagem


class RespostaRecusada(Exception):
    def __init__(self, mensagem, status):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def mensagem_de_erro(resposta):
    try:
        return resposta.json().get("erro") or resposta.text
    except ValueError:
        return resposta.text or f"HTTP {resposta.status_code}"


def requisitar(servico, metodo, url, corpo=None, tentativas=TENTATIVAS):
    motivo = ""
    for tentativa in range(1, tentativas + 1):
        try:
            log.info("Integração -> %s %s (tentativa %s/%s)", metodo, url, tentativa, tentativas)
            resposta = requests.request(metodo, url, json=corpo, timeout=TEMPO_LIMITE)
        except requests.Timeout:
            motivo = f"o serviço de {servico} não respondeu em {TEMPO_LIMITE:.0f}s"
        except requests.ConnectionError:
            motivo = f"não foi possível conectar ao serviço de {servico} em {url}"
        else:
            if resposta.status_code < 500:
                return resposta
            motivo = f"o serviço de {servico} respondeu com erro HTTP {resposta.status_code}"

        log.warning("Integração com %s falhou: %s", servico, motivo)
        if tentativa < tentativas:
            time.sleep(ESPERA_ENTRE_TENTATIVAS * tentativa)

    raise ServicoIndisponivel(f"Serviço de {servico} indisponível: {motivo}. Tente novamente em instantes.")
