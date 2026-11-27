import logging

from models import Lancamento, Tutor, db

log = logging.getLogger("tutores")


class ErroRegra(Exception):
    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def _texto_obrigatorio(dados, campo):
    valor = dados.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise ErroRegra(f"O campo '{campo}' é obrigatório")
    return valor.strip()


def _converter_ativo(valor):
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str) and valor.lower() in ("true", "1", "sim"):
        return True
    if isinstance(valor, str) and valor.lower() in ("false", "0", "nao", "não"):
        return False
    raise ErroRegra("O campo 'ativo' deve ser verdadeiro ou falso")


def listar_tutores(ativo=None):
    consulta = Tutor.query
    if ativo is not None:
        consulta = consulta.filter_by(ativo=_converter_ativo(ativo))
    return consulta.order_by(Tutor.id).all()


def buscar_tutor(tutor_id):
    tutor = db.session.get(Tutor, tutor_id)
    if tutor is None:
        raise ErroRegra(f"Tutor {tutor_id} não encontrado", 404)
    return tutor


def criar_tutor(dados):
    nome = _texto_obrigatorio(dados, "nome")
    cpf = _texto_obrigatorio(dados, "cpf")
    if Tutor.query.filter_by(cpf=cpf).first():
        raise ErroRegra(f"Já existe um tutor com o CPF {cpf}", 409)

    tutor = Tutor(
        nome=nome,
        cpf=cpf,
        telefone=dados.get("telefone"),
        email=dados.get("email"),
        ativo=_converter_ativo(dados.get("ativo", True)),
    )
    db.session.add(tutor)
    db.session.commit()
    log.info("Tutor %s cadastrado (%s)", tutor.id, tutor.nome)
    return tutor


def atualizar_tutor(tutor_id, dados):
    tutor = buscar_tutor(tutor_id)

    if "cpf" in dados:
        cpf = _texto_obrigatorio(dados, "cpf")
        existente = Tutor.query.filter_by(cpf=cpf).first()
        if existente and existente.id != tutor.id:
            raise ErroRegra(f"Já existe um tutor com o CPF {cpf}", 409)
        tutor.cpf = cpf
    if "nome" in dados:
        tutor.nome = _texto_obrigatorio(dados, "nome")
    if "telefone" in dados:
        tutor.telefone = dados["telefone"]
    if "email" in dados:
        tutor.email = dados["email"]
    if "ativo" in dados:
        tutor.ativo = _converter_ativo(dados["ativo"])

    db.session.commit()
    log.info("Tutor %s atualizado", tutor.id)
    return tutor


def remover_tutor(tutor_id):
    tutor = buscar_tutor(tutor_id)
    if tutor.saldo_devedor > 0:
        raise ErroRegra("Não é possível remover um tutor com saldo devedor em aberto", 409)
    db.session.delete(tutor)
    db.session.commit()
    log.info("Tutor %s removido", tutor_id)


def alterar_saldo(tutor_id, dados):
    tutor = buscar_tutor(tutor_id)

    valor = dados.get("valor")
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor == 0:
        raise ErroRegra("O campo 'valor' deve ser um número diferente de zero")

    referencia = dados.get("referencia")
    if referencia:
        existente = Lancamento.query.filter_by(referencia=referencia).first()
        if existente:
            log.info("Lançamento %s já aplicado anteriormente, ignorando repetição", referencia)
            return tutor, existente, False

    if valor > 0 and not tutor.ativo:
        raise ErroRegra(f"Tutor {tutor_id} está inativo e não pode receber novas cobranças", 422)

    novo_saldo = round(tutor.saldo_devedor + valor, 2)
    if novo_saldo < 0:
        raise ErroRegra(
            f"Operação deixaria o saldo negativo (saldo atual {tutor.saldo_devedor:.2f}, valor {valor:.2f})", 422
        )

    tutor.saldo_devedor = novo_saldo
    lancamento = Lancamento(
        tutor_id=tutor.id,
        valor=valor,
        descricao=(dados.get("descricao") or ("Cobrança" if valor > 0 else "Abatimento")).strip(),
        referencia=referencia,
        saldo_apos=novo_saldo,
    )
    db.session.add(lancamento)
    db.session.commit()
    log.info("Saldo do tutor %s alterado em %.2f (novo saldo %.2f)", tutor.id, valor, novo_saldo)
    return tutor, lancamento, True


def listar_lancamentos(tutor_id):
    buscar_tutor(tutor_id)
    return Lancamento.query.filter_by(tutor_id=tutor_id).order_by(Lancamento.id).all()


def popular_dados_iniciais():
    if Tutor.query.first():
        return
    db.session.add_all(
        [
            Tutor(nome="Ana Souza", cpf="111.111.111-11", telefone="(48) 99911-1111", email="ana@email.com"),
            Tutor(nome="Bruno Lima", cpf="222.222.222-22", telefone="(48) 99922-2222", email="bruno@email.com"),
            Tutor(nome="Carla Mendes", cpf="333.333.333-33", telefone="(48) 99933-3333", email="carla@email.com"),
            Tutor(nome="Diego Rocha", cpf="444.444.444-44", telefone="(48) 99944-4444", ativo=False),
        ]
    )
    db.session.commit()
    log.info("Dados iniciais de tutores criados")
