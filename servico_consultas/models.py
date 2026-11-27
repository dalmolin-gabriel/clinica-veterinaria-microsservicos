import uuid
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Consulta(db.Model):
    __tablename__ = "consultas"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(32), unique=True, nullable=False, default=lambda: uuid.uuid4().hex)
    pet_id = db.Column(db.Integer, nullable=False)
    tutor_id = db.Column(db.Integer, nullable=False)
    veterinario_id = db.Column(db.Integer, nullable=False)
    data_hora = db.Column(db.DateTime, nullable=False)
    motivo = db.Column(db.String(200), nullable=False)
    valor = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="agendada")
    observacoes = db.Column(db.String(500))
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)
    atualizado_em = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    def to_dict(self):
        return {
            "id": self.id,
            "codigo": self.codigo,
            "pet_id": self.pet_id,
            "tutor_id": self.tutor_id,
            "veterinario_id": self.veterinario_id,
            "data_hora": self.data_hora.isoformat(timespec="minutes"),
            "motivo": self.motivo,
            "valor": round(self.valor, 2),
            "status": self.status,
            "observacoes": self.observacoes,
            "criado_em": self.criado_em.isoformat(timespec="seconds"),
            "atualizado_em": self.atualizado_em.isoformat(timespec="seconds"),
        }


class EventoPendente(db.Model):
    __tablename__ = "eventos"

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(40), nullable=False, default="ajuste_saldo")
    consulta_id = db.Column(db.Integer, nullable=False)
    tutor_id = db.Column(db.Integer, nullable=False)
    valor = db.Column(db.Float, nullable=False)
    descricao = db.Column(db.String(200), nullable=False)
    referencia = db.Column(db.String(80), unique=True, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pendente")
    tentativas = db.Column(db.Integer, nullable=False, default=0)
    ultimo_erro = db.Column(db.String(300))
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)
    processado_em = db.Column(db.DateTime)

    def to_dict(self):
        return {
            "id": self.id,
            "tipo": self.tipo,
            "consulta_id": self.consulta_id,
            "tutor_id": self.tutor_id,
            "valor": round(self.valor, 2),
            "descricao": self.descricao,
            "referencia": self.referencia,
            "status": self.status,
            "tentativas": self.tentativas,
            "ultimo_erro": self.ultimo_erro,
            "criado_em": self.criado_em.isoformat(timespec="seconds"),
            "processado_em": self.processado_em.isoformat(timespec="seconds") if self.processado_em else None,
        }
