import os
import subprocess
import sys
from pathlib import Path

import sqlalchemy as sa

BACKEND = Path(__file__).resolve().parents[1]


def rodar_alembic(*args, url):
    ambiente = {**os.environ, "DATABASE_URL": url}
    resultado = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND, env=ambiente, capture_output=True, text=True,
    )
    assert resultado.returncode == 0, resultado.stderr


def tabelas(url):
    engine = sa.create_engine(url)
    try:
        return set(sa.inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_migracao_de_sequencias_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261110_003_sequencias", url=url)
    assert "sequencias_documentos" in tabelas(url)
    rodar_alembic("downgrade", "20261022_002_camisetas", url=url)
    assert "sequencias_documentos" not in tabelas(url)


def test_migracao_preenche_data_de_entrega(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261110_003_sequencias", url=url)
    engine = sa.create_engine(url)
    with engine.begin() as conexao:
        conexao.execute(sa.text(
            "INSERT INTO camisetas_modelos (id_modelo, nome_modelo, consumo_tecido_kg) VALUES (1, 'M', 0.18)"
        ))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_pedidos (id_pedido, codigo_pedido, nome_cliente, id_modelo, quantidade_total, "
            "prazo_entrega, valor_total, status_pedido, observacoes, atualizado_em) VALUES "
            "(1, 'PED-1', 'C', 1, 10, '2026-10-01', 100, 'Entregue', "
            "'obs\n[ENTREGA REALIZADA em 05/10/2026 | Recebido por: Ana]', '2026-10-07 10:00:00'), "
            "(2, 'PED-2', 'C', 1, 10, '2026-10-01', 100, 'Entregue', NULL, '2026-10-09 10:00:00'), "
            "(3, 'PED-3', 'C', 1, 10, '2026-10-01', 100, 'Aguardando Produção', NULL, '2026-10-09 10:00:00')"
        ))
    rodar_alembic("upgrade", "head", url=url)
    with engine.connect() as conexao:
        datas = dict(conexao.execute(sa.text(
            "SELECT id_pedido, data_entrega_realizada FROM camisetas_pedidos"
        )).all())
    engine.dispose()
    assert str(datas[1]) == "2026-10-05"
    assert str(datas[2]) == "2026-10-09"
    assert datas[3] is None
    rodar_alembic("downgrade", "20261110_003_sequencias", url=url)


def test_migracao_cadastros_cria_clientes_e_grades(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261110_004_data_entrega", url=url)
    engine = sa.create_engine(url)
    with engine.begin() as conexao:
        conexao.execute(sa.text(
            "INSERT INTO camisetas_modelos (id_modelo, nome_modelo, consumo_tecido_kg, grade_disponivel) VALUES "
            "(1, 'Básica', 0.18, 'P, M, G, GG'), (2, 'Longa', 0.2, 'P, M, G, GG, XG'), (3, 'Polo', 0.2, NULL)"
        ))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_pedidos (id_pedido, codigo_pedido, nome_cliente, id_modelo, quantidade_total, "
            "prazo_entrega, valor_total) VALUES "
            "(1, 'A', 'Loja Beta', 1, 10, '2026-10-01', 100), "
            "(2, 'B', ' loja  beta ', 1, 10, '2026-10-01', 100), "
            "(3, 'C', 'Ateliê Sol', 1, 10, '2026-10-01', 100)"
        ))
    rodar_alembic("upgrade", "head", url=url)
    with engine.connect() as conexao:
        clientes = conexao.execute(sa.text(
            "SELECT nome, nome_busca FROM camisetas_clientes ORDER BY id_cliente")).all()
        pedidos = dict(conexao.execute(sa.text("SELECT id_pedido, id_cliente FROM camisetas_pedidos")).all())
        grades = dict(conexao.execute(sa.text("SELECT nome, id_grade FROM camisetas_grades")).all())
        modelos = dict(conexao.execute(sa.text("SELECT id_modelo, id_grade FROM camisetas_modelos")).all())
        tamanhos_xg = [linha[0] for linha in conexao.execute(sa.text(
            "SELECT t.rotulo FROM camisetas_grade_tamanhos t JOIN camisetas_grades g ON g.id_grade = t.id_grade "
            "WHERE g.nome = 'Grade (P, M, G, GG, XG)' ORDER BY t.ordem")).all()]
    engine.dispose()
    assert [tuple(c) for c in clientes] == [("Loja Beta", "loja beta"), ("Ateliê Sol", "atelie sol")]
    assert pedidos[1] == pedidos[2] != pedidos[3]
    assert set(grades) == {"Adulto (P, M, G, GG)", "Grade (P, M, G, GG, XG)"}
    assert modelos[1] == modelos[3] == grades["Adulto (P, M, G, GG)"]
    assert modelos[2] == grades["Grade (P, M, G, GG, XG)"]
    assert tamanhos_xg == ["P", "M", "G", "GG", "XG"]
    rodar_alembic("downgrade", "20261110_004_data_entrega", url=url)
    assert "camisetas_clientes" not in tabelas(url)


def test_migracao_estoque_sku_converte_pedidos_em_itens(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261110_005_cadastros", url=url)
    engine = sa.create_engine(url)
    with engine.begin() as conexao:
        conexao.execute(sa.text("INSERT INTO camisetas_grades (id_grade, nome, ativo) VALUES (1, 'Curta', 1)"))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_grade_tamanhos (id_tamanho, id_grade, rotulo, ordem) VALUES (1, 1, 'P', 1), (2, 1, 'M', 2)"
        ))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_modelos (id_modelo, nome_modelo, consumo_tecido_kg, grade_disponivel, id_grade) "
            "VALUES (1, 'Básica', 0.18, 'P, M', 1)"
        ))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_pedidos (id_pedido, codigo_pedido, nome_cliente, id_modelo, grade_p, grade_m, grade_g, "
            "grade_gg, quantidade_total, prazo_entrega, valor_total) VALUES (1, 'A', 'C', 1, 5, 0, 3, 0, 8, '2026-10-01', 100)"
        ))
    rodar_alembic("upgrade", "head", url=url)
    with engine.connect() as conexao:
        item = conexao.execute(sa.text(
            "SELECT id_item, id_modelo, id_cor FROM camisetas_pedido_itens WHERE id_pedido = 1")).one()
        quantidades = conexao.execute(sa.text(
            "SELECT t.rotulo, q.quantidade FROM camisetas_pedido_item_qtds q "
            "JOIN camisetas_grade_tamanhos t ON t.id_tamanho = q.id_tamanho WHERE q.id_item = :i ORDER BY t.ordem"),
            {"i": item.id_item}).all()
        rotulos = [r[0] for r in conexao.execute(sa.text(
            "SELECT rotulo FROM camisetas_grade_tamanhos WHERE id_grade = 1 ORDER BY ordem")).all()]
        texto = conexao.execute(sa.text("SELECT grade_disponivel FROM camisetas_modelos WHERE id_modelo = 1")).scalar_one()
    engine.dispose()
    assert (item.id_modelo, item.id_cor) == (1, None)
    assert [tuple(q) for q in quantidades] == [("P", 5), ("G", 3)]
    assert rotulos == ["P", "M", "G"]
    assert texto == "P, M, G"
    rodar_alembic("downgrade", "20261110_005_cadastros", url=url)
    assert "camisetas_variacoes" not in tabelas(url)
    assert "camisetas_pedido_itens" not in tabelas(url)


