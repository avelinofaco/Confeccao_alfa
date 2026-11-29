"""Instantâneo do consumo e do preço na OP, e um só campo para o consumo de malha.

Dois defeitos ligados:

**A previsão da OP era irreproduzível.** `abrir_op` lia `modelo.consumo_tecido_kg` e
gravava apenas o resultado em `pecas_planejadas`. Mudado o parâmetro do modelo — e na base
real ele mudou, de 0,180 para 0,200 kg/peça em 25/11 — não havia como saber com que número
uma OP antiga foi planejada. O mesmo valia para o preço do kg: a malha sai do estoque pelo
custo médio corrente e nada ficava guardado, então o custo de uma OP mudava sozinho a cada
nota de compra nova.

**Dois campos para o mesmo parâmetro.** `modelo.consumo_tecido_kg` mandava no cálculo e a
linha de malha da ficha técnica era editável, aparecia na tela e era ignorada por todo o
código. As duas podiam divergir sem aviso — e divergiam na base real: ficha 0,1800 contra
consumo 0,2000. Agora o modelo é a autoridade e a linha da ficha o acompanha nos dois
sentidos de escrita.
"""
from decimal import Decimal

import pytest

from app.models.camisetas import CamisetaFichaTecnica, CamisetaModelo
from app.services.camisetas.consumo import (
    custo_da_malha,
    e_item_de_malha,
    intervalo_de_consumo_inferido,
)
from tests.fabricas import (
    criar_cor,
    criar_entrada,
    criar_insumo,
    criar_item_ficha,
    criar_modelo_com_grade,
    criar_op_cortada,
)


@pytest.fixture()
def cenario(db):
    modelo = criar_modelo_com_grade(db, consumo_kg="0.2000")
    preto = criar_cor(db, nome="Preto")
    rolo = criar_insumo(db, codigo="MALHA-01", saldo="100.000", custo="40.00", cor=preto)
    return modelo, preto, rolo


def _abrir(client, modelo, linhas):
    resposta = client.post("/camisetas/ordens/", json={
        "id_modelo": modelo.id_modelo,
        "cores": [{"id_cor": c.id_cor, "id_insumo_tecido": r.id_insumo, "peso_kg": p} for c, r, p in linhas],
    })
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


# ----------------- instantâneo do consumo (item 2.1) -----------------

def test_abrir_op_grava_o_consumo_teorico_do_momento(client, db, cenario):
    modelo, preto, rolo = cenario

    corpo = _abrir(client, modelo, [(preto, rolo, "20.000")])

    assert Decimal(corpo["consumo_teorico_kg_peca"]) == Decimal("0.2000")
    assert corpo["pecas_planejadas"] == 100


def test_mudar_o_parametro_do_modelo_nao_mexe_na_op_ja_aberta(client, db, cenario):
    modelo, preto, rolo = cenario
    corpo = _abrir(client, modelo, [(preto, rolo, "20.000")])

    editado = client.put(f"/camisetas/modelos/{modelo.id_modelo}", json={
        "nome_modelo": modelo.nome_modelo, "consumo_tecido_kg": "0.1800",
    })
    assert editado.status_code == 200, editado.text

    depois = next(o for o in client.get("/camisetas/ordens/").json() if o["id_op"] == corpo["id_op"])
    assert Decimal(depois["consumo_teorico_kg_peca"]) == Decimal("0.2000")
    assert depois["pecas_planejadas"] == 100


def test_abrir_op_grava_o_preco_do_kg_de_cada_rolo(client, db, cenario):
    modelo, preto, rolo_preto = cenario
    branco = criar_cor(db, nome="Branco", hex="#FFFFFF")
    rolo_branco = criar_insumo(db, codigo="MALHA-06", saldo="100.000", custo="52.50", cor=branco)

    corpo = _abrir(client, modelo, [(preto, rolo_preto, "20.000"), (branco, rolo_branco, "10.000")])

    precos = {linha["codigo_tecido"]: Decimal(linha["preco_kg_no_momento"]) for linha in corpo["cores"]}
    assert precos == {"MALHA-01": Decimal("40.00"), "MALHA-06": Decimal("52.50")}


