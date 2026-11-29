"""Facção como cadastro, prazo de retorno na remessa e log de bloqueios.

Revision ID: 20261129_016_faccao_prazo_bloqueio
Revises: 20261129_015_instantaneo_consumo
Create Date: 2026-11-29

Duas tabelas e duas colunas, mais o acerto de dados que liga o histórico ao cadastro novo.

`camisetas_faccoes` tira o nome da oficina de dentro da remessa. Era texto livre: "Joao" e
"João" eram parceiros distintos, e não havia como somar nada por oficina. `nome_busca` é
único (sem acento, minúsculo, espaços colapsados) — é o que impede o cadastro duplicado de
desfazer a consolidação.

`camisetas_bloqueios` guarda os eventos de saldo insuficiente, separando o que o sistema
impediu do que ele avisou e o gestor assumiu.

`camisetas_costura_faccoes` ganha `id_faccao` (ligação com o cadastro) e
`data_prevista_retorno` (o prazo prometido, que faltava para dizer se uma remessa atrasou).

**Acerto de dados:** cada `nome_faccao` distinto vira um cadastro, pelo nome normalizado, e
as remessas são religadas. Nomes equivalentes caem no mesmo cadastro — é por isso que a
normalização roda aqui, em Python, e não em SQL. Na base real existe "Isabel/Socorro", um
valor só para duas pessoas: fica **uma** facção, como recomendado, porque duas exigiriam
rateio da remessa, que ninguém quer manter à mão.

As guardas de existência seguem o padrão das migrações 013 a 015: o `create_all()` do
`main.py` pode ter criado tabela ou coluna antes de a migração rodar.
"""
import re
import unicodedata

from alembic import op
import sqlalchemy as sa

revision = "20261129_016_faccao_prazo_bloqueio"
down_revision = "20261129_015_instantaneo_consumo"
branch_labels = None
depends_on = None

TABELA_FACCOES = "camisetas_faccoes"
TABELA_BLOQUEIOS = "camisetas_bloqueios"
TABELA_REMESSAS = "camisetas_costura_faccoes"
COLUNA_FACCAO = "id_faccao"
COLUNA_PRAZO = "data_prevista_retorno"
FK_REMESSA_FACCAO = "fk_costura_faccao"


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


