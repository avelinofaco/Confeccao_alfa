# app/routers/camisetas/ordens.py
"""Ordens de produção: corte e rendimento (segmento Camisetas)."""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.auth import usuario_atual
from app.database import get_db
from app.models.camisetas import CamisetaOrdemProducao
from app.models.usuarios import Usuario
from app.schemas.camisetas import (
    CamisetaOrdemProducaoCreate,
    CamisetaOrdemProducaoFinalizarCorte,
    CamisetaOrdemProducaoResponse,
    CamisetaRendimentoGrupo,
    CamisetaRendimentoResponse,
)
from app.services.camisetas.ordens import abrir_op, excluir_op, montar_resposta_op, registrar_corte
from app.services.camisetas.rendimento import GrupoDeRendimento, apurar_rendimento

router = APIRouter()


@router.get("/ordens/", response_model=List[CamisetaOrdemProducaoResponse])
def listar_ordens_corte(db: Session = Depends(get_db)):
    ops = db.query(CamisetaOrdemProducao).order_by(CamisetaOrdemProducao.id_op.desc()).all()
    return [montar_resposta_op(op) for op in ops]


def _grupo(g: GrupoDeRendimento) -> CamisetaRendimentoGrupo:
    return CamisetaRendimentoGrupo(
        chave=g.chave, codigo=g.codigo, tipo=g.tipo, cor=g.cor,
        peso_kg=g.peso, pecas=g.pecas, rendimento_pecas_kg=g.rendimento,
    )


@router.get("/ordens/rendimento/", response_model=CamisetaRendimentoResponse)
def apurar_rendimento_textil(db: Session = Depends(get_db)):
    """Quadro de rendimento por malha e por tipo, mais o agregado, o teórico e o desvio.

    Medido na linha de enfesto, que é onde existe um peso pesado e uma contagem de peças.
    """
    a = apurar_rendimento(db)
    return CamisetaRendimentoResponse(
        rendimento_apurado_pecas_kg=a.rendimento_apurado,
        rendimento_teorico_pecas_kg=a.rendimento_teorico,
        desvio_rendimento_percentual=a.desvio_percentual,
        peso_enfestado_kg=a.peso_apurado,
        pecas_cortadas=a.pecas_apuradas,
        pecas_previstas=a.pecas_previstas,
        tipos_de_malha_comparados=a.tipos_comparados,
        por_malha=[_grupo(g) for g in a.por_malha],
        por_tipo=[_grupo(g) for g in a.por_tipo],
    )


@router.post("/ordens/", response_model=CamisetaOrdemProducaoResponse, status_code=status.HTTP_201_CREATED)
def abrir_ordem_corte(
    op_in: CamisetaOrdemProducaoCreate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    """Abre a OP com uma linha por cor do enfesto e baixa o peso de cada rolo de malha.

    O usuário vem declarado aqui — e não só no `include_router` — porque malha sem saldo
    bloqueia a abertura, e o registro do bloqueio diz quem tentou.
    """
    return montar_resposta_op(abrir_op(db, op_in, login=usuario.login))


@router.put("/ordens/{id_op}/finalizar-corte", response_model=CamisetaOrdemProducaoResponse)
def finalizar_corte_op(id_op: int, corte_in: CamisetaOrdemProducaoFinalizarCorte, db: Session = Depends(get_db)):
    """Registra as peças cortadas por cor e tamanho (OP antiga: só o total) e calcula o rendimento."""
    return montar_resposta_op(registrar_corte(db, id_op, corte_in))


@router.delete("/ordens/{id_op}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_ordem_corte(id_op: int, db: Session = Depends(get_db)):
    """Exclui uma OP (desde que não enviada para costura) e estorna a malha para o estoque."""
    excluir_op(db, id_op)
    return None
