"""Faixa válida nos campos numéricos que alimentam os indicadores.

Um erro de digitação aqui não para o sistema: entra no KPI. R$ 4,00/kg num rolo de malha
que custa R$ 40,00 domina o card de valor investido; 12.500 kg num enfesto que tem 12,5
corrompe o rendimento em peças/kg, que é o indicador principal. O schema é a última
fronteira antes do banco, e até agora só o peso tinha piso.
"""
from decimal import Decimal

from app.schemas.camisetas_sku import PESO_ENFESTO_MAXIMO_KG
from tests.fabricas import criar_cor, criar_insumo, criar_modelo_com_grade


def _corpo_insumo(**campos):
    return {
        "codigo": "MALHA-FAIXA",
        "categoria": "ROLO_TECIDO",
        "tipo_malha_ou_aviamento": "Meia Malha 30.1 Penteada",
        "unidade_medida": "kg",
        "saldo_atual": "10.000",
        "estoque_minimo": "5.000",
        "preco_custo_medio": "40.00",
        **campos,
    }


def test_cadastro_dentro_da_faixa_continua_passando(client, db):
    assert client.post("/camisetas/insumos/", json=_corpo_insumo()).status_code == 201


def test_custo_negativo_e_recusado(client, db):
    assert client.post("/camisetas/insumos/", json=_corpo_insumo(preco_custo_medio="-1.00")).status_code == 422


def test_saldo_inicial_negativo_e_recusado(client, db):
    assert client.post("/camisetas/insumos/", json=_corpo_insumo(saldo_atual="-1.000")).status_code == 422


def test_estoque_minimo_negativo_e_recusado(client, db):
    assert client.post("/camisetas/insumos/", json=_corpo_insumo(estoque_minimo="-1.000")).status_code == 422


def _abrir_op(client, db, peso):
    modelo = criar_modelo_com_grade(db)
    cor = criar_cor(db)
    malha = criar_insumo(db, saldo="99999.000", cor=cor)
    return client.post("/camisetas/ordens/", json={
        "id_modelo": modelo.id_modelo,
        "cores": [{"id_cor": cor.id_cor, "id_insumo_tecido": malha.id_insumo, "peso_kg": peso}],
    })


def test_peso_de_enfesto_acima_do_limite_e_recusado(client, db):
    """12.500 digitado no lugar de 12,5: o rolo de malha não existe nesse peso."""
    resposta = _abrir_op(client, db, "12500.000")

    assert resposta.status_code == 422, resposta.text


def test_peso_no_limite_e_aceito(client, db):
    resposta = _abrir_op(client, db, str(PESO_ENFESTO_MAXIMO_KG))

    assert resposta.status_code == 201, resposta.text


def test_limite_de_peso_cobre_o_enfesto_real_mais_pesado(client, db):
    """Guarda-corpo do próprio limite: 80 kg de uma cor só já aconteceu na operação."""
    assert PESO_ENFESTO_MAXIMO_KG > Decimal("80")
