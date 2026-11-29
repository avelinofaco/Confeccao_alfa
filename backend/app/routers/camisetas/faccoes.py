# app/routers/camisetas/faccoes.py
"""Cadastro de facções e leitura do log de bloqueios (segmento Camisetas)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.camisetas_faccoes import (
    BloqueioResponse,
    BloqueiosResponse,
    FaccaoEntrada,
    FaccaoResponse,
)
from app.services.camisetas.bloqueios import (
    LIMITE_PADRAO as LIMITE_BLOQUEIOS,
    TIPO_AVISO_CONFIRMADO,
    TIPO_BLOQUEIO,
    contar_por_tipo,
    listar_bloqueios,
)
from app.services.camisetas.faccoes import (
    LIMITE_PADRAO,
    atualizar_faccao,
    criar_faccao,
    excluir_faccao,
    listar_faccoes,
    obter_faccao,
    resposta_da_faccao,
)

router = APIRouter()


@router.get("/faccoes/", response_model=List[FaccaoResponse])
def listar(
    busca: Optional[str] = Query(None, max_length=100),
    incluir_inativas: bool = False,
    limite: int = Query(LIMITE_PADRAO, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Facções com o resumo das remessas de cada uma: enviadas, retornadas e perdas."""
    return listar_faccoes(db, busca, incluir_inativas, limite)


@router.post("/faccoes/", response_model=FaccaoResponse, status_code=status.HTTP_201_CREATED)
def criar(dados: FaccaoEntrada, db: Session = Depends(get_db)):
    return resposta_da_faccao(db, criar_faccao(db, dados))


@router.get("/faccoes/{id_faccao}", response_model=FaccaoResponse)
def detalhar(id_faccao: int, db: Session = Depends(get_db)):
    return resposta_da_faccao(db, obter_faccao(db, id_faccao))


@router.put("/faccoes/{id_faccao}", response_model=FaccaoResponse)
def atualizar(id_faccao: int, dados: FaccaoEntrada, db: Session = Depends(get_db)):
    return resposta_da_faccao(db, atualizar_faccao(db, id_faccao, dados))


@router.delete("/faccoes/{id_faccao}", status_code=status.HTTP_204_NO_CONTENT)
def excluir(id_faccao: int, db: Session = Depends(get_db)):
    excluir_faccao(db, id_faccao)
    return None


@router.get("/bloqueios/", response_model=BloqueiosResponse)
def listar_registros_de_bloqueio(
    limite: int = Query(LIMITE_BLOQUEIOS, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Log de saldo insuficiente, com os dois totais separados.

    `total_bloqueios` conta as vezes em que o sistema impediu a operação;
    `total_avisos_confirmados`, as vezes em que avisou e o gestor seguiu assumindo a falta.
    """
    totais = contar_por_tipo(db)
    return BloqueiosResponse(
        total_bloqueios=totais[TIPO_BLOQUEIO],
        total_avisos_confirmados=totais[TIPO_AVISO_CONFIRMADO],
        registros=[BloqueioResponse.model_validate(r) for r in listar_bloqueios(db, limite)],
    )
