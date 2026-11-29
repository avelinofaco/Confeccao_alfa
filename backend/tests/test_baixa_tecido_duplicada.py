"""A malha não pode ser baixada duas vezes: no enfesto e outra vez na remessa.

Caso real, achado na base de produção em 29/11/2026. MALHA-01 Preto:

    comprado           380,000 kg
    enfesto (OpCor)    -68,000 kg   ← baixa correta, em `abrir_op`
    ficha na remessa  -295,157 kg   ← 0,1800 x 1592 peças x 1,03, em `enviar_remessa`
    ficha na remessa    -3,430 kg   ← 0,0300 x 111 peças x 1,03 (outro modelo, mesma malha)
                      ------------
    saldo real          13,413 kg

A conta fecha na terceira casa, e o resíduo quebrado vem da margem de 3%. Resultado: o
gestor vê 13 kg de malha preta em "Estoque Crítico" quando o galpão tem ~312 kg.

Causa: `enviar_remessa` excluía da baixa de aviamentos só o item cujo `tipo_insumo` fosse
exatamente a string "Tecido Principal". Na operação real o item foi cadastrado como
"Tecido / Ribana", passou pelo filtro e a malha virou aviamento. A suíte não pegava porque
todos os testes anteriores cadastravam o tecido com o nome canônico.

Nome de tipo é texto livre digitado pelo usuário; `categoria` é campo controlado. A regra
passou a ser a categoria: malha sai no enfesto, aviamento sai na remessa.
"""
from decimal import Decimal

from tests.fabricas import criar_insumo, criar_item_ficha, criar_modelo, criar_op_cortada

PECAS = 100
MARGEM = "3"
SALDO_INICIAL_MALHA = "50.000"


def _cenario(db, tipo_do_item_de_malha):
    """Ficha com a malha cadastrada sob um nome de tipo qualquer, mais um aviamento."""
    modelo = criar_modelo(db, consumo_kg="0.1800")
    malha = criar_insumo(db, codigo="MALHA-01", saldo=SALDO_INICIAL_MALHA)
    etiqueta = criar_insumo(db, codigo="AV-ETIQ-01", categoria="AVIAMENTO", nome="Etiqueta",
                            unidade="unidades", saldo="500.000")
    criar_item_ficha(db, modelo, malha, tipo=tipo_do_item_de_malha, consumo="0.1800", unidade="kg")
    criar_item_ficha(db, modelo, etiqueta, tipo="Etiqueta", consumo="1.0000")
    op = criar_op_cortada(db, modelo, pecas=PECAS, tecido=malha)
    return op, malha, etiqueta


def _enviar(client, op):
    return client.post("/camisetas/costura/enviar", json={
        "id_op": op.id_op, "nome_faccao": "Facção Teste", "quantidade_enviada": PECAS,
        "margem_seguranca_aviamentos_percentual": MARGEM,
    })


def test_malha_na_ficha_com_outro_nome_de_tipo_nao_e_baixada(client, db):
    """"Tecido / Ribana" é o nome real usado em produção — e drenou 298 kg de malha."""
    op, malha, _ = _cenario(db, "Tecido / Ribana")

    assert _enviar(client, op).status_code == 201
    db.refresh(malha)

    assert Decimal(str(malha.saldo_atual)) == Decimal(SALDO_INICIAL_MALHA)


def test_nome_canonico_continua_fora_da_baixa(client, db):
    op, malha, _ = _cenario(db, "Tecido Principal")

    assert _enviar(client, op).status_code == 201
    db.refresh(malha)

    assert Decimal(str(malha.saldo_atual)) == Decimal(SALDO_INICIAL_MALHA)


def test_aviamento_continua_sendo_baixado_com_a_margem(client, db):
    """Guarda-corpo: a correção não pode desligar a baixa de aviamento junto."""
    op, _, etiqueta = _cenario(db, "Tecido / Ribana")

    assert _enviar(client, op).status_code == 201
    db.refresh(etiqueta)

    # 1 un x 100 peças x 1,03 = 103
    assert Decimal(str(etiqueta.saldo_atual)) == Decimal("500.000") - Decimal("103.000")


def test_estorno_da_remessa_nao_devolve_malha_que_nunca_saiu(client, db):
    """Simetria: `excluir_remessa` usa a mesma função, e creditaria malha inexistente."""
    op, malha, etiqueta = _cenario(db, "Tecido / Ribana")
    id_costura = _enviar(client, op).json()["id_costura"]

    assert client.delete(f"/camisetas/costura/{id_costura}").status_code == 204
    db.refresh(malha)
    db.refresh(etiqueta)

    assert Decimal(str(malha.saldo_atual)) == Decimal(SALDO_INICIAL_MALHA)
    assert Decimal(str(etiqueta.saldo_atual)) == Decimal("500.000")


def test_necessidades_ignoram_qualquer_rolo_de_tecido():
    """Teste de unidade da regra, sem passar pela API."""
    from types import SimpleNamespace

    from app.services.camisetas.estoque import calcular_necessidades

    def fake(categoria, id_insumo):
        return SimpleNamespace(id_insumo=id_insumo, codigo=f"X-{id_insumo}", categoria=categoria,
                               tipo_malha_ou_aviamento="X", unidade_medida="kg", saldo_atual=Decimal("10"))

    itens = [
        SimpleNamespace(insumo=fake("ROLO_TECIDO", 1), consumo_unitario=Decimal("0.18")),
        SimpleNamespace(insumo=fake("AVIAMENTO", 2), consumo_unitario=Decimal("1")),
    ]

    necessidades = calcular_necessidades(itens, 100, Decimal("3"))

    assert [n.insumo.id_insumo for n in necessidades] == [2]
