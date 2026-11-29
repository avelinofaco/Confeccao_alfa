"""Instantâneo do consumo e do preço na OP, e um só número para o consumo de malha.

Revision ID: 20261129_015_instantaneo_consumo
Revises: 20261126_014_embalagem_compra_insumo
Create Date: 2026-11-29

Duas colunas e um acerto de dados.

`camisetas_ordens_producao.consumo_teorico_kg_peca` guarda o parâmetro que previu as peças
daquela OP. Sem ele, mudar o consumo do modelo apagava a forma de reproduzir a previsão de
uma OP antiga. Fica **nula** nas OPs já existentes de propósito: o valor só pode ser
inferido, e como `pecas_planejadas` trunca, a inferência dá um intervalo, não um número —
gravar um dos extremos como se fosse o parâmetro registrado seria inventar precisão.

`camisetas_op_cores.preco_kg_no_momento` guarda o custo médio do rolo na hora do enfesto.
Também nula no que já existe: o custo médio de hoje já mudou com as notas que entraram
depois, e não é o preço daquele dia.

O acerto de dados alinha a linha de malha da ficha técnica ao `consumo_tecido_kg` do
modelo. Os dois campos guardavam o mesmo parâmetro e podiam divergir sem aviso; na base de
produção divergiam (ficha 0,1800 contra consumo 0,2000 no modelo 2). O valor que fica é o
do modelo, porque é o que o cálculo sempre usou — é com ele que as OPs foram planejadas.

Colunas guardadas por `_colunas()`, pelo mesmo motivo da 013 e da 014: o
`Base.metadata.create_all()` do `main.py` pode já ter criado a coluna num banco cuja tabela
nasceu depois de o modelo mudar.
"""
from alembic import op
import sqlalchemy as sa

revision = "20261129_015_instantaneo_consumo"
down_revision = "20261126_014_embalagem_compra_insumo"
branch_labels = None
depends_on = None

TABELA_OP = "camisetas_ordens_producao"
COLUNA_CONSUMO = "consumo_teorico_kg_peca"
TABELA_OP_COR = "camisetas_op_cores"
COLUNA_PRECO = "preco_kg_no_momento"
CATEGORIA_ROLO_TECIDO = "ROLO_TECIDO"

ALINHAR_FICHA_DE_MALHA = sa.text(
    """
    UPDATE camisetas_fichas_tecnicas
       SET consumo_unitario = (
               SELECT m.consumo_tecido_kg
                 FROM camisetas_modelos m
                WHERE m.id_modelo = camisetas_fichas_tecnicas.id_modelo
           )
     WHERE id_insumo IN (
               SELECT i.id_insumo
                 FROM camisetas_insumos i
                WHERE i.categoria = :categoria
           )
       AND EXISTS (
               SELECT 1
                 FROM camisetas_modelos m
                WHERE m.id_modelo = camisetas_fichas_tecnicas.id_modelo
                  AND m.consumo_tecido_kg IS NOT NULL
                  AND m.consumo_tecido_kg <> camisetas_fichas_tecnicas.consumo_unitario
           )
    """
)


def _colunas(tabela: str) -> set:
    insp = sa.inspect(op.get_bind())
    if tabela not in set(insp.get_table_names()):
        return set()
    return {coluna["name"] for coluna in insp.get_columns(tabela)}


def _tabelas() -> set:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    if COLUNA_CONSUMO not in _colunas(TABELA_OP):
        op.add_column(TABELA_OP, sa.Column(COLUNA_CONSUMO, sa.Numeric(precision=10, scale=4), nullable=True))
    if COLUNA_PRECO not in _colunas(TABELA_OP_COR):
        op.add_column(TABELA_OP_COR, sa.Column(COLUNA_PRECO, sa.Numeric(precision=12, scale=4), nullable=True))
    if {"camisetas_fichas_tecnicas", "camisetas_modelos", "camisetas_insumos"} <= _tabelas():
        op.get_bind().execute(ALINHAR_FICHA_DE_MALHA, {"categoria": CATEGORIA_ROLO_TECIDO})


def downgrade() -> None:
    # O alinhamento da ficha não é desfeito: não há como saber qual linha foi alterada, e
    # voltar a divergir não é um estado que valha reconstruir.
    if COLUNA_PRECO in _colunas(TABELA_OP_COR):
        op.drop_column(TABELA_OP_COR, COLUNA_PRECO)
    if COLUNA_CONSUMO in _colunas(TABELA_OP):
        op.drop_column(TABELA_OP, COLUNA_CONSUMO)