def test_migracao_estampas_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261116_007_estampas", url=url)
    assert "camisetas_estampas" in tabelas(url)
    rodar_alembic("downgrade", "20261110_006_estoque_sku", url=url)
    assert "camisetas_estampas" not in tabelas(url)


def test_migracao_pedido_item_estampa_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261116_008_pedido_item_estampa", url=url)
    engine = sa.create_engine(url)
    try:
        colunas = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_pedido_itens")}
    finally:
        engine.dispose()
    assert {"id_estampa", "posicao_estampa"}.issubset(colunas)
    rodar_alembic("downgrade", "20261116_007_estampas", url=url)
    engine = sa.create_engine(url)
    try:
        colunas_apos = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_pedido_itens")}
    finally:
        engine.dispose()
    assert "id_estampa" not in colunas_apos
    assert "posicao_estampa" not in colunas_apos


def test_migracao_portal_cliente_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261116_009_portal_cliente", url=url)
    engine = sa.create_engine(url)
    try:
        cols_ped = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_pedidos")}
        cols_cli = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_clientes")}
    finally:
        engine.dispose()
    assert {"token_aprovacao", "status_aprovacao_cliente", "observacao_cliente", "aprovado_pelo_cliente_em"}.issubset(cols_ped)
    assert "token_portal" in cols_cli

    rodar_alembic("downgrade", "20261116_008_pedido_item_estampa", url=url)
    engine = sa.create_engine(url)
    try:
        cols_ped_apos = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_pedidos")}
        cols_cli_apos = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_clientes")}
    finally:
        engine.dispose()
    assert "token_aprovacao" not in cols_ped_apos
    assert "token_portal" not in cols_cli_apos


