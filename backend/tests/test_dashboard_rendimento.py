"""Rendimento: agregado por massa, atribuído à malha certa, e comparado com o teórico.

Três defeitos do cálculo antigo, todos no mesmo trecho do Dashboard:

1. **Média de OPs em vez de agregado por massa.** `func.avg(rendimento_real_pecas_kg)` dá
   peso igual a uma OP de 18 kg e a uma de 140 kg. Na base real isso devolvia 5,30
   peças/kg, quando o agregado correto (1.703 ÷ 328,000) é 5,19.

2. **Tecido atribuído ao rolo errado.** O `join` usava `CamisetaOrdemProducao.id_insumo_tecido`,
   que recebe apenas o *primeiro* rolo do enfesto. Numa OP de sete cores, o rendimento
   inteiro era creditado a uma malha só. A base real tem 14 linhas de enfesto em 5 OPs.

3. **Teórico apresentado como apurado.** O card rotulava a média como "Rendimento Real
   Apurado", sem nenhum teórico ao lado e sem desvio.

O teórico sai de `pecas_planejadas`, que é gravado na abertura da OP. É a única base
reproduzível: o parâmetro do modelo muda com o tempo (na base real, o modelo 2 foi de
0,180 para 0,200 kg/peça em 25/11), e a previsão guardada preserva o que valia na época.
"""
from decimal import Decimal

import pytest

from app.services.camisetas.rendimento import apurar_rendimento
from tests.fabricas import (
    criar_cor,
    criar_insumo,
    criar_linha_de_enfesto,
    criar_modelo_com_grade,
    criar_op_cortada,
)


@pytest.fixture()
def modelo(db):
    return criar_modelo_com_grade(db, consumo_kg="0.2000")


def test_base_vazia_nao_inventa_numero(db):
    apuracao = apurar_rendimento(db)

    assert apuracao.rendimento_apurado is None
    assert apuracao.rendimento_teorico is None
    assert apuracao.desvio_percentual is None
    assert apuracao.por_malha == []
    assert apuracao.por_tipo == []


def test_agregado_pondera_pela_massa_e_nao_pela_contagem_de_ops(db, modelo):
    """OP pequena de alto rendimento não pode pesar o mesmo que OP grande de baixo."""
    preto, branco = criar_cor(db, nome="Preto"), criar_cor(db, nome="Branco")
    malha_p = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1", cor=preto)
    malha_b = criar_insumo(db, codigo="MALHA-06", nome="Meia Malha 30.1", cor=branco)

    pequena = criar_op_cortada(db, modelo, codigo="OP-P", pecas=100, peso="18.000")
    criar_linha_de_enfesto(db, pequena, preto, malha_p, peso="18.000", pecas=100)   # 5,56
    grande = criar_op_cortada(db, modelo, codigo="OP-G", pecas=735, peso="140.000")
    criar_linha_de_enfesto(db, grande, branco, malha_b, peso="140.000", pecas=735)  # 5,25

    apuracao = apurar_rendimento(db)

    # media simples das duas OPs = 5,405 — e nao e isso que se quer
    assert apuracao.rendimento_apurado == Decimal("5.28")  # 835 / 158,000
    assert apuracao.pecas_apuradas == 835
    assert apuracao.peso_apurado == Decimal("158.000")


def test_cada_linha_de_enfesto_vai_para_a_sua_propria_malha(db, modelo):
    """O defeito 2: uma OP, duas cores, dois rolos — o crédito não pode ir todo ao primeiro."""
    preto, rosa = criar_cor(db, nome="Preto"), criar_cor(db, nome="Rosa")
    malha_p = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1", cor=preto)
    malha_r = criar_insumo(db, codigo="MALHA-09", nome="Meia Malha 30.1", cor=rosa)

    op = criar_op_cortada(db, modelo, codigo="OP-2CORES", pecas=345, peso="85.000")
    criar_linha_de_enfesto(db, op, preto, malha_p, peso="65.000", pecas=240)  # 3,69
    criar_linha_de_enfesto(db, op, rosa, malha_r, peso="20.000", pecas=105)   # 5,25

    por_malha = {m.codigo: m for m in apurar_rendimento(db).por_malha}

    assert por_malha["MALHA-01"].peso == Decimal("65.000")
    assert por_malha["MALHA-01"].pecas == 240
    assert por_malha["MALHA-09"].peso == Decimal("20.000")
    assert por_malha["MALHA-09"].pecas == 105
    assert por_malha["MALHA-09"].rendimento == Decimal("5.25")


