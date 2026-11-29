"""Estados de estoque no card do Dashboard: esgotado não é a mesma coisa que crítico.

O card contava num número só o item com saldo zero, que já está *em* ruptura, e o item
apenas abaixo do mínimo, que é o aviso preventivo — e chamava os dois de "abaixo do limite
de segurança". São estados diferentes e levam a decisões diferentes: um manda comprar hoje,
o outro manda programar a compra. Saldo negativo é um terceiro caso, e significa nota não
lançada, não falta de material.
"""
from tests.fabricas import criar_insumo


def _cards(client):
    return client.get("/camisetas/dashboard/").json()["cards"]


def test_banco_vazio_zera_todas_as_contagens(client, db):
    cards = _cards(client)

    assert cards["insumos_esgotados"] == 0
    assert cards["insumos_criticos"] == 0
    assert cards["insumos_saldo_negativo"] == 0
    assert cards["estoque_critico_quantidade"] == 0


def test_separa_esgotado_de_critico(client, db):
    criar_insumo(db, codigo="MALHA-ESGOTADA", saldo="0.000", minimo="10.000")
    criar_insumo(db, codigo="MALHA-CRITICA", saldo="5.000", minimo="10.000")
    criar_insumo(db, codigo="MALHA-NORMAL", saldo="50.000", minimo="10.000")

    cards = _cards(client)

    assert cards["insumos_esgotados"] == 1
    assert cards["insumos_criticos"] == 1
    # O total que pede atenção continua o mesmo número de antes: a mudança é só a quebra.
    assert cards["estoque_critico_quantidade"] == 2


def test_saldo_exatamente_no_minimo_e_critico_e_nao_esgotado(client, db):
    criar_insumo(db, codigo="MALHA-NO-LIMITE", saldo="10.000", minimo="10.000")

    cards = _cards(client)

    assert cards["insumos_criticos"] == 1
    assert cards["insumos_esgotados"] == 0


def test_saldo_negativo_tem_contagem_propria(client, db):
    criar_insumo(db, codigo="MALHA-NEGATIVA", saldo="-3.000", minimo="10.000")

    cards = _cards(client)

    assert cards["insumos_saldo_negativo"] == 1
    assert cards["insumos_esgotados"] == 0
    assert cards["insumos_criticos"] == 0
    assert cards["estoque_critico_quantidade"] == 1


def test_minimo_zero_com_saldo_positivo_e_normal(client, db):
    """Insumo sem mínimo definido e com saldo não é crítico — era o efeito colateral do `<=`."""
    criar_insumo(db, codigo="AV-SEM-MINIMO", categoria="AVIAMENTO", nome="Etiqueta",
                 unidade="unidades", saldo="500.000", minimo="0.000")

    cards = _cards(client)

    assert cards["insumos_criticos"] == 0
    assert cards["insumos_esgotados"] == 0
    assert cards["estoque_critico_quantidade"] == 0
