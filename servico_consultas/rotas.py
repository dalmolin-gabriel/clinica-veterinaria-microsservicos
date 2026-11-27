from flask import Blueprint, jsonify, request

import regras
from integracao import RespostaRecusada, ServicoIndisponivel
from regras import STATUS_VALIDOS, ErroRegra

bp = Blueprint("consultas", __name__)


def _corpo(obrigatorio=True):
    dados = request.get_json(silent=True)
    if dados is None and not obrigatorio:
        return {}
    if not isinstance(dados, dict):
        raise ErroRegra("Envie um corpo JSON válido")
    return dados


@bp.errorhandler(ErroRegra)
def tratar_erro_regra(erro):
    return jsonify({"erro": erro.mensagem}), erro.status


@bp.errorhandler(ServicoIndisponivel)
def tratar_servico_indisponivel(erro):
    return jsonify({"erro": erro.mensagem}), 503


@bp.errorhandler(RespostaRecusada)
def tratar_resposta_recusada(erro):
    return jsonify({"erro": erro.mensagem}), 502


@bp.get("/")
@bp.get("/health")
def saude():
    return jsonify({"servico": "consultas", "status": "ok"})


@bp.get("/consultas")
def listar():
    status = request.args.get("status")
    if status and status not in STATUS_VALIDOS:
        raise ErroRegra(f"Status inválido. Use um destes: {', '.join(STATUS_VALIDOS)}")
    filtros = {
        "pet_id": request.args.get("pet_id", type=int),
        "tutor_id": request.args.get("tutor_id", type=int),
        "veterinario_id": request.args.get("veterinario_id", type=int),
        "status": status,
    }
    return jsonify([consulta.to_dict() for consulta in regras.listar_consultas(filtros)])


@bp.get("/consultas/<int:consulta_id>")
def detalhar(consulta_id):
    return jsonify(regras.detalhar_consulta(consulta_id))


@bp.post("/consultas")
def agendar():
    return jsonify(regras.agendar_consulta(_corpo())), 201


@bp.put("/consultas/<int:consulta_id>")
def atualizar(consulta_id):
    return jsonify(regras.atualizar_consulta(consulta_id, _corpo()).to_dict())


@bp.patch("/consultas/<int:consulta_id>/realizar")
def realizar(consulta_id):
    return jsonify(regras.realizar_consulta(consulta_id, _corpo(obrigatorio=False)).to_dict())


@bp.patch("/consultas/<int:consulta_id>/pagar")
def pagar(consulta_id):
    return jsonify(regras.pagar_consulta(consulta_id))


@bp.patch("/consultas/<int:consulta_id>/cancelar")
def cancelar(consulta_id):
    return jsonify(regras.cancelar_consulta(consulta_id))


@bp.get("/eventos")
def eventos():
    return jsonify([evento.to_dict() for evento in regras.listar_eventos(request.args.get("status"))])


@bp.post("/eventos/processar")
def processar_eventos():
    processados = regras.processar_eventos_pendentes()
    return jsonify(
        {
            "verificados": len(processados),
            "eventos": [evento.to_dict() for evento in processados],
        }
    )