def test_agrupa_por_tipo_de_malha_somando_as_cores(db, modelo):
    preto, rosa = criar_cor(db, nome="Preto"), criar_cor(db, nome="Rosa")
    meia_malha = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1 Penteada", cor=preto)
    dry_fit = criar_insumo(db, codigo="DRY-01", nome="Dry Fit", cor=rosa)

    op = criar_op_cortada(db, modelo, codigo="OP-TIPOS", pecas=210, peso="40.000")
    criar_linha_de_enfesto(db, op, preto, meia_malha, peso="20.000", pecas=105)
    criar_linha_de_enfesto(db, op, rosa, dry_fit, peso="20.000", pecas=105)

    por_tipo = {t.tipo: t for t in apurar_rendimento(db).por_tipo}

    assert set(por_tipo) == {"Meia Malha 30.1 Penteada", "Dry Fit"}
    assert por_tipo["Dry Fit"].peso == Decimal("20.000")


def test_teorico_vem_da_previsao_gravada_na_op(db, modelo):
    preto = criar_cor(db, nome="Preto")
    malha = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1", cor=preto)

    op = criar_op_cortada(db, modelo, codigo="OP-T", pecas=700, peso="140.000")
    op.pecas_planejadas = 700  # 140 / 0,200
    op.pecas_reais_cortadas = 735
    db.commit()
    criar_linha_de_enfesto(db, op, preto, malha, peso="140.000", pecas=735)

    apuracao = apurar_rendimento(db)

    assert apuracao.rendimento_teorico == Decimal("5.00")   # 700 / 140,000
    assert apuracao.rendimento_apurado == Decimal("5.25")   # 735 / 140,000
    assert apuracao.desvio_percentual == Decimal("5.00")    # +5%


def test_desvio_negativo_quando_cortou_menos_que_o_previsto(db, modelo):
    preto = criar_cor(db, nome="Preto")
    malha = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1", cor=preto)

    op = criar_op_cortada(db, modelo, codigo="OP-N", pecas=100, peso="20.000")
    op.pecas_planejadas = 100
    op.pecas_reais_cortadas = 95
    db.commit()
    criar_linha_de_enfesto(db, op, preto, malha, peso="20.000", pecas=95)

    assert apurar_rendimento(db).desvio_percentual == Decimal("-5.00")


def test_op_sem_corte_nao_entra_no_apurado(db, modelo):
    """OP enfestada e ainda não cortada tem peso e zero peça: entraria como rendimento zero."""
    preto = criar_cor(db, nome="Preto")
    malha = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1", cor=preto)

    cortada = criar_op_cortada(db, modelo, codigo="OP-OK", pecas=105, peso="20.000")
    criar_linha_de_enfesto(db, cortada, preto, malha, peso="20.000", pecas=105)
    aberta = criar_op_cortada(db, modelo, codigo="OP-ABERTA", pecas=0, peso="50.000")
    aberta.pecas_reais_cortadas = None
    db.commit()

    apuracao = apurar_rendimento(db)

    assert apuracao.peso_apurado == Decimal("20.000")
    assert apuracao.rendimento_apurado == Decimal("5.25")


def test_op_antiga_sem_cores_continua_contando(db, modelo):
    """OP cortada antes do corte por cor e tamanho: o peso e as peças estão na própria OP."""
    criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1")
    legada = criar_op_cortada(db, modelo, codigo="OP-LEGADA", pecas=105, peso="20.000",
                              tecido=criar_insumo(db, codigo="MALHA-99", nome="Malha Antiga"))

    apuracao = apurar_rendimento(db)

    assert apuracao.peso_apurado == Decimal("20.000")
    assert [m.codigo for m in apuracao.por_malha] == ["MALHA-99"]
    assert legada.codigo_op


def test_contagem_de_tipos_permite_o_card_degradar_com_honestidade(db, modelo):
    """Um tipo só cadastrado: o card não pode eleger "tecido de maior rendimento"."""
    preto, rosa = criar_cor(db, nome="Preto"), criar_cor(db, nome="Rosa")
    m1 = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1 Penteada", cor=preto)
    m2 = criar_insumo(db, codigo="MALHA-09", nome="Meia Malha 30.1 Penteada", cor=rosa)

    op = criar_op_cortada(db, modelo, codigo="OP-1TIPO", pecas=210, peso="40.000")
    criar_linha_de_enfesto(db, op, preto, m1, peso="20.000", pecas=100)
    criar_linha_de_enfesto(db, op, rosa, m2, peso="20.000", pecas=110)

    apuracao = apurar_rendimento(db)

    assert len(apuracao.por_tipo) == 1
    assert apuracao.por_tipo[0].tipo == "Meia Malha 30.1 Penteada"
    # a cor de maior rendimento continua discriminando, mesmo com tipo único
    assert apuracao.por_malha[0].codigo == "MALHA-09"
    assert apuracao.por_malha[0].rendimento == Decimal("5.50")