def test_custo_da_malha_soma_o_peso_vezes_o_preco_de_cada_linha(client, db, cenario):
    modelo, preto, rolo_preto = cenario
    branco = criar_cor(db, nome="Branco", hex="#FFFFFF")
    rolo_branco = criar_insumo(db, codigo="MALHA-06", saldo="100.000", custo="52.50", cor=branco)

    corpo = _abrir(client, modelo, [(preto, rolo_preto, "20.000"), (branco, rolo_branco, "10.000")])

    # 20 × 40,00 + 10 × 52,50
    assert Decimal(corpo["custo_malha_total"]) == Decimal("1325.00")


def test_nota_de_compra_posterior_nao_muda_o_custo_da_op(client, db, cenario):
    """O custo médio do rolo muda com a nota nova; o da OP já fechada, não."""
    modelo, preto, rolo = cenario
    corpo = _abrir(client, modelo, [(preto, rolo, "20.000")])

    entrada = client.post("/camisetas/insumos/entrada/", json={
        "id_insumo": rolo.id_insumo, "quantidade": "100.000", "valor_total": "9000.00",
        "numero_nota_fiscal": "NF-999",
    })
    assert entrada.status_code == 201, entrada.text

    depois = next(o for o in client.get("/camisetas/ordens/").json() if o["id_op"] == corpo["id_op"])
    assert Decimal(depois["custo_malha_total"]) == Decimal("800.00")
    assert Decimal(depois["cores"][0]["preco_kg_no_momento"]) == Decimal("40.00")


def test_custo_fica_nulo_quando_alguma_linha_nao_tem_preco_gravado(db, cenario):
    """Metade do custo apresentado como total é pior do que nenhum número."""
    modelo, preto, rolo = cenario
    op = criar_op_cortada(db, modelo, tecido=rolo, peso="20.000", pecas=100)

    assert custo_da_malha(op) is None


# ----------------- consumo inferido das OPs antigas -----------------

def test_op_sem_instantaneo_devolve_o_intervalo_inferido(client, db, cenario):
    """`pecas_planejadas` usa `int()`, que trunca: a reconstrução dá intervalo, não valor.

    140 kg e 700 peças previstas significam consumo entre 0,19972 (exclusive) e 0,20000
    (inclusive) kg/peça. Apresentar "0,200" seria inventar precisão que o dado não tem.
    """
    modelo, _, rolo = cenario
    op = criar_op_cortada(db, modelo, tecido=rolo, peso="140.000", pecas=700)

    minimo, maximo = intervalo_de_consumo_inferido(op.peso_malha_enviado_kg, op.pecas_planejadas)

    assert (minimo, maximo) == (Decimal("0.19972"), Decimal("0.20000"))


def test_sem_pecas_previstas_nao_ha_o_que_inferir(db, cenario):
    modelo, _, rolo = cenario
    op = criar_op_cortada(db, modelo, tecido=rolo, peso="20.000", pecas=100)
    op.pecas_planejadas = None

    assert intervalo_de_consumo_inferido(op.peso_malha_enviado_kg, op.pecas_planejadas) is None


def test_resposta_da_op_antiga_traz_o_intervalo_e_nao_o_instantaneo(client, db, cenario):
    modelo, _, rolo = cenario
    criar_op_cortada(db, modelo, codigo="OP-ANTIGA", tecido=rolo, peso="140.000", pecas=700)

    corpo = next(o for o in client.get("/camisetas/ordens/").json() if o["codigo_op"] == "OP-ANTIGA")

    assert corpo["consumo_teorico_kg_peca"] is None
    assert Decimal(corpo["consumo_inferido_minimo"]) == Decimal("0.19972")
    assert Decimal(corpo["consumo_inferido_maximo"]) == Decimal("0.20000")


def test_op_com_instantaneo_nao_mostra_intervalo(client, db, cenario):
    modelo, preto, rolo = cenario

    corpo = _abrir(client, modelo, [(preto, rolo, "20.000")])

    assert corpo["consumo_inferido_minimo"] is None
    assert corpo["consumo_inferido_maximo"] is None


