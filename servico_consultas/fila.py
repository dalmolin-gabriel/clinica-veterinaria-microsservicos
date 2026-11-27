import logging
import os
import threading
import time

import regras

INTERVALO_SEGUNDOS = float(os.getenv("INTERVALO_FILA", "15"))

log = logging.getLogger("consultas")


def iniciar_processador(app):
    if os.getenv("PROCESSADOR_FILA", "1") == "0":
        log.info("Processador da fila desativado")
        return

    def laco():
        while True:
            time.sleep(INTERVALO_SEGUNDOS)
            with app.app_context():
                try:
                    processados = regras.processar_eventos_pendentes()
                    if processados:
                        log.info("Fila: %s evento(s) pendente(s) verificados", len(processados))
                except Exception:
                    log.exception("Erro inesperado ao processar a fila de eventos")

    threading.Thread(target=laco, name="processador-fila", daemon=True).start()
    log.info("Processador da fila iniciado (a cada %.0fs)", INTERVALO_SEGUNDOS)