def _cenario_dois_tipos(db, modelo):
    preto, rosa = criar_cor(db, nome="Preto"), criar_cor(db, nome="Rosa")
    meia_malha = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1 Penteada", cor=preto)
    dry_fit = criar_insumo(db, codigo="DRY-01", nome="Dry Fit", cor=rosa)
    op = criar_op_cortada(db, modelo, codigo="OP-API", pecas=215, peso="40.000")
    op.pecas_planejadas = 200  # 40 / 0,200
    op.pecas_reais_cortadas = 215
    db.commit()
    criar_linha_de_enfesto(db, op, preto, meia_malha, peso="20.000", pecas=100)  # 5,00
    criar_linha_de_enfesto(db, op, rosa, dry_fit, peso="20.000", pecas=115)      # 5,75
    return op


def test_endpoint_de_rendimento_devolve_o_quadro(client, db, modelo):
    _cenario_dois_tipos(db, modelo)

    corpo = client.get("/camisetas/ordens/rendimento/").json()

    assert corpo["rendimento_apurado_pecas_kg"] == "5.38"   # 215 / 40,000
    assert corpo["rendimento_teorico_pecas_kg"] == "5.00"   # 200 / 40,000
    # 215/40,000 contra 200/40,000, sobre as razões brutas: 7,5%. Arredondando antes daria 7,60.
    assert corpo["desvio_rendimento_percentual"] == "7.50"
    assert corpo["tipos_de_malha_comparados"] == 2
    assert [g["chave"] for g in corpo["por_tipo"]] == ["Dry Fit", "Meia Malha 30.1 Penteada"]
    assert [g["codigo"] for g in corpo["por_malha"]] == ["DRY-01", "MALHA-01"]


def test_card_do_dashboard_separa_apurado_de_teorico(client, db, modelo):
    _cenario_dois_tipos(db, modelo)

    cards = client.get("/camisetas/dashboard/").json()["cards"]

    assert cards["rendimento_apurado_pecas_kg"] == "5.38"
    assert cards["rendimento_teorico_pecas_kg"] == "5.00"
    assert cards["desvio_rendimento_percentual"] == "7.50"
    assert cards["tecido_maior_rendimento"] == "Dry Fit"
    assert cards["rendimento_medio_tecido"] == "5.75"
    assert cards["tipos_de_malha_comparados"] == 2


def test_card_nao_elege_vencedor_com_um_tipo_so(client, db, modelo):
    """Caso da base real: oito códigos de malha, um único tipo comercial."""
    preto, rosa = criar_cor(db, nome="Preto"), criar_cor(db, nome="Rosa")
    m1 = criar_insumo(db, codigo="MALHA-01", nome="Meia Malha 30.1 Penteada", cor=preto)
    m2 = criar_insumo(db, codigo="MALHA-09", nome="Meia Malha 30.1 Penteada", cor=rosa)
    op = criar_op_cortada(db, modelo, codigo="OP-UM-TIPO", pecas=210, peso="40.000")
    criar_linha_de_enfesto(db, op, preto, m1, peso="20.000", pecas=100)
    criar_linha_de_enfesto(db, op, rosa, m2, peso="20.000", pecas=110)

    cards = client.get("/camisetas/dashboard/").json()["cards"]

    assert cards["tecido_maior_rendimento"] is None
    assert cards["tipos_de_malha_comparados"] == 1
    # mas a malha de maior rendimento continua informando algo útil
    assert cards["melhor_malha_codigo"] == "MALHA-09"
    assert cards["melhor_malha_rendimento"] == "5.50"


# As 14 linhas de enfesto da base de produção em 29/11/2026, por (OP, cor, malha, kg, peças).
# Serve de referência fixa: é com estes números que o trabalho vai ser escrito.
ENFESTO_REAL = [
    ("OP-2026-0001", "Preto", "MALHA-01", "18.000", 100, 100),
    ("OP-2026-0002", "Preto", "MALHA-02", "20.000", 111, 111),
    ("OP-2026-0003", "Azul BB", "MALHA-03", "20.000", 105, None),
    ("OP-2026-0003", "Branco", "MALHA-06", "20.000", 105, None),
    ("OP-2026-0003", "Preto", "MALHA-02", "20.000", 105, None),
    ("OP-2026-0003", "Marron", "MALHA-08", "20.000", 105, None),
    ("OP-2026-0003", "Cinza Mescla", "MALHA-07", "20.000", 105, None),
    ("OP-2026-0003", "Rosa", "MALHA-09", "20.000", 105, None),
    ("OP-2026-0003", "Vermelho", "MALHA-10", "20.000", 105, None),
    ("OP-2026-0004", "Preto", "MALHA-01", "50.000", 240, None),
    ("OP-2026-0004", "Branco", "MALHA-06", "20.000", 105, None),
    ("OP-2026-0004", "Marron", "MALHA-08", "20.000", 105, None),
    ("OP-2026-0005", "Branco", "MALHA-06", "20.000", 100, None),
    ("OP-2026-0005", "Marron", "MALHA-08", "40.000", 207, None),
]
PREVISTO_REAL = {"OP-2026-0001": 100, "OP-2026-0002": 111, "OP-2026-0003": 700,
                 "OP-2026-0004": 450, "OP-2026-0005": 300}


