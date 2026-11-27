import logging
from datetime import date

import tutores_helper
from models import Pet, db
from tutores_helper import ServicoIndisponivel

log = logging.getLogger("pets")

ESPECIES = ("cachorro", "gato", "ave", "roedor", "réptil", "outro")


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


def _especie(dados):
    especie = _texto_obrigatorio(dados, "especie").lower()
    if especie not in ESPECIES:
        raise ErroRegra(f"Espécie inválida. Use uma destas: {', '.join(ESPECIES)}")
    return especie


def _data_nascimento(valor):
    if valor in (None, ""):
        return None
    try:
        data = date.fromisoformat(valor)
    except (TypeError, ValueError):
        raise ErroRegra("O campo 'data_nascimento' deve estar no formato AAAA-MM-DD")
    if data > date.today():
        raise ErroRegra("A data de nascimento não pode estar no futuro")
    return data.isoformat()


def _peso(valor):
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor <= 0:
        raise ErroRegra("O campo 'peso_kg' deve ser um número maior que zero")
    return float(valor)


def _tutor_id(dados):
    tutor_id = dados.get("tutor_id")
    if isinstance(tutor_id, bool) or not isinstance(tutor_id, int):
        raise ErroRegra("O campo 'tutor_id' é obrigatório e deve ser um número inteiro")
    return tutor_id


def _validar_tutor(tutor_id):
    tutor = tutores_helper.buscar_tutor(tutor_id)
    if tutor is None:
        raise ErroRegra(f"Tutor {tutor_id} não existe no serviço de tutores", 422)
    if not tutor.get("ativo"):
        raise ErroRegra(f"Tutor {tutor_id} está inativo e não pode receber novos pets", 422)
    return tutor


def listar_pets(tutor_id=None, ativo=None):
    consulta = Pet.query
    if tutor_id is not None:
        consulta = consulta.filter_by(tutor_id=tutor_id)
    if ativo is not None:
        consulta = consulta.filter_by(ativo=_converter_ativo(ativo))
    return consulta.order_by(Pet.id).all()


def buscar_pet(pet_id):
    pet = db.session.get(Pet, pet_id)
    if pet is None:
        raise ErroRegra(f"Pet {pet_id} não encontrado", 404)
    return pet


def detalhar_pet_com_tutor(pet_id):
    pet = buscar_pet(pet_id)
    resultado = pet.to_dict()
    try:
        tutor = tutores_helper.buscar_tutor(pet.tutor_id)
    except ServicoIndisponivel as erro:
        resultado["tutor"] = None
        resultado["aviso"] = erro.mensagem
        return resultado

    if tutor is None:
        resultado["tutor"] = None
        resultado["aviso"] = f"Tutor {pet.tutor_id} não foi encontrado no serviço de tutores"
    else:
        resultado["tutor"] = {
            "id": tutor["id"],
            "nome": tutor["nome"],
            "telefone": tutor.get("telefone"),
            "email": tutor.get("email"),
            "ativo": tutor.get("ativo"),
            "saldo_devedor": tutor.get("saldo_devedor"),
        }
    return resultado


def criar_pet(dados):
    nome = _texto_obrigatorio(dados, "nome")
    especie = _especie(dados)
    tutor_id = _tutor_id(dados)
    data_nascimento = _data_nascimento(dados.get("data_nascimento"))
    peso = _peso(dados.get("peso_kg"))

    tutor = _validar_tutor(tutor_id)

    pet = Pet(
        nome=nome,
        especie=especie,
        raca=dados.get("raca"),
        data_nascimento=data_nascimento,
        peso_kg=peso,
        tutor_id=tutor_id,
        ativo=_converter_ativo(dados.get("ativo", True)),
    )
    db.session.add(pet)
    db.session.commit()
    log.info("Pet %s cadastrado (%s) para o tutor %s (%s)", pet.id, pet.nome, tutor_id, tutor["nome"])
    return pet


def atualizar_pet(pet_id, dados):
    pet = buscar_pet(pet_id)

    if "tutor_id" in dados:
        novo_tutor = _tutor_id(dados)
        if novo_tutor != pet.tutor_id:
            _validar_tutor(novo_tutor)
            pet.tutor_id = novo_tutor
    if "nome" in dados:
        pet.nome = _texto_obrigatorio(dados, "nome")
    if "especie" in dados:
        pet.especie = _especie(dados)
    if "raca" in dados:
        pet.raca = dados["raca"]
    if "data_nascimento" in dados:
        pet.data_nascimento = _data_nascimento(dados["data_nascimento"])
    if "peso_kg" in dados:
        pet.peso_kg = _peso(dados["peso_kg"])
    if "ativo" in dados:
        pet.ativo = _converter_ativo(dados["ativo"])

    db.session.commit()
    log.info("Pet %s atualizado", pet.id)
    return pet


def remover_pet(pet_id):
    pet = buscar_pet(pet_id)
    db.session.delete(pet)
    db.session.commit()
    log.info("Pet %s removido", pet_id)


def popular_dados_iniciais():
    if Pet.query.first():
        return
    db.session.add_all(
        [
            Pet(nome="Rex", especie="cachorro", raca="Labrador", data_nascimento="2019-04-10", peso_kg=31.5, tutor_id=1),
            Pet(nome="Mia", especie="gato", raca="Siamês", data_nascimento="2021-08-22", peso_kg=4.2, tutor_id=1),
            Pet(nome="Thor", especie="cachorro", raca="Pastor Alemão", data_nascimento="2020-01-15", peso_kg=35.0, tutor_id=2),
            Pet(nome="Luna", especie="gato", raca="SRD", data_nascimento="2022-11-03", peso_kg=3.8, tutor_id=3),
            Pet(nome="Pipoca", especie="roedor", raca="Hamster", data_nascimento="2024-02-01", peso_kg=0.1, tutor_id=2, ativo=False),
        ]
    )
    db.session.commit()
    log.info("Dados iniciais de pets criados")
