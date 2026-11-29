"""Valor da costura e custo dos aviamentos na remessa, mais a ligação com a despesa.

Revision ID: 20261129_017_custo_da_remessa
Revises: 20261129_016_faccao_prazo_bloqueio
Create Date: 2026-11-29

Três colunas em `camisetas_costura_faccoes`:

- `valor_por_peca`: o preço combinado da costura. Sem ele não havia de onde gerar a despesa
  de facção, e `total_despesas_operacionais` ficava em zero — o custo da mão de obra não
  entrava em conta nenhuma.
- `custo_aviamentos_total`: instantâneo do custo dos aviamentos baixados no envio, pelo
  custo médio do dia. É a parcela de aviamento do CMV. Mesmo motivo do preço do kg na linha
  de enfesto: o custo médio muda a cada nota de compra, e sem o instantâneo o custo de uma
  remessa antiga mudaria sozinho.
- `id_despesa`: a despesa gerada no retorno, para não lançar duas vezes e para rastrear.

Todas nulas, e **sem preenchimento retroativo**. As cinco remessas da base de produção não
têm valor por peça registrado em lugar nenhum — inventar um valor "médio de mercado" aqui
colocaria no DRE um custo que ninguém combinou. O CMV de novembro de 2026 fica marcado como
incompleto, que é a informação verdadeira; a partir do primeiro envio com valor, fecha.
"""
from alembic import op
import sqlalchemy as sa

revision = "20261129_017_custo_da_remessa"
down_revision = "20261129_016_faccao_prazo_bloqueio"
branch_labels = None
depends_on = None

TABELA = "camisetas_costura_faccoes"
TABELA_DESPESAS = "camisetas_despesas"
COLUNA_DESPESA = "id_despesa"
FK_REMESSA_DESPESA = "fk_costura_despesa"
COLUNAS_NOVAS = (
    ("valor_por_peca", sa.Numeric(precision=12, scale=2)),
    ("custo_aviamentos_total", sa.Numeric(precision=12, scale=2)),
    (COLUNA_DESPESA, sa.Integer()),
)


def _tabelas() -> set:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _colunas(tabela: str) -> set:
    insp = sa.inspect(op.get_bind())
    if tabela not in set(insp.get_table_names()):
        return set()
    return {coluna["name"] for coluna in insp.get_columns(tabela)}


def _tem_fk(tabela: str, coluna: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return any(coluna in (fk.get("constrained_columns") or []) for fk in insp.get_foreign_keys(tabela))


def upgrade() -> None:
    if TABELA not in _tabelas():
        return
    existentes = _colunas(TABELA)
    for nome, tipo in COLUNAS_NOVAS:
        if nome not in existentes:
            op.add_column(TABELA, sa.Column(nome, tipo, nullable=True))
    # Em lote, como na 016: o SQLite não acrescenta chave estrangeira a tabela existente.
    if TABELA_DESPESAS in _tabelas() and not _tem_fk(TABELA, COLUNA_DESPESA):
        with op.batch_alter_table(TABELA) as lote:
            lote.create_foreign_key(
                FK_REMESSA_DESPESA, TABELA_DESPESAS, [COLUNA_DESPESA], ["id_despesa"], ondelete="SET NULL",
            )


def downgrade() -> None:
    if TABELA not in _tabelas():
        return
    existentes = _colunas(TABELA)
    nomes = [nome for nome, _ in COLUNAS_NOVAS if nome in existentes]
    if not nomes:
        return
    # A restrição sai antes da coluna que ela cita, senão o SQLite recusa o drop.
    with op.batch_alter_table(TABELA) as lote:
        if COLUNA_DESPESA in existentes and _tem_fk(TABELA, COLUNA_DESPESA):
            lote.drop_constraint(FK_REMESSA_DESPESA, type_="foreignkey")
        for nome in nomes:
            lote.drop_column(nome)
