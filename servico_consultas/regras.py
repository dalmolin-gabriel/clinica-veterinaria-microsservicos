import logging
from datetime import datetime

import pets_helper
import tutores_helper
import veterinarios_helper
from integracao import RespostaRecusada, ServicoIndisponivel
from models import Consulta, EventoPendente, db

log = logging.getLogger("consultas")

STATUS_VALIDOS = ("agendada", "realizada", "paga", "cancelada")


class ErroRegra(Exception):
    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def _inteiro_obrigatorio(dados, campo):
    valor = dados.get(campo)
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ErroRegra(f"O campo '{campo}' é obrigatório e deve ser um número inteiro")
    return valor


def _texto_obrigatorio(dados, campo):
    valor = dados.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise ErroRegra(f"O campo '{campo}' é obrigatório")
    return valor.strip()


def _data_hora(dados):
    texto = _texto_obrigatorio(dados, "data_hora")
    try:
        data_hora = datetime.fromisoformat(texto).replace(second=0, microsecond=0, tzinfo=None)
    except ValueError:
        raise ErroRegra("O campo 'data_hora' deve estar no formato AAAA-MM-DDTHH:MM")
    if data_hora <= datetime.now():
        raise ErroRegra("A consulta precisa ser agendada para uma data e hora futuras")
    return data_hora


def _buscar_pet_valido(pet_id):
    pet = pets_helper.buscar_pet(pet_id)
    if pet is None:
        raise ErroRegra(f"Pet {pet_id} não existe no serviço de pets", 422)
    if not pet.get("ativo"):
        raise ErroRegra(f"Pet {pet_id} ({pet['nome']}) está inativo e não pode ter consultas agendadas", 422)
    return pet


def _buscar_veterinario_valido(veterinario_id):
    veterinario = veterinarios_helper.buscar_veterinario(veterinario_id)
    if veterinario is None:
        raise ErroRegra(f"Veterinário {veterinario_id} não existe no serviço de veterinários", 422)
    if not veterinario.get("ativo"):
        raise ErroRegra(f"Veterinário {veterinario_id} ({veterinario['nome']}) não está atendendo no momento", 422)
    return veterinario


def _verificar_conflito_de_horario(pet_id, veterinario_id, data_hora):
    ocupadas = Consulta.query.filter(Consulta.data_hora == data_hora, Consulta.status != "cancelada")
    if ocupadas.filter(Consulta.veterinario_id == veterinario_id).first():
        raise ErroRegra("O veterinário já possui uma consulta neste horário", 409)
    if ocupadas.filter(Consulta.pet_id == pet_id).first():
        raise ErroRegra("O pet já possui uma consulta neste horário", 409)


def listar_consultas(filtros):
    consulta = Consulta.query
    for campo in ("pet_id", "tutor_id", "veterinario_id"):
        if filtros.get(campo) is not None:
            consulta = consulta.filter(getattr(Consulta, campo) == filtros[campo])
    if filtros.get("status"):
        consulta = consulta.filter(Consulta.status == filtros["status"])
    return consulta.order_by(Consulta.data_hora).all()


def buscar_consulta(consulta_id):
    consulta = db.session.get(Consulta, consulta_id)
    if consulta is None:
        raise ErroRegra(f"Consulta {consulta_id} não encontrada", 404)
    return consulta


def detalhar_consulta(consulta_id):
    consulta = buscar_consulta(consulta_id)
    resultado = consulta.to_dict()
    avisos = []

    try:
        resultado["pet"] = pets_helper.buscar_pet(consulta.pet_id, incluir_tutor=True)
    except (ServicoIndisponivel, RespostaRecusada) as erro:
        resultado["pet"] = None
        avisos.append(erro.mensagem)

    try:
        resultado["veterinario"] = veterinarios_helper.buscar_veterinario(consulta.veterinario_id)
    except (ServicoIndisponivel, RespostaRecusada) as erro:
        resultado["veterinario"] = None
        avisos.append(erro.mensagem)

    if avisos:
        resultado["avisos"] = avisos
    return resultado


def agendar_consulta(dados):
    pet_id = _inteiro_obrigatorio(dados, "pet_id")
    veterinario_id = _inteiro_obrigatorio(dados, "veterinario_id")
    motivo = _texto_obrigatorio(dados, "motivo")
    data_hora = _data_hora(dados)

    _verificar_conflito_de_horario(pet_id, veterinario_id, data_hora)
    pet = _buscar_pet_valido(pet_id)
    veterinario = _buscar_veterinario_valido(veterinario_id)

    consulta = Consulta(
        pet_id=pet_id,
        tutor_id=pet["tutor_id"],
        veterinario_id=veterinario_id,
        data_hora=data_hora,
        motivo=motivo,
        valor=veterinario["valor_consulta"],
        observacoes=dados.get("observacoes"),
    )
    db.session.add(consulta)
    db.session.commit()
    log.info("Consulta %s salva localmente, solicitando cobrança ao serviço de tutores", consulta.id)

    descricao = f"Consulta #{consulta.id} - {pet['nome']} com {veterinario['nome']} em {data_hora:%d/%m/%Y %H:%M}"
    try:
        resposta_tutor = tutores_helper.lancar_no_saldo(
            consulta.tutor_id, consulta.valor, descricao, f"{consulta.codigo}:cobranca"
        )
    except (ServicoIndisponivel, RespostaRecusada) as erro:
        consulta_id = consulta.id
        db.session.delete(consulta)
        db.session.commit()
        log.warning("Compensação executada: consulta %s desfeita porque a cobrança falhou (%s)", consulta_id, erro.mensagem)
        status = erro.status if isinstance(erro, RespostaRecusada) else 503
        raise ErroRegra(f"A consulta não foi agendada e o registro foi desfeito. Motivo: {erro.mensagem}", status)

    log.info("Consulta %s agendada e cobrança de %.2f lançada para o tutor %s", consulta.id, consulta.valor, consulta.tutor_id)
    return {
        "consulta": consulta.to_dict(),
        "pet": {"id": pet["id"], "nome": pet["nome"], "especie": pet["especie"]},
        "veterinario": {"id": veterinario["id"], "nome": veterinario["nome"], "especialidade": veterinario["especialidade"]},
        "tutor": resposta_tutor["tutor"],
    }