# ----------------- um só campo para o consumo de malha (lacuna L3) -----------------

def test_linha_de_malha_da_ficha_e_reconhecida_pela_categoria(db, cenario):
    """Quem decide é a categoria do insumo, não o texto que o usuário digitou no tipo."""
    modelo, _, rolo = cenario
    aviamento = criar_insumo(db, codigo="AV-01", categoria="AVIAMENTO", nome="Etiqueta", unidade="unidades")

    malha = criar_item_ficha(db, modelo, insumo=rolo, tipo="Tecido / Ribana", consumo="0.1800", unidade="kg")
    etiqueta = criar_item_ficha(db, modelo, insumo=aviamento, tipo="Tecido Principal", consumo="1.0000")

    assert e_item_de_malha(malha) is True
    assert e_item_de_malha(etiqueta) is False


def test_ficha_mostra_o_consumo_do_modelo_e_nao_o_valor_divergente(client, db, cenario):
    """O caso da base real: ficha 0,1800 contra consumo 0,2000, e a ficha na tela."""
    modelo, _, rolo = cenario
    criar_item_ficha(db, modelo, insumo=rolo, tipo="Tecido / Ribana", consumo="0.1800", unidade="kg")

    linhas = client.get("/camisetas/fichas/", params={"id_modelo": modelo.id_modelo}).json()
    malha = next(linha for linha in linhas if linha["id_insumo"] == rolo.id_insumo)

    assert Decimal(malha["consumo_unitario"]) == Decimal("0.2000")
    assert malha["definido_no_modelo"] is True


def test_editar_o_modelo_alinha_a_linha_de_malha_da_ficha(client, db, cenario):
    modelo, _, rolo = cenario
    item = criar_item_ficha(db, modelo, insumo=rolo, tipo="Tecido / Ribana", consumo="0.1800", unidade="kg")

    resposta = client.put(f"/camisetas/modelos/{modelo.id_modelo}", json={
        "nome_modelo": modelo.nome_modelo, "consumo_tecido_kg": "0.2100",
    })
    assert resposta.status_code == 200, resposta.text

    db.refresh(item)
    assert Decimal(item.consumo_unitario) == Decimal("0.2100")


def test_adicionar_malha_na_ficha_define_o_consumo_do_modelo(client, db, cenario):
    """Editar pela ficha tem de valer: senão o usuário digita e o sistema ignora."""
    modelo, _, rolo = cenario

    resposta = client.post("/camisetas/fichas/", json={
        "id_modelo": modelo.id_modelo, "id_insumo": rolo.id_insumo, "tipo_insumo": "Tecido / Ribana",
        "descricao_insumo": "Meia Malha 30.1", "consumo_unitario": "0.2200", "unidade_medida": "kg",
    })
    assert resposta.status_code == 201, resposta.text

    db.refresh(modelo)
    assert Decimal(modelo.consumo_tecido_kg) == Decimal("0.2200")
    assert Decimal(resposta.json()["consumo_unitario"]) == Decimal("0.2200")


def test_aviamento_na_ficha_nao_mexe_no_consumo_do_modelo(client, db, cenario):
    modelo, _, _ = cenario
    aviamento = criar_insumo(db, codigo="AV-01", categoria="AVIAMENTO", nome="Etiqueta", unidade="unidades")

    resposta = client.post("/camisetas/fichas/", json={
        "id_modelo": modelo.id_modelo, "id_insumo": aviamento.id_insumo, "tipo_insumo": "Etiqueta",
        "descricao_insumo": "Etiqueta Composição", "consumo_unitario": "1.0000", "unidade_medida": "unidades",
    })
    assert resposta.status_code == 201, resposta.text

    db.refresh(modelo)
    assert Decimal(modelo.consumo_tecido_kg) == Decimal("0.2000")
    assert resposta.json()["definido_no_modelo"] is False


