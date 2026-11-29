# app/schemas/camisetas_faccoes.py
"""Schemas do cadastro de facções e do log de bloqueios."""
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class FaccaoEntrada(BaseModel):
    """Usado para criar e para atualizar (PUT substitui todos os campos)."""
    nome: str = Field(..., min_length=2, max_length=150)
    telefone_whatsapp: Optional[str] = Field(None, max_length=20)
    observacoes: Optional[str] = None
    ativo: bool = True


class FaccaoResponse(BaseModel):
    id_faccao: int
    nome: str
    telefone_whatsapp: Optional[str] = None
    observacoes: Optional[str] = None
    ativo: bool
    # Consolidação por oficina: é o que a entidade tornou possível.
    remessas: int = 0
    pecas_enviadas: int = 0
    pecas_retornadas: int = 0
    perdas_pecas: int = 0
    ultima_remessa_em: Optional[datetime] = None
    criado_em: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class BloqueioResponse(BaseModel):
    id_bloqueio: int
    momento: Optional[datetime] = None
    login_usuario: Optional[str] = None
    operacao: str
    tipo: str
    codigo_insumo: Optional[str] = None
    descricao: str
    quantidade_necessaria: Optional[Decimal] = None
    saldo_disponivel: Optional[Decimal] = None
    id_op: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class BloqueiosResponse(BaseModel):
    """Os dois totais vêm separados de propósito: somá-los mistura duas coisas.

    `total_bloqueios` é "o sistema impediu". `total_avisos_confirmados` é "o sistema avisou
    e o gestor decidiu assumir a falta".
    """
    total_bloqueios: int = 0
    total_avisos_confirmados: int = 0
    registros: List[BloqueioResponse] = Field(default_factory=list)