def atualizar_consulta(consulta_id, dados):
    consulta = buscar_consulta(consulta_id)
    if consulta.status != "agendada":
        raise ErroRegra(f"Somente consultas agendadas podem ser alteradas (status atual: {consulta.status})", 409)

    if "data_hora" in dados:
        nova_data = _data_hora(dados)
        if nova_data != consulta.data_hora:
            _verificar_conflito_de_horario(consulta.pet_id, consulta.veterinario_id, nova_data)
            consulta.data_hora = nova_data
    if "motivo" in dados:
        consulta.motivo = _texto_obrigatorio(dados, "motivo")
    if "observacoes" in dados:
        consulta.observacoes = dados["observacoes"]

    db.session.commit()
    log.info("Consulta %s atualizada", consulta.id)
    return consulta


def realizar_consulta(consulta_id, dados):
    consulta = buscar_consulta(consulta_id)
    if consulta.status != "agendada":
        raise ErroRegra(f"Somente consultas agendadas podem ser marcadas como realizadas (status atual: {consulta.status})", 409)
    consulta.status = "realizada"
    if dados.get("observacoes"):
        consulta.observacoes = dados["observacoes"]
    db.session.commit()
    log.info("Consulta %s marcada como realizada", consulta.id)
    return consulta


def _registrar_evento_de_saldo(consulta, valor, descricao, sufixo):
    evento = EventoPendente(
        consulta_id=consulta.id,
        tutor_id=consulta.tutor_id,
        valor=valor,
        descricao=descricao,
        referencia=f"{consulta.codigo}:{sufixo}",
    )
    db.session.add(evento)
    return evento


def _encerrar_com_evento(consulta, novo_status, descricao, sufixo):
    consulta.status = novo_status
    evento = _registrar_evento_de_saldo(consulta, -consulta.valor, descricao, sufixo)
    db.session.commit()
    log.info("Consulta %s agora está '%s'; evento %s publicado na fila", consulta.id, novo_status, evento.id)

    processar_evento(evento, tentativas_http=1)
    return {
        "consulta": consulta.to_dict(),
        "evento": evento.to_dict(),
        "saldo_tutor": "atualizado" if evento.status == "processado" else "pendente na fila",
    }


def pagar_consulta(consulta_id):
    consulta = buscar_consulta(consulta_id)
    if consulta.status not in ("agendada", "realizada"):
        raise ErroRegra(f"Consulta com status '{consulta.status}' não pode ser paga", 409)
    return _encerrar_com_evento(consulta, "paga", f"Pagamento da consulta #{consulta.id}", "pagamento")


def cancelar_consulta(consulta_id):
    consulta = buscar_consulta(consulta_id)
    if consulta.status != "agendada":
        raise ErroRegra(f"Somente consultas agendadas podem ser canceladas (status atual: {consulta.status})", 409)
    return _encerrar_com_evento(consulta, "cancelada", f"Estorno do cancelamento da consulta #{consulta.id}", "estorno")


def processar_evento(evento, tentativas_http=None):
    evento.tentativas += 1
    try:
        tutores_helper.lancar_no_saldo(
            evento.tutor_id, evento.valor, evento.descricao, evento.referencia, tentativas=tentativas_http
        )
    except ServicoIndisponivel as erro:
        evento.ultimo_erro = erro.mensagem[:300]
        log.warning("Evento %s continua pendente (tentativa %s): %s", evento.id, evento.tentativas, erro.mensagem)
    except RespostaRecusada as erro:
        evento.status = "falhou"
        evento.ultimo_erro = erro.mensagem[:300]
        log.error("Evento %s recusado definitivamente: %s", evento.id, erro.mensagem)
    else:
        evento.status = "processado"
        evento.ultimo_erro = None
        evento.processado_em = datetime.now()
        log.info("Evento %s processado: saldo do tutor %s ajustado em %.2f", evento.id, evento.tutor_id, evento.valor)
    db.session.commit()
    return evento


def processar_eventos_pendentes(limite=20):
    pendentes = (
        EventoPendente.query.filter_by(status="pendente").order_by(EventoPendente.id).limit(limite).all()
    )
    for evento in pendentes:
        processar_evento(evento, tentativas_http=1)
    return pendentes


def listar_eventos(status=None):
    consulta = EventoPendente.query
    if status:
        consulta = consulta.filter_by(status=status)
    return consulta.order_by(EventoPendente.id).all()
