import logging
import os
import time

from flask import Flask, g, jsonify, request

from models import db
from regras import popular_dados_iniciais
from rotas import bp

NOME_SERVICO = "veterinarios"
PORTA_PADRAO = 5003

logging.basicConfig(
    level=logging.INFO,
    format=f"%(asctime)s | %(levelname)-7s | {NOME_SERVICO} | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logging.getLogger("werkzeug").setLevel(logging.WARNING)
log = logging.getLogger(NOME_SERVICO)


def criar_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("BANCO_URL", "sqlite:///veterinarios.db")
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    db.init_app(app)
    app.register_blueprint(bp)

    @app.before_request
    def iniciar_cronometro():
        g.inicio = time.perf_counter()

    @app.after_request
    def registrar_requisicao(resposta):
        duracao = (time.perf_counter() - g.get("inicio", time.perf_counter())) * 1000
        log.info("%s %s -> %s (%.1f ms)", request.method, request.full_path.rstrip("?"), resposta.status_code, duracao)
        return resposta

    @app.errorhandler(404)
    def nao_encontrado(_erro):
        return jsonify({"erro": "Rota não encontrada"}), 404

    @app.errorhandler(405)
    def metodo_invalido(_erro):
        return jsonify({"erro": "Método não permitido para esta rota"}), 405

    @app.errorhandler(500)
    def erro_interno(_erro):
        return jsonify({"erro": "Erro interno no serviço de veterinarios"}), 500

    with app.app_context():
        db.create_all()
        popular_dados_iniciais()

    log.info("Serviço iniciado com banco %s", app.config["SQLALCHEMY_DATABASE_URI"])
    return app


app = criar_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", PORTA_PADRAO)), debug=False)
