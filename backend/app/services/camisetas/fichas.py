# app/services/camisetas/fichas.py
"""Itens da ficha técnica. O consumo de malha obedece ao cadastro do modelo."""
from sqlalchemy.orm import Session, joinedload

from app.core.erros import ErroNegocio
from app.models.camisetas import CamisetaFichaTecnica, CamisetaModelo
from app.schemas.camisetas import CamisetaFichaTecnicaCreate, CamisetaFichaTecnicaResponse
from app.services.camisetas.consumo import (
    e_item_de_malha,
    montar_resposta_ficha,
    sincronizar_consumo_da_malha,
)


def listar_itens(db: Session, id_modelo=None) -> list[CamisetaFichaTecnicaResponse]:
    # `joinedload` porque a resposta de cada item consulta o insumo (para saber se é malha)
    # e o modelo (de onde vem o consumo da malha): sem isso, são duas idas ao banco por linha.
    query = db.query(CamisetaFichaTecnica).options(
        joinedload(CamisetaFichaTecnica.insumo),
        joinedload(CamisetaFichaTecnica.modelo),
    )
    if id_modelo:
        query = query.filter_by(id_modelo=id_modelo)
    return [montar_resposta_ficha(item) for item in query.all()]


def adicionar_item(db: Session, dados: CamisetaFichaTecnicaCreate) -> CamisetaFichaTecnicaResponse:
    """Grava o item. Se for malha, o consumo digitado passa a valer para o modelo.

    Escrita de mão dupla de propósito: o campo aparece na tela da ficha, então o que o
    usuário digita ali tem de valer. O contrário — aceitar o número e ignorá-lo no cálculo —
    é exatamente o defeito que esta mudança corrige.
    """
    modelo = db.get(CamisetaModelo, dados.id_modelo)
    if modelo is None:
        raise ErroNegocio(404, "Modelo de camiseta não encontrado")

    item = CamisetaFichaTecnica(
        id_modelo=dados.id_modelo,
        id_insumo=dados.id_insumo,
        tipo_insumo=dados.tipo_insumo,
        descricao_insumo=dados.descricao_insumo,
        consumo_unitario=dados.consumo_unitario,
        unidade_medida=dados.unidade_medida,
        custo_unitario_estimado=dados.custo_unitario_estimado,
    )
    db.add(item)
    db.flush()  # precisa do relacionamento com o insumo para saber se é malha
    if e_item_de_malha(item):
        modelo.consumo_tecido_kg = dados.consumo_unitario
        sincronizar_consumo_da_malha(modelo)
    db.commit()
    db.refresh(item)
    return montar_resposta_ficha(item)


def remover_item(db: Session, id_ficha: int) -> None:
    item = db.get(CamisetaFichaTecnica, id_ficha)
    if item is None:
        raise ErroNegocio(404, "Item da ficha técnica não encontrado")
    db.delete(item)
    db.commit()
