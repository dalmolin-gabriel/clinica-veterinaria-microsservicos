from flask import Blueprint, jsonify, request

import regras
from regras import ErroRegra
from tutores_helper import ServicoIndisponivel

bp = Blueprint("pets", __name__)


def _corpo():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ErroRegra("Envie um corpo JSON válido")
    return dados


@bp.errorhandler(ErroRegra)
def tratar_erro_regra(erro):
    return jsonify({"erro": erro.mensagem}), erro.status


@bp.errorhandler(ServicoIndisponivel)
def tratar_servico_indisponivel(erro):
    return jsonify({"erro": erro.mensagem}), 503


@bp.get("/")
@bp.get("/health")
def saude():
    return jsonify({"servico": "pets", "status": "ok"})


@bp.get("/pets")
def listar():
    pets = regras.listar_pets(request.args.get("tutor_id", type=int), request.args.get("ativo"))
    return jsonify([pet.to_dict() for pet in pets])


@bp.get("/pets/<int:pet_id>")
def detalhar(pet_id):
    if request.args.get("incluir_tutor", "true").lower() in ("false", "0", "nao", "não"):
        return jsonify(regras.buscar_pet(pet_id).to_dict())
    return jsonify(regras.detalhar_pet_com_tutor(pet_id))


@bp.post("/pets")
def criar():
    pet = regras.criar_pet(_corpo())
    return jsonify(pet.to_dict()), 201


@bp.put("/pets/<int:pet_id>")
def atualizar(pet_id):
    pet = regras.atualizar_pet(pet_id, _corpo())
    return jsonify(pet.to_dict())


@bp.delete("/pets/<int:pet_id>")
def remover(pet_id):
    regras.remover_pet(pet_id)
    return jsonify({"mensagem": f"Pet {pet_id} removido"})
