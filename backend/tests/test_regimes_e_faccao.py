"""Despesa de facção, e o resultado do mês em dois regimes.

**A despesa de facção não tinha de onde nascer.** `CamisetaCosturaFaccao` não guardava valor
nenhum, e nada em `costura.py` criava despesa — então `total_despesas_operacionais` ficava em
zero e a crítica do trabalho ("calcula custo sem incluir a mão de obra") valia igualmente
para o cenário automatizado. Agora a remessa tem valor por peça e o retorno gera a despesa.

**O resultado do mês misturava dois regimes.** `gasto_materiais` são as **compras** do mês —
caixa — e entrava na linha de lucro como se fosse custo do período. Em novembro de 2026 isso
produz R$ 15.728 de faturamento contra R$ 32.925 de compras: prejuízo de R$ 17.197 num mês
em que a produção foi vendida com margem. Metade daquele estoque está no galpão.

Agora são duas apurações com nomes próprios:

- **caixa**: o que entrou menos o que saiu, no mês.
- **competência**: faturamento por entrega menos o **CMV do consumo efetivo** (malha
  enfestada, aviamento baixado e facção do mês) menos as despesas operacionais.

O CMV usa os instantâneos de preço. Mês sem instantâneo em alguma OP devolve o CMV marcado
como **incompleto**, com a contagem — número parcial apresentado como apuração é pior do que
nenhum.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.camisetas import CamisetaDespesa, CamisetaOrdemProducao
from app.services.camisetas.regimes import cmv_do_mes, resultado_por_regime
from tests.fabricas import (
    criar_cor,
    criar_entrada,
    criar_insumo,
    criar_item_ficha,
    criar_modelo_com_grade,
    criar_pedido,
    tamanho,
)

MES = "2026-11"
DIA = date(2026, 11, 10)
MOMENTO = datetime(2026, 11, 10, 13, 0, tzinfo=timezone.utc)


@pytest.fixture()
def cenario(db):
    """Modelo com malha e etiqueta, mais a cor usada no enfesto."""
    modelo = criar_modelo_com_grade(db, consumo_kg="0.2000")
    preto = criar_cor(db)
    rolo = criar_insumo(db, codigo="MALHA-01", saldo="200.000", custo="40.00", cor=preto)
    etiqueta = criar_insumo(db, codigo="AV-ETIQ-01", categoria="AVIAMENTO", nome="Etiqueta",
                            unidade="unidades", saldo="1000", custo="0.12")
    criar_item_ficha(db, modelo, etiqueta, tipo="Etiqueta", consumo="1.0000")
    return modelo, preto, rolo, etiqueta


def _abrir_op(client, modelo, cor, rolo, peso="20.000"):
    resposta = client.post("/camisetas/ordens/", json={
        "id_modelo": modelo.id_modelo,
        "cores": [{"id_cor": cor.id_cor, "id_insumo_tecido": rolo.id_insumo, "peso_kg": peso}],
    })
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def _cortar(client, op, modelo, cor, quantidade=100):
    resposta = client.put(f"/camisetas/ordens/{op['id_op']}/finalizar-corte", json={
        "cortes": [{"id_cor": cor.id_cor, "id_tamanho": tamanho(modelo, "M").id_tamanho, "quantidade": quantidade}],
    })
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def _enviar(client, op, **extra):
    resposta = client.post("/camisetas/costura/enviar", json={
        "id_op": op["id_op"], "nome_faccao": "Oficina Maria",
        "itens": [{"id_variacao": c["id_variacao"], "quantidade": c["cortado"]} for c in op["cortes"]],
        **extra,
    })
    return resposta


def _retornar(client, modelo, cor, id_costura, quantidade=100, **extra):
    return client.put(f"/camisetas/costura/{id_costura}/retornar", json={
        "itens": [{"id_cor": cor.id_cor, "id_tamanho": tamanho(modelo, "M").id_tamanho, "quantidade": quantidade}],
        "confirmar_retorno_imediato": True,
        **extra,
    })


# ----------------- item 2.6: a despesa de facção -----------------

def test_retorno_gera_despesa_de_faccao_pelo_que_voltou(client, db, cenario):
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    remessa = _enviar(client, op, valor_por_peca="2.50").json()

    _retornar(client, modelo, preto, remessa["id_costura"], quantidade=98)

    [despesa] = db.query(CamisetaDespesa).all()
    assert despesa.categoria == "FACCAO"
    # 98 peças aprovadas × R$ 2,50 — a facção cobra pelo que entregou, não pelo que recebeu.
    assert Decimal(despesa.valor) == Decimal("245.00")
    assert despesa.status_pagamento == "Pendente"
    assert "Oficina Maria" in despesa.descricao


def test_despesa_fica_no_mes_do_retorno(client, db, cenario):
    """Remessa que atravessa a virada do mês: o serviço foi concluído no mês do retorno."""
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    remessa = _enviar(client, op, valor_por_peca="2.00", data_envio="2026-10-28").json()

    _retornar(client, modelo, preto, remessa["id_costura"], data_retorno="2026-11-03")

    [despesa] = db.query(CamisetaDespesa).all()
    assert despesa.mes_ano == "2026-11"


def test_remessa_sem_valor_avisa_em_vez_de_lancar_zero(client, db, cenario):
    """Despesa de R$ 0,00 entraria calada no DRE e esconderia a mão de obra."""
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    remessa = _enviar(client, op).json()

    corpo = _retornar(client, modelo, preto, remessa["id_costura"]).json()

    assert db.query(CamisetaDespesa).count() == 0
    assert any("valor por peça" in aviso for aviso in corpo["avisos"])


def test_envio_guarda_o_custo_dos_aviamentos_do_dia(client, db, cenario):
    """Instantâneo, como o preço do kg: o custo médio muda com a próxima nota."""
    modelo, preto, rolo, etiqueta = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)

    remessa = _enviar(client, op, margem_seguranca_aviamentos_percentual="0").json()

    # 100 peças × 1 etiqueta × R$ 0,12
    assert Decimal(remessa["custo_aviamentos_total"]) == Decimal("12.00")
    criar_entrada(db, etiqueta, quantidade="100", valor="100.00")
    assert Decimal(remessa["custo_aviamentos_total"]) == Decimal("12.00")


def test_valor_por_peca_negativo_e_recusado(client, db, cenario):
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)

    assert _enviar(client, op, valor_por_peca="-1").status_code == 422


# ----------------- item 2.5: CMV e os dois regimes -----------------

def test_cmv_soma_malha_aviamento_e_faccao(client, db, cenario):
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    remessa = _enviar(client, op, margem_seguranca_aviamentos_percentual="0", valor_por_peca="2.00").json()
    _retornar(client, modelo, preto, remessa["id_costura"])

    cmv = cmv_do_mes(db, MES)

    assert cmv.malha == Decimal("800.00")        # 20 kg × R$ 40,00
    assert cmv.aviamentos == Decimal("12.00")    # 100 etiquetas × R$ 0,12
    assert cmv.faccao == Decimal("200.00")       # 100 peças × R$ 2,00
    assert cmv.total == Decimal("1012.00")
    assert cmv.completo is True


def test_op_sem_instantaneo_marca_o_cmv_como_incompleto(client, db, cenario):
    """OP aberta antes da coluna de preço existir: o mês não é apurável por competência."""
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    gravada = db.get(CamisetaOrdemProducao, op["id_op"])
    gravada.cores[0].preco_kg_no_momento = None  # como estão as OPs da base de produção
    db.commit()

    cmv = cmv_do_mes(db, MES)

    assert cmv.completo is False
    assert cmv.ops_sem_instantaneo == 1
    assert cmv.malha == Decimal("0.00")  # não inventa custo para o que não foi gravado


def test_caixa_e_competencia_dao_numeros_diferentes(client, db, cenario):
    """O ponto do item 2.5, com números pequenos: compra de estoque não é custo do mês.

    Compra de R$ 4.000 em malha, consumo de R$ 800 no enfesto, venda de R$ 3.000 entregue
    e recebida. Caixa vê prejuízo de R$ 1.000; competência vê lucro de R$ 2.200.
    """
    modelo, preto, rolo, _ = cenario
    criar_entrada(db, rolo, quantidade="100.000", valor="4000.00", data=MOMENTO)
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    remessa = _enviar(client, op, margem_seguranca_aviamentos_percentual="0").json()
    _retornar(client, modelo, preto, remessa["id_costura"])
    pedido = criar_pedido(db, modelo, codigo="PED-R-1", valor="3000.00", status="Entregue",
                          data_entrega_realizada=DIA)
    pedido.status_pagamento = "Pago"
    pedido.data_pagamento = DIA
    db.commit()

    resultado = resultado_por_regime(db, MES)

    assert resultado.caixa_entradas == Decimal("3000.00")
    assert resultado.caixa_saidas == Decimal("4000.00")
    assert resultado.caixa_resultado == Decimal("-1000.00")
    assert resultado.competencia_receita == Decimal("3000.00")
    assert resultado.competencia_cmv == Decimal("812.00")   # malha 800 + etiqueta 12
    assert resultado.competencia_resultado == Decimal("2188.00")


def test_faccao_nao_entra_duas_vezes_no_resultado(client, db, cenario):
    """A despesa de facção está no CMV; somá-la outra vez nas operacionais dobraria o custo."""
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    remessa = _enviar(client, op, margem_seguranca_aviamentos_percentual="0", valor_por_peca="2.00").json()
    _retornar(client, modelo, preto, remessa["id_costura"])
    client.post("/camisetas/financeiro/despesas/", json={
        "mes_ano": MES, "categoria": "ALUGUEL", "descricao": "Aluguel do galpão",
        "valor": "1500.00", "status_pagamento": "Pago",
    })

    resultado = resultado_por_regime(db, MES)

    assert resultado.competencia_cmv == Decimal("1012.00")             # inclui os R$ 200 da facção
    assert resultado.competencia_despesas == Decimal("1500.00")        # só o aluguel
    assert resultado.competencia_resultado == Decimal("-2512.00")      # sem receita no mês


def test_caixa_conta_pagamento_e_nao_entrega(client, db, cenario):
    """Pedido entregue em novembro e pago em dezembro: competência em novembro, caixa em dezembro."""
    modelo, _, _, _ = cenario
    pedido = criar_pedido(db, modelo, codigo="PED-R-2", valor="1000.00", status="Entregue",
                          data_entrega_realizada=DIA)
    pedido.status_pagamento = "Pago"
    pedido.data_pagamento = DIA + timedelta(days=25)  # 05/12
    db.commit()

    novembro = resultado_por_regime(db, MES)
    dezembro = resultado_por_regime(db, "2026-12")

    assert novembro.competencia_receita == Decimal("1000.00")
    assert novembro.caixa_entradas == Decimal("0.00")
    assert dezembro.caixa_entradas == Decimal("1000.00")
    assert dezembro.competencia_receita == Decimal("0.00")


def test_dre_traz_os_dois_regimes_e_o_aviso_do_cmv(client, db, cenario):
    modelo, preto, rolo, _ = cenario
    op = _cortar(client, _abrir_op(client, modelo, preto, rolo), modelo, preto)
    gravada = db.get(CamisetaOrdemProducao, op["id_op"])
    gravada.cores[0].preco_kg_no_momento = None
    db.commit()

    corpo = client.get("/camisetas/financeiro/dre/", params={"mes_ano": MES}).json()

    assert corpo["cmv_completo"] is False
    assert corpo["ops_sem_instantaneo"] == 1
    assert "caixa_resultado" in corpo
    assert "competencia_resultado" in corpo
    # O gasto com materiais continua existindo, agora rotulado como o que é: compras do mês.
    assert "gasto_materiais" in corpo
