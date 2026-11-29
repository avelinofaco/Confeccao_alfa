# app/routers/camisetas/modelos.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
import re
from datetime import datetime, timezone, timedelta, date
from decimal import Decimal

from app.database import get_db
from app.models.camisetas import (
    CamisetaModelo,
    CamisetaInsumo,
    CamisetaFichaTecnica,
    CamisetaEntradaInsumo,
    CamisetaPedido,
    CamisetaOrdemProducao,
    CamisetaCosturaFaccao,
    CamisetaProdutoAcabado,
    CamisetaRegistroFinanceiro,
    get_utc_now
)
from app.schemas.camisetas import (
    CamisetaModeloCreate, CamisetaModeloResponse,
    CamisetaInsumoCreate, CamisetaInsumoResponse,
    CamisetaEntradaInsumoCreate, CamisetaEntradaInsumoResponse,
    CamisetaFichaTecnicaCreate, CamisetaFichaTecnicaResponse,
    CamisetaPedidoCreate, CamisetaPedidoStatusUpdate, CamisetaPedidoEntregar, CamisetaPedidoResponse,
    CamisetaProdutoAcabadoResponse,
    CamisetaOrdemProducaoCreate, CamisetaOrdemProducaoFinalizarCorte, CamisetaOrdemProducaoResponse,
    CamisetaCosturaFaccaoEnviar, CamisetaCosturaFaccaoRetornar, CamisetaCosturaFaccaoResponse,
    CamisetaRegistroFinanceiroCreate, CamisetaRegistroFinanceiroResponse, CamisetaApuracaoMensalResponse,
    CamisetaDashboardCompletoResponse, CamisetaCardDestaque, CamisetaItemFinanceiroMensal
)
from app.schemas.camisetas import CamisetaModeloUpdate
from app.services.camisetas.fichas import adicionar_item, listar_itens, remover_item
from app.services.camisetas.modelos import atualizar_modelo, criar_modelo, excluir_modelo, montar_resposta_modelo

router = APIRouter()

# ----------------- 4. MODELOS & FICHA TÉCNICA DIGITAL (RF04) -----------------
@router.get("/modelos/", response_model=List[CamisetaModeloResponse])
def listar_modelos(db: Session = Depends(get_db)):
    modelos = db.query(CamisetaModelo).order_by(CamisetaModelo.nome_modelo.asc()).all()
    return [montar_resposta_modelo(m) for m in modelos]


@router.post("/modelos/", response_model=CamisetaModeloResponse, status_code=status.HTTP_201_CREATED)
def cadastrar_modelo(modelo_in: CamisetaModeloCreate, db: Session = Depends(get_db)):
    return montar_resposta_modelo(criar_modelo(db, modelo_in))


@router.put("/modelos/{id_modelo}", response_model=CamisetaModeloResponse)
def editar_modelo(id_modelo: int, dados: CamisetaModeloUpdate, db: Session = Depends(get_db)):
    return montar_resposta_modelo(atualizar_modelo(db, id_modelo, dados))


@router.delete("/modelos/{id_modelo}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_modelo(id_modelo: int, db: Session = Depends(get_db)):
    excluir_modelo(db, id_modelo)
    return None


@router.get("/fichas/", response_model=List[CamisetaFichaTecnicaResponse])
def listar_fichas(id_modelo: Optional[int] = None, db: Session = Depends(get_db)):
    return listar_itens(db, id_modelo)


@router.post("/fichas/", response_model=CamisetaFichaTecnicaResponse, status_code=status.HTTP_201_CREATED)
def adicionar_item_ficha(ficha_in: CamisetaFichaTecnicaCreate, db: Session = Depends(get_db)):
    """Acrescenta um item. Em linha de malha, o consumo digitado passa a valer no modelo."""
    return adicionar_item(db, ficha_in)


@router.delete("/fichas/{id_ficha}", status_code=status.HTTP_204_NO_CONTENT)
def remover_item_ficha(id_ficha: int, db: Session = Depends(get_db)):
    remover_item(db, id_ficha)
    return None