def _normalizar(nome: str) -> str:
    """Mesma regra de `app.services.documentos.normalizar_nome`, repetida de propósito.

    Migração não importa código da aplicação: o que a aplicação faz hoje pode mudar, e uma
    migração tem de continuar fazendo o que fez no dia em que rodou.
    """
    sem_acento = unicodedata.normalize("NFKD", nome or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def _criar_faccoes() -> None:
    op.create_table(
        TABELA_FACCOES,
        sa.Column("id_faccao", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(length=150), nullable=False),
        sa.Column("nome_busca", sa.String(length=150), nullable=False),
        sa.Column("telefone_whatsapp", sa.String(length=20), nullable=True),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(f"ix_{TABELA_FACCOES}_nome_busca", TABELA_FACCOES, ["nome_busca"], unique=True)
    op.create_index(f"ix_{TABELA_FACCOES}_id_faccao", TABELA_FACCOES, ["id_faccao"])


def _criar_bloqueios() -> None:
    op.create_table(
        TABELA_BLOQUEIOS,
        sa.Column("id_bloqueio", sa.Integer(), primary_key=True),
        sa.Column("momento", sa.DateTime(timezone=True), nullable=True),
        sa.Column("login_usuario", sa.String(length=60), nullable=True),
        sa.Column("operacao", sa.String(length=30), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("codigo_insumo", sa.String(length=30), nullable=True),
        sa.Column("descricao", sa.String(length=255), nullable=False),
        sa.Column("quantidade_necessaria", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("saldo_disponivel", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("id_op", sa.Integer(),
                  sa.ForeignKey("camisetas_ordens_producao.id_op", ondelete="SET NULL"), nullable=True),
    )
    op.create_index(f"ix_{TABELA_BLOQUEIOS}_momento", TABELA_BLOQUEIOS, ["momento"])
    op.create_index(f"ix_{TABELA_BLOQUEIOS}_id_bloqueio", TABELA_BLOQUEIOS, ["id_bloqueio"])


def _migrar_nomes_para_cadastro(conexao) -> None:
    nomes = [linha[0] for linha in conexao.execute(sa.text(
        f"SELECT DISTINCT nome_faccao FROM {TABELA_REMESSAS} WHERE nome_faccao IS NOT NULL"
    )).all()]
    ja_cadastradas = {
        linha[0]: linha[1]
        for linha in conexao.execute(sa.text(f"SELECT nome_busca, id_faccao FROM {TABELA_FACCOES}")).all()
    }
    for nome in nomes:
        exibicao = re.sub(r"\s+", " ", nome or "").strip()
        busca = _normalizar(exibicao)
        if not busca:
            continue
        if busca not in ja_cadastradas:
            conexao.execute(
                sa.text(f"INSERT INTO {TABELA_FACCOES} (nome, nome_busca, ativo) VALUES (:nome, :busca, true)"
                        if conexao.dialect.name != "sqlite" else
                        f"INSERT INTO {TABELA_FACCOES} (nome, nome_busca, ativo) VALUES (:nome, :busca, 1)"),
                {"nome": exibicao, "busca": busca},
            )
            ja_cadastradas[busca] = conexao.execute(
                sa.text(f"SELECT id_faccao FROM {TABELA_FACCOES} WHERE nome_busca = :busca"), {"busca": busca}
            ).scalar_one()
        conexao.execute(
            sa.text(f"UPDATE {TABELA_REMESSAS} SET id_faccao = :id WHERE nome_faccao = :nome AND id_faccao IS NULL"),
            {"id": ja_cadastradas[busca], "nome": nome},
        )


def upgrade() -> None:
    tabelas = _tabelas()
    if TABELA_FACCOES not in tabelas:
        _criar_faccoes()
    if TABELA_BLOQUEIOS not in tabelas:
        _criar_bloqueios()
    if TABELA_REMESSAS in _tabelas():
        colunas = _colunas(TABELA_REMESSAS)
        if COLUNA_FACCAO not in colunas:
            # Nula: a tabela tem remessas em produção, e a ligação com o cadastro é feita
            # pelo acerto de dados logo abaixo.
            op.add_column(TABELA_REMESSAS, sa.Column(COLUNA_FACCAO, sa.Integer(), nullable=True))
        if COLUNA_PRAZO not in colunas:
            op.add_column(TABELA_REMESSAS, sa.Column(COLUNA_PRAZO, sa.Date(), nullable=True))
        # A restrição entra em lote (`batch_alter_table`), como na 013: o SQLite não
        # acrescenta chave estrangeira a tabela existente sem recriá-la.
        if not _tem_fk(TABELA_REMESSAS, COLUNA_FACCAO):
            with op.batch_alter_table(TABELA_REMESSAS) as lote:
                lote.create_foreign_key(
                    FK_REMESSA_FACCAO, TABELA_FACCOES, [COLUNA_FACCAO], ["id_faccao"], ondelete="RESTRICT",
                )
        _migrar_nomes_para_cadastro(op.get_bind())


def _desfazer_colunas_da_remessa() -> None:
    """Em lote, e com a restrição saindo antes da coluna.

    O SQLite recusa derrubar uma coluna citada por chave estrangeira
    ("unknown column in foreign key definition").
    """
    if TABELA_REMESSAS not in _tabelas():
        return
    colunas = _colunas(TABELA_REMESSAS)
    if not (colunas & {COLUNA_PRAZO, COLUNA_FACCAO}):
        return
    with op.batch_alter_table(TABELA_REMESSAS) as lote:
        if COLUNA_FACCAO in colunas and _tem_fk(TABELA_REMESSAS, COLUNA_FACCAO):
            lote.drop_constraint(FK_REMESSA_FACCAO, type_="foreignkey")
        if COLUNA_PRAZO in colunas:
            lote.drop_column(COLUNA_PRAZO)
        if COLUNA_FACCAO in colunas:
            lote.drop_column(COLUNA_FACCAO)


def downgrade() -> None:
    _desfazer_colunas_da_remessa()
    tabelas = _tabelas()
    if TABELA_BLOQUEIOS in tabelas:
        op.drop_table(TABELA_BLOQUEIOS)
    if TABELA_FACCOES in tabelas:
        op.drop_table(TABELA_FACCOES)
