from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Tutor(db.Model):
    __tablename__ = "tutores"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    cpf = db.Column(db.String(14), unique=True, nullable=False)
    telefone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    saldo_devedor = db.Column(db.Float, nullable=False, default=0.0)
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)

    lancamentos = db.relationship("Lancamento", backref="tutor", lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "cpf": self.cpf,
            "telefone": self.telefone,
            "email": self.email,
            "ativo": self.ativo,
            "saldo_devedor": round(self.saldo_devedor, 2),
            "criado_em": self.criado_em.isoformat(timespec="seconds"),
        }


class Lancamento(db.Model):
    __tablename__ = "lancamentos"

    id = db.Column(db.Integer, primary_key=True)
    tutor_id = db.Column(db.Integer, db.ForeignKey("tutores.id"), nullable=False)
    valor = db.Column(db.Float, nullable=False)
    descricao = db.Column(db.String(200), nullable=False)
    referencia = db.Column(db.String(80), unique=True)
    saldo_apos = db.Column(db.Float, nullable=False)
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)

    def to_dict(self):
        return {
            "id": self.id,
            "tutor_id": self.tutor_id,
            "valor": round(self.valor, 2),
            "descricao": self.descricao,
            "referencia": self.referencia,
            "saldo_apos": round(self.saldo_apos, 2),
            "criado_em": self.criado_em.isoformat(timespec="seconds"),
        }
