from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Veterinario(db.Model):
    __tablename__ = "veterinarios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    crmv = db.Column(db.String(20), unique=True, nullable=False)
    especialidade = db.Column(db.String(80), nullable=False, default="Clínica geral")
    valor_consulta = db.Column(db.Float, nullable=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "crmv": self.crmv,
            "especialidade": self.especialidade,
            "valor_consulta": round(self.valor_consulta, 2),
            "ativo": self.ativo,
            "criado_em": self.criado_em.isoformat(timespec="seconds"),
        }