def _montar_base_real(db, modelo):
    cores, malhas, ops = {}, {}, {}
    for codigo_op, nome_cor, codigo_malha, peso, pecas, _ in ENFESTO_REAL:
        if nome_cor not in cores:
            cores[nome_cor] = criar_cor(db, nome=nome_cor, hex=f"#{abs(hash(nome_cor)) % 0xFFFFFF:06x}")
        if codigo_malha not in malhas:
            malhas[codigo_malha] = criar_insumo(db, codigo=codigo_malha, nome="Meia Malha 30.1 Penteada",
                                                cor=cores[nome_cor])
        if codigo_op not in ops:
            op = criar_op_cortada(db, modelo, codigo=codigo_op, pecas=0, peso="1.000")
            op.pecas_planejadas = PREVISTO_REAL[codigo_op]
            op.pecas_reais_cortadas = 0
            db.commit()
            ops[codigo_op] = op
        criar_linha_de_enfesto(db, ops[codigo_op], cores[nome_cor], malhas[codigo_malha],
                               peso=peso, pecas=pecas)
    # Peso e peças da OP passam a ser a soma das suas linhas, como a aplicação grava.
    for codigo_op, op in ops.items():
        linhas = [linha for linha in ENFESTO_REAL if linha[0] == codigo_op]
        op.peso_malha_enviado_kg = sum(Decimal(linha[3]) for linha in linhas)
        op.pecas_reais_cortadas = sum(linha[4] for linha in linhas)
        db.commit()
    return ops


def test_numeros_da_base_real(db, modelo):
    """Referência fixa: 328,000 kg, 1.703 peças cortadas, 1.661 previstas."""
    _montar_base_real(db, modelo)

    a = apurar_rendimento(db)

    assert a.peso_apurado == Decimal("328.000")
    assert a.pecas_apuradas == 1703
    assert a.pecas_previstas == 1661
    assert a.rendimento_apurado == Decimal("5.19")    # 1.703 / 328,000
    assert a.rendimento_teorico == Decimal("5.06")    # 1.661 / 328,000
    # Sobre as razões brutas: (5,19207 − 5,06402) / 5,06402. Arredondando antes daria 2,57.
    assert a.desvio_percentual == Decimal("2.53")


def test_rendimento_por_malha_da_base_real(db, modelo):
    """O quadro que o card antigo escondia atrás de um único "tecido de maior rendimento"."""
    _montar_base_real(db, modelo)

    por_malha = {m.codigo: m for m in apurar_rendimento(db).por_malha}
    esperado = {
        "MALHA-01": ("68.000", 340, "5.00"),
        "MALHA-02": ("40.000", 216, "5.40"),
        "MALHA-03": ("20.000", 105, "5.25"),
        "MALHA-06": ("60.000", 310, "5.17"),
        "MALHA-07": ("20.000", 105, "5.25"),
        "MALHA-08": ("80.000", 417, "5.21"),
        "MALHA-09": ("20.000", 105, "5.25"),
        "MALHA-10": ("20.000", 105, "5.25"),
    }

    assert set(por_malha) == set(esperado)
    for codigo, (peso, pecas, rendimento) in esperado.items():
        assert por_malha[codigo].peso == Decimal(peso), codigo
        assert por_malha[codigo].pecas == pecas, codigo
        assert por_malha[codigo].rendimento == Decimal(rendimento), codigo


def test_media_de_ops_da_outro_numero_e_e_o_errado(db, modelo):
    """Prova do defeito 1 com os dados reais: 5,30 contra 5,19."""
    ops = _montar_base_real(db, modelo)

    rendimentos_por_op = [
        (Decimal(op.pecas_reais_cortadas) / Decimal(str(op.peso_malha_enviado_kg))).quantize(Decimal("0.01"))
        for op in ops.values()
    ]
    media_simples = sum(rendimentos_por_op) / len(rendimentos_por_op)

    assert media_simples.quantize(Decimal("0.01")) == Decimal("5.30")
    assert apurar_rendimento(db).rendimento_apurado == Decimal("5.19")