def test_duas_malhas_na_ficha_ficam_com_o_mesmo_consumo(client, db, cenario):
    """Modelo com malha e ribana: as duas linhas são malha e seguem o mesmo parâmetro."""
    modelo, _, rolo = cenario
    ribana = criar_insumo(db, codigo="MALHA-RIB", nome="Ribana 30.1", saldo="10.000", custo="45.00")
    criar_item_ficha(db, modelo, insumo=rolo, tipo="Tecido / Ribana", consumo="0.1800", unidade="kg")
    criar_item_ficha(db, modelo, insumo=ribana, tipo="Ribana", consumo="0.0200", unidade="kg")

    client.put(f"/camisetas/modelos/{modelo.id_modelo}", json={
        "nome_modelo": modelo.nome_modelo, "consumo_tecido_kg": "0.1900",
    })

    consumos = [
        Decimal(item.consumo_unitario)
        for item in db.query(CamisetaFichaTecnica).filter_by(id_modelo=modelo.id_modelo).all()
    ]
    assert consumos == [Decimal("0.1900"), Decimal("0.1900")]


def test_consumo_do_modelo_nao_depende_de_ter_ficha(client, db):
    """Modelo sem ficha técnica continua funcionando: a autoridade é o campo do modelo."""
    modelo = criar_modelo_com_grade(db, consumo_kg="0.2000")

    client.put(f"/camisetas/modelos/{modelo.id_modelo}", json={
        "nome_modelo": modelo.nome_modelo, "consumo_tecido_kg": "0.1700",
    })

    assert Decimal(db.get(CamisetaModelo, modelo.id_modelo).consumo_tecido_kg) == Decimal("0.1700")


def test_entrada_de_malha_nao_e_afetada_pela_sincronizacao(client, db, cenario):
    """Guarda-chuva: a sincronização mexe na ficha, nunca no saldo nem no custo do rolo."""
    modelo, _, rolo = cenario
    criar_item_ficha(db, modelo, insumo=rolo, tipo="Tecido / Ribana", consumo="0.1800", unidade="kg")
    criar_entrada(db, rolo, quantidade="10.000", valor="400.00")

    client.put(f"/camisetas/modelos/{modelo.id_modelo}", json={
        "nome_modelo": modelo.nome_modelo, "consumo_tecido_kg": "0.1900",
    })

    db.refresh(rolo)
    assert Decimal(rolo.saldo_atual) == Decimal("100.000")
    assert Decimal(rolo.preco_custo_medio) == Decimal("40.00")


def test_adicionar_segunda_malha_alinha_a_primeira(client, db, cenario):
    """Pela API: a linha que já existia acompanha o número que acabou de ser digitado."""
    modelo, _, rolo = cenario
    ribana = criar_insumo(db, codigo="MALHA-RIB", nome="Ribana 30.1", saldo="10.000", custo="45.00")
    antiga = criar_item_ficha(db, modelo, insumo=rolo, tipo="Tecido / Ribana", consumo="0.1800", unidade="kg")

    resposta = client.post("/camisetas/fichas/", json={
        "id_modelo": modelo.id_modelo, "id_insumo": ribana.id_insumo, "tipo_insumo": "Ribana",
        "descricao_insumo": "Ribana 30.1", "consumo_unitario": "0.2200", "unidade_medida": "kg",
    })
    assert resposta.status_code == 201, resposta.text

    db.refresh(antiga)
    db.refresh(modelo)
    assert Decimal(antiga.consumo_unitario) == Decimal("0.2200")
    assert Decimal(modelo.consumo_tecido_kg) == Decimal("0.2200")


def test_consumo_zero_na_ficha_e_recusado(client, db, cenario):
    """Zero zerava a necessidade daquele insumo no envio e na sugestão de compra, calado."""
    modelo, _, _ = cenario
    aviamento = criar_insumo(db, codigo="AV-01", categoria="AVIAMENTO", nome="Etiqueta", unidade="unidades")

    resposta = client.post("/camisetas/fichas/", json={
        "id_modelo": modelo.id_modelo, "id_insumo": aviamento.id_insumo, "tipo_insumo": "Etiqueta",
        "descricao_insumo": "Etiqueta", "consumo_unitario": "0", "unidade_medida": "unidades",
    })

    assert resposta.status_code == 422
