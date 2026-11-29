# app/models/camisetas_faccoes.py
"""Facção como cadastro, e o log dos bloqueios de saldo.

As duas tabelas nasceram juntas porque resolvem o mesmo tipo de lacuna: informação que a
operação produzia e o sistema não guardava — o nome da oficina, digitado solto em cada
remessa, e o momento em que o estoque impediu (ou avisou e deixou passar) uma operação.
"""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.estoque import get_utc_now


class CamisetaFaccao(Base):
    """Oficina de costura terceirizada.

    `nome_busca` (sem acento, minúsculo, espaços colapsados) é **único**: consolidar as
    remessas por oficina é o motivo da tabela, e "Joao" com "João" em dois cadastros
    desfaria isso em silêncio.
    """
    __tablename__ = "camisetas_faccoes"

    id_faccao = Column(Integer, primary_key=True, index=True)
    nome = Column(String(150), nullable=False)
    nome_busca = Column(String(150), nullable=False, unique=True, index=True)
    telefone_whatsapp = Column(String(20), nullable=True)
    observacoes = Column(Text, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)
    criado_em = Column(DateTime(timezone=True), default=get_utc_now)
    atualizado_em = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    remessas = relationship("CamisetaCosturaFaccao", back_populates="faccao")


class CamisetaBloqueio(Base):
    """Um evento em que o saldo de estoque impediu — ou avisou — uma operação.

    `tipo` separa duas coisas que não podem ser somadas:

    - `BLOQUEIO`: o sistema impediu. Malha sem saldo no enfesto não tem como prosseguir.
    - `AVISO_CONFIRMADO`: o sistema avisou e o gestor assumiu. Aviamento insuficiente é
      contornável, e o retorno em intervalo implausível também.

    Contados juntos, o indicador diria uma coisa que não é verdade. Separados, viram dois
    indicadores, e o segundo — quantas vezes se decidiu produzir sabendo da falta — é tão
    informativo quanto o primeiro.
    """
    __tablename__ = "camisetas_bloqueios"

    id_bloqueio = Column(Integer, primary_key=True, index=True)
    momento = Column(DateTime(timezone=True), default=get_utc_now, index=True)
    login_usuario = Column(String(60), nullable=True)
    operacao = Column(String(30), nullable=False)  # ABERTURA_OP | ENVIO_FACCAO | RETORNO_FACCAO
    tipo = Column(String(20), nullable=False)      # BLOQUEIO | AVISO_CONFIRMADO
    codigo_insumo = Column(String(30), nullable=True)
    descricao = Column(String(255), nullable=False)
    quantidade_necessaria = Column(Numeric(12, 3), nullable=True)
    saldo_disponivel = Column(Numeric(12, 3), nullable=True)
    id_op = Column(Integer, ForeignKey("camisetas_ordens_producao.id_op", ondelete="SET NULL"), nullable=True)