def test_migracao_precificacao_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261116_010_precificacao", url=url)
    engine = sa.create_engine(url)
    try:
        cols_mod = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_modelos")}
        cols_item = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_pedido_itens")}
    finally:
        engine.dispose()
    assert {"preco_venda_lisa", "acrescimo_estampa"}.issubset(cols_mod)
    assert "preco_unitario" in cols_item

    rodar_alembic("downgrade", "20261116_009_portal_cliente", url=url)
    engine = sa.create_engine(url)
    try:
        cols_mod_apos = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_modelos")}
        cols_item_apos = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_pedido_itens")}
    finally:
        engine.dispose()
    assert "preco_venda_lisa" not in cols_mod_apos
    assert "preco_unitario" not in cols_item_apos


def test_migracao_producao_pedido_op_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261117_011_producao_pedido_op", url=url)
    engine = sa.create_engine(url)
    try:
        cols_op = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_ordens_producao")}
    finally:
        engine.dispose()
    assert "id_pedido" in cols_op

    rodar_alembic("downgrade", "20261116_010_precificacao", url=url)
    engine = sa.create_engine(url)
    try:
        cols_op_apos = {c["name"] for c in sa.inspect(engine).get_columns("camisetas_ordens_producao")}
    finally:
        engine.dispose()
    assert "id_pedido" not in cols_op_apos


def test_migracao_financeiro_despesas_recebimentos_sobe_e_desce(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "20261117_012_financeiro_despesas_recebimentos", url=url)
    engine = sa.create_engine(url)
    try:
        inspetor = sa.inspect(engine)
        assert "camisetas_despesas" in inspetor.get_table_names()
        cols_ped = {c["name"] for c in inspetor.get_columns("camisetas_pedidos")}
    finally:
        engine.dispose()
    assert {"status_pagamento", "data_pagamento"}.issubset(cols_ped)

    rodar_alembic("downgrade", "20261117_011_producao_pedido_op", url=url)
    engine = sa.create_engine(url)
    try:
        inspetor_apos = sa.inspect(engine)
        assert "camisetas_despesas" not in inspetor_apos.get_table_names()
        cols_ped_apos = {c["name"] for c in inspetor_apos.get_columns("camisetas_pedidos")}
    finally:
        engine.dispose()
    assert "status_pagamento" not in cols_ped_apos
    assert "data_pagamento" not in cols_ped_apos


def test_modelos_e_migracoes_estao_alinhados(tmp_path):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    rodar_alembic("upgrade", "head", url=url)
    rodar_alembic("check", url=url)


# ----------------- 013: acerto de contas do fluxo multi-contexto -----------------

ANTERIOR_A_013 = "20261117_012_financeiro_despesas_recebimentos"
TABELAS_DO_WORKFLOW = {"contextos_produto", "workflow_etapas", "apontamentos_etapa_workflow"}


