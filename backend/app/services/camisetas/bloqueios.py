# app/services/camisetas/bloqueios.py
"""Registro dos bloqueios e avisos de saldo.

Antes disso, a única chamada de `logging` do backend inteiro era a criação da primeira
conta: quando o estoque impedia uma operação, o usuário via a mensagem de erro e nada
ficava. Era o indicador mais defensável do plano — "quantas vezes o sistema impediu uma
produção sem material" — e não havia de onde tirá-lo.

Ordem de chamada importa: `registrar_bloqueio` faz `commit`, então precisa ser chamado
**antes** de qualquer alteração pendente na sessão, nunca no meio de uma operação
parcialmente aplicada. Nos dois pontos de uso isso vale: a validação de malha acontece
antes de baixar qualquer rolo, e a falta de aviamento é apurada antes de criar a remessa.
"""
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.models.camisetas_faccoes import CamisetaBloqueio

OPERACAO_ABERTURA_OP = "ABERTURA_OP"
OPERACAO_ENVIO_FACCAO = "ENVIO_FACCAO"
OPERACAO_RETORNO_FACCAO = "RETORNO_FACCAO"

TIPO_BLOQUEIO = "BLOQUEIO"
TIPO_AVISO_CONFIRMADO = "AVISO_CONFIRMADO"

LIMITE_PADRAO = 100


def registrar_bloqueio(
    db: Session,
    *,
    operacao: str,
    tipo: str,
    descricao: str,
    login: Optional[str] = None,
    codigo_insumo: Optional[str] = None,
    necessario: Optional[Decimal] = None,
    disponivel: Optional[Decimal] = None,
    id_op: Optional[int] = None,
) -> CamisetaBloqueio:
    registro = CamisetaBloqueio(
        operacao=operacao,
        tipo=tipo,
        descricao=descricao[:255],
        login_usuario=login,
        codigo_insumo=codigo_insumo,
        quantidade_necessaria=necessario,
        saldo_disponivel=disponivel,
        id_op=id_op,
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)
    return registro


def registrar_faltas(db: Session, faltas, *, login=None, id_op=None, confirmado: bool) -> None:
    """Uma linha por insumo em falta — o indicador conta insumos, não envios.

    `confirmado` decide o tipo: o mesmo evento de aviamento insuficiente é bloqueio quando
    o envio para, e aviso assumido quando o gestor marca `confirmar_saldo_insuficiente`.
    """
    tipo = TIPO_AVISO_CONFIRMADO if confirmado else TIPO_BLOQUEIO
    verbo = "assumida pelo gestor" if confirmado else "impediu o envio"
    for falta in faltas:
        registrar_bloqueio(
            db,
            operacao=OPERACAO_ENVIO_FACCAO,
            tipo=tipo,
            descricao=f"Falta de {falta.descricao} {verbo}: necessário {falta.necessario} {falta.unidade}, "
                      f"disponível {falta.disponivel} {falta.unidade}.",
            login=login,
            codigo_insumo=falta.codigo,
            necessario=falta.necessario,
            disponivel=falta.disponivel,
            id_op=id_op,
        )


def listar_bloqueios(db: Session, limite: int = LIMITE_PADRAO) -> list[CamisetaBloqueio]:
    return (
        db.query(CamisetaBloqueio)
        .order_by(CamisetaBloqueio.momento.desc(), CamisetaBloqueio.id_bloqueio.desc())
        .limit(limite)
        .all()
    )


def contar_por_tipo(db: Session) -> dict[str, int]:
    registros = db.query(CamisetaBloqueio.tipo).all()
    return {
        TIPO_BLOQUEIO: sum(1 for (tipo,) in registros if tipo == TIPO_BLOQUEIO),
        TIPO_AVISO_CONFIRMADO: sum(1 for (tipo,) in registros if tipo == TIPO_AVISO_CONFIRMADO),
    }
