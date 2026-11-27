import logging

from models import Veterinario, db

log = logging.getLogger("veterinarios")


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


def _valor_consulta(dados):
    valor = dados.get("valor_consulta")
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor <= 0:
        raise ErroRegra("O campo 'valor_consulta' deve ser um número maior que zero")
    return float(valor)


def _converter_ativo(valor):
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str) and valor.lower() in ("true", "1", "sim"):
        return True
    if isinstance(valor, str) and valor.lower() in ("false", "0", "nao", "não"):
        return False
    raise ErroRegra("O campo 'ativo' deve ser verdadeiro ou falso")


def listar_veterinarios(ativo=None, especialidade=None):
    consulta = Veterinario.query
    if ativo is not None:
        consulta = consulta.filter_by(ativo=_converter_ativo(ativo))
    if especialidade:
        consulta = consulta.filter(Veterinario.especialidade.ilike(f"%{especialidade}%"))
    return consulta.order_by(Veterinario.id).all()


def buscar_veterinario(veterinario_id):
    veterinario = db.session.get(Veterinario, veterinario_id)
    if veterinario is None:
        raise ErroRegra(f"Veterinário {veterinario_id} não encontrado", 404)
    return veterinario


def criar_veterinario(dados):
    nome = _texto_obrigatorio(dados, "nome")
    crmv = _texto_obrigatorio(dados, "crmv")
    if Veterinario.query.filter_by(crmv=crmv).first():
        raise ErroRegra(f"Já existe um veterinário com o CRMV {crmv}", 409)

    veterinario = Veterinario(
        nome=nome,
        crmv=crmv,
        especialidade=(dados.get("especialidade") or "Clínica geral").strip(),
        valor_consulta=_valor_consulta(dados),
        ativo=_converter_ativo(dados.get("ativo", True)),
    )
    db.session.add(veterinario)
    db.session.commit()
    log.info("Veterinário %s cadastrado (%s)", veterinario.id, veterinario.nome)
    return veterinario


def atualizar_veterinario(veterinario_id, dados):
    veterinario = buscar_veterinario(veterinario_id)

    if "crmv" in dados:
        crmv = _texto_obrigatorio(dados, "crmv")
        existente = Veterinario.query.filter_by(crmv=crmv).first()
        if existente and existente.id != veterinario.id:
            raise ErroRegra(f"Já existe um veterinário com o CRMV {crmv}", 409)
        veterinario.crmv = crmv
    if "nome" in dados:
        veterinario.nome = _texto_obrigatorio(dados, "nome")
    if "especialidade" in dados:
        veterinario.especialidade = _texto_obrigatorio(dados, "especialidade")
    if "valor_consulta" in dados:
        veterinario.valor_consulta = _valor_consulta(dados)
    if "ativo" in dados:
        veterinario.ativo = _converter_ativo(dados["ativo"])

    db.session.commit()
    log.info("Veterinário %s atualizado", veterinario.id)
    return veterinario


def remover_veterinario(veterinario_id):
    veterinario = buscar_veterinario(veterinario_id)
    db.session.delete(veterinario)
    db.session.commit()
    log.info("Veterinário %s removido", veterinario_id)


def popular_dados_iniciais():
    if Veterinario.query.first():
        return
    db.session.add_all(
        [
            Veterinario(nome="Fernanda Alves", crmv="SC-10101", especialidade="Clínica geral", valor_consulta=150.0),
            Veterinario(nome="Gustavo Pereira", crmv="SC-20202", especialidade="Dermatologia", valor_consulta=220.0),
            Veterinario(nome="Helena Costa", crmv="SC-30303", especialidade="Felinos", valor_consulta=180.0),
            Veterinario(nome="Igor Martins", crmv="SC-40404", especialidade="Ortopedia", valor_consulta=300.0, ativo=False),
        ]
    )
    db.session.commit()
    log.info("Dados iniciais de veterinários criados")