def _rodar_create_all(url):
    """Reproduz o que o `main.py` faz no boot: cria as tabelas que faltam, e só isso.

    `create_all` nunca adiciona coluna a tabela que já existe — é daí que vem o estado
    misto do banco de produção que a migração 013 precisa tolerar.
    """
    codigo = (
        "import sys; sys.path.insert(0, '.');"
        "import app.main;"
        "from app.database import Base, engine;"
        "Base.metadata.create_all(bind=engine)"
    )
    resultado = subprocess.run(
        [sys.executable, "-I", "-c", codigo],
        cwd=BACKEND, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True,
    )
    assert resultado.returncode == 0, resultado.stderr


def test_013_cria_as_tabelas_do_workflow_em_banco_novo(tmp_path):
    url = f"sqlite:///{tmp_path / 'novo.db'}"
    rodar_alembic("upgrade", ANTERIOR_A_013, url=url)
    assert not (TABELAS_DO_WORKFLOW & tabelas(url))

    rodar_alembic("upgrade", "head", url=url)

    assert TABELAS_DO_WORKFLOW.issubset(tabelas(url))


def test_013_roda_sobre_banco_que_create_all_ja_tocou(tmp_path):
    """O cenário de produção: as tabelas já existem, as colunas novas não.

    Sem as guardas da 013 isto quebraria em "table already exists" no primeiro deploy
    que rodasse as migrações.
    """
    url = f"sqlite:///{tmp_path / 'producao.db'}"
    rodar_alembic("upgrade", ANTERIOR_A_013, url=url)
    _rodar_create_all(url)
    assert TABELAS_DO_WORKFLOW.issubset(tabelas(url)), "create_all deveria ter criado as tabelas"

    rodar_alembic("upgrade", "head", url=url)

    rodar_alembic("check", url=url)


def test_013_vai_e_volta_sem_deixar_resto(tmp_path):
    url = f"sqlite:///{tmp_path / 'ciclo.db'}"
    rodar_alembic("upgrade", "head", url=url)

    rodar_alembic("downgrade", ANTERIOR_A_013, url=url)
    assert not (TABELAS_DO_WORKFLOW & tabelas(url))

    rodar_alembic("upgrade", "head", url=url)
    rodar_alembic("check", url=url)


ANTERIOR_A_015 = "20261126_014_embalagem_compra_insumo"


def colunas(url, tabela):
    engine = sa.create_engine(url)
    try:
        return {coluna["name"] for coluna in sa.inspect(engine).get_columns(tabela)}
    finally:
        engine.dispose()


def test_015_alinha_a_linha_de_malha_da_ficha_ao_consumo_do_modelo(tmp_path):
    """O caso da base de produção: ficha 0,1800 contra `consumo_tecido_kg` 0,2000.

    Fica o valor do modelo, que é o que o cálculo sempre usou — é com ele que as OPs
    foram planejadas. O aviamento não é tocado: lá o consumo da ficha é a única fonte.
    """
    url = f"sqlite:///{tmp_path / 'ficha.db'}"
    rodar_alembic("upgrade", ANTERIOR_A_015, url=url)
    engine = sa.create_engine(url)
    with engine.begin() as conexao:
        conexao.execute(sa.text(
            "INSERT INTO camisetas_modelos (id_modelo, nome_modelo, consumo_tecido_kg) VALUES (1, 'Básica', 0.2000)"
        ))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_insumos (id_insumo, codigo, categoria, tipo_malha_ou_aviamento, unidade_medida) "
            "VALUES (1, 'MALHA-01', 'ROLO_TECIDO', 'Meia Malha 30.1', 'kg'), "
            "(2, 'AV-ETIQ-01', 'AVIAMENTO', 'Etiqueta Cetim', 'unidades')"
        ))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_fichas_tecnicas (id_ficha, id_modelo, id_insumo, tipo_insumo, descricao_insumo, "
            "consumo_unitario, unidade_medida) VALUES "
            "(1, 1, 1, 'Tecido / Ribana', 'Meia Malha 30.1', 0.1800, 'kg'), "
            "(2, 1, 2, 'Etiqueta', 'Etiqueta Cetim', 1.0000, 'unidades')"
        ))
    engine.dispose()

    rodar_alembic("upgrade", "head", url=url)

    engine = sa.create_engine(url)
    with engine.connect() as conexao:
        consumos = dict(conexao.execute(sa.text(
            "SELECT id_ficha, consumo_unitario FROM camisetas_fichas_tecnicas ORDER BY id_ficha")).all())
    engine.dispose()
    assert float(consumos[1]) == 0.2000, "a linha de malha deveria seguir o consumo do modelo"
    assert float(consumos[2]) == 1.0000, "o aviamento não deveria ser tocado"


