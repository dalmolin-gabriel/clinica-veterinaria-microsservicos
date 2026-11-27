from flask import Blueprint, jsonify, request

import regras
from regras import ErroRegra

bp = Blueprint("tutores", __name__)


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
    return jsonify({"servico": "tutores", "status": "ok"})


@bp.get("/tutores")
def listar():
    tutores = regras.listar_tutores(request.args.get("ativo"))
    return jsonify([tutor.to_dict() for tutor in tutores])


@bp.get("/tutores/<int:tutor_id>")
def detalhar(tutor_id):
    return jsonify(regras.buscar_tutor(tutor_id).to_dict())


@bp.post("/tutores")
def criar():
    tutor = regras.criar_tutor(_corpo())
    return jsonify(tutor.to_dict()), 201


@bp.put("/tutores/<int:tutor_id>")
def atualizar(tutor_id):
    tutor = regras.atualizar_tutor(tutor_id, _corpo())
    return jsonify(tutor.to_dict())


@bp.delete("/tutores/<int:tutor_id>")
def remover(tutor_id):
    regras.remover_tutor(tutor_id)
    return jsonify({"mensagem": f"Tutor {tutor_id} removido"})


@bp.patch("/tutores/<int:tutor_id>/saldo")
def alterar_saldo(tutor_id):
    tutor, lancamento, aplicado = regras.alterar_saldo(tutor_id, _corpo())
    return jsonify({"tutor": tutor.to_dict(), "lancamento": lancamento.to_dict(), "aplicado_agora": aplicado})


@bp.get("/tutores/<int:tutor_id>/lancamentos")
def lancamentos(tutor_id):
    return jsonify([item.to_dict() for item in regras.listar_lancamentos(tutor_id)])
