from flask import Blueprint, jsonify, request

import regras
from regras import ErroRegra

bp = Blueprint("veterinarios", __name__)


def _corpo():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ErroRegra("Envie um corpo JSON válido")
    return dados


@bp.errorhandler(ErroRegra)
def tratar_erro_regra(erro):
    return jsonify({"erro": erro.mensagem}), erro.status


@bp.get("/")
@bp.get("/health")
def saude():
    return jsonify({"servico": "veterinarios", "status": "ok"})


@bp.get("/veterinarios")
def listar():
    veterinarios = regras.listar_veterinarios(request.args.get("ativo"), request.args.get("especialidade"))
    return jsonify([veterinario.to_dict() for veterinario in veterinarios])


@bp.get("/veterinarios/<int:veterinario_id>")
def detalhar(veterinario_id):
    return jsonify(regras.buscar_veterinario(veterinario_id).to_dict())


@bp.post("/veterinarios")
def criar():
    veterinario = regras.criar_veterinario(_corpo())
    return jsonify(veterinario.to_dict()), 201


@bp.put("/veterinarios/<int:veterinario_id>")
def atualizar(veterinario_id):
    veterinario = regras.atualizar_veterinario(veterinario_id, _corpo())
    return jsonify(veterinario.to_dict())


@bp.delete("/veterinarios/<int:veterinario_id>")
def remover(veterinario_id):
    regras.remover_veterinario(veterinario_id)
    return jsonify({"mensagem": f"Veterinário {veterinario_id} removido"})