def test_015_vai_e_volta_com_as_colunas_do_instantaneo(tmp_path):
    url = f"sqlite:///{tmp_path / 'instantaneo.db'}"
    rodar_alembic("upgrade", ANTERIOR_A_015, url=url)
    assert "consumo_teorico_kg_peca" not in colunas(url, "camisetas_ordens_producao")

    rodar_alembic("upgrade", "head", url=url)
    assert "consumo_teorico_kg_peca" in colunas(url, "camisetas_ordens_producao")
    assert "preco_kg_no_momento" in colunas(url, "camisetas_op_cores")

    rodar_alembic("downgrade", ANTERIOR_A_015, url=url)
    assert "consumo_teorico_kg_peca" not in colunas(url, "camisetas_ordens_producao")
    assert "preco_kg_no_momento" not in colunas(url, "camisetas_op_cores")

    rodar_alembic("upgrade", "head", url=url)
    rodar_alembic("check", url=url)


ANTERIOR_A_017 = "20261129_016_faccao_prazo_bloqueio"
COLUNAS_DO_CUSTO = {"valor_por_peca", "custo_aviamentos_total", "id_despesa"}


def test_017_vai_e_volta_com_as_colunas_de_custo_da_remessa(tmp_path):
    url = f"sqlite:///{tmp_path / 'custo.db'}"
    rodar_alembic("upgrade", ANTERIOR_A_017, url=url)
    assert not (COLUNAS_DO_CUSTO & colunas(url, "camisetas_costura_faccoes"))

    rodar_alembic("upgrade", "head", url=url)
    assert COLUNAS_DO_CUSTO.issubset(colunas(url, "camisetas_costura_faccoes"))

    rodar_alembic("downgrade", ANTERIOR_A_017, url=url)
    assert not (COLUNAS_DO_CUSTO & colunas(url, "camisetas_costura_faccoes"))

    rodar_alembic("upgrade", "head", url=url)
    rodar_alembic("check", url=url)


def test_017_nao_inventa_valor_para_remessa_antiga(tmp_path):
    """Sem valor combinado, a coluna fica nula: o CMV do mês diz "incompleto", e isso é a
    informação verdadeira. Preencher com um valor de mercado colocaria no DRE um custo que
    ninguém acertou com a facção."""
    url = f"sqlite:///{tmp_path / 'custo_antigo.db'}"
    rodar_alembic("upgrade", ANTERIOR_A_017, url=url)
    engine = sa.create_engine(url)
    with engine.begin() as conexao:
        conexao.execute(sa.text(
            "INSERT INTO camisetas_modelos (id_modelo, nome_modelo, consumo_tecido_kg) VALUES (1, 'M', 0.18)"))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_ordens_producao (id_op, codigo_op, id_modelo, peso_malha_enviado_kg) "
            "VALUES (1, 'OP-1', 1, 20)"))
        conexao.execute(sa.text(
            "INSERT INTO camisetas_costura_faccoes (id_costura, id_op, nome_faccao, quantidade_enviada) "
            "VALUES (1, 1, 'Oficina Antiga', 100)"))
    engine.dispose()

    rodar_alembic("upgrade", "head", url=url)

    engine = sa.create_engine(url)
    with engine.connect() as conexao:
        linha = conexao.execute(sa.text(
            "SELECT valor_por_peca, custo_aviamentos_total, id_despesa FROM camisetas_costura_faccoes")).one()
    engine.dispose()
    assert tuple(linha) == (None, None, None)
