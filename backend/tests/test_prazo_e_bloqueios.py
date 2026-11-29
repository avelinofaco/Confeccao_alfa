"""Prazo de costura mensurável e registro dos bloqueios.

**Prazo.** `data_envio` e `data_retorno` eram `get_utc_now()` fixos, e não havia prazo
previsto nem verificação de intervalo. Na base real há remessas com 8 a 81 segundos entre
enviar e receber: não é pressa da facção, é falta de campo — quem lança no dia seguinte não
tinha onde escrever a data certa. Agora as duas datas são informáveis, existe
`data_prevista_retorno`, e um intervalo implausível **avisa e pede confirmação** em vez de
travar: remessa que vai e volta no mesmo dia é normal em facção de bairro.

**Bloqueios.** Os dois bloqueios de saldo existiam e nada era registrado. E eles não são
iguais: o de malha é rígido, o de aviamento é contornável com
`confirmar_saldo_insuficiente`. Contados juntos, o indicador misturaria "o sistema impediu"
com "o sistema avisou e o gestor assumiu a falta" — que é um achado tão bom quanto o
bloqueio puro, desde que separado.
"""
from datetime import date, datetime, timedelta, timezone

from app.core.config import FUSO_HORARIO
from app.models.camisetas import CamisetaCosturaFaccao
from app.models.camisetas_faccoes import CamisetaBloqueio
from app.services.camisetas.prazos import (
    INTERVALO_MINIMO_DE_COSTURA_MINUTOS,
    atraso_em_dias,
    dias_entre,
    intervalo_implausivel,
)
from tests.fabricas import criar_cor, criar_insumo, criar_item_ficha, criar_modelo, criar_op_cortada, tamanho

HOJE = datetime.now(FUSO_HORARIO).date()
ONTEM = HOJE - timedelta(days=1)


# ----------------- as contas de prazo, sem banco -----------------

def test_dias_entre_conta_dias_corridos():
    inicio = datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc)
    fim = datetime(2026, 11, 25, 17, 30, tzinfo=timezone.utc)

    assert dias_entre(inicio, fim) == 5


def test_dias_entre_sem_as_duas_pontas_e_nulo():
    assert dias_entre(None, datetime.now(timezone.utc)) is None
    assert dias_entre(datetime.now(timezone.utc), None) is None


def test_atraso_conta_so_o_que_passou_do_prazo():
    assert atraso_em_dias(date(2026, 11, 20), date(2026, 11, 23)) == 3
    assert atraso_em_dias(date(2026, 11, 20), date(2026, 11, 20)) == 0
    assert atraso_em_dias(date(2026, 11, 20), date(2026, 11, 18)) == 0  # adiantado não é atraso
    assert atraso_em_dias(None, date(2026, 11, 23)) is None


def test_intervalo_implausivel_marca_segundos_e_aceita_horas():
    envio = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)

    assert intervalo_implausivel(envio, envio + timedelta(seconds=9)) is True
    assert intervalo_implausivel(envio, envio + timedelta(minutes=INTERVALO_MINIMO_DE_COSTURA_MINUTOS)) is False
    assert intervalo_implausivel(envio, envio + timedelta(hours=6)) is False
    assert intervalo_implausivel(None, envio) is False


# ----------------- envio e retorno pela API -----------------

def _cenario(db, saldo_etiqueta="500"):
    modelo = criar_modelo(db)
    tecido = criar_insumo(db, codigo="MALHA-01", saldo="50.000")
    etiqueta = criar_insumo(db, codigo="AV-ETIQ-01", categoria="AVIAMENTO", nome="Etiqueta",
                            unidade="unidades", saldo=saldo_etiqueta)
    criar_item_ficha(db, modelo, etiqueta, tipo="Etiqueta", consumo="1.0000")
    op = criar_op_cortada(db, modelo, pecas=100, tecido=tecido)
    return op, tecido, etiqueta


def _enviar(client, op, **extra):
    return client.post("/camisetas/costura/enviar", json={
        "id_op": op.id_op, "nome_faccao": "Oficina Maria", "quantidade_enviada": 50, **extra,
    })


def _retornar(client, op, id_costura, quantidade=48, **extra):
    return client.put(f"/camisetas/costura/{id_costura}/retornar", json={
        "itens": [{"id_cor": extra.pop("id_cor"), "id_tamanho": tamanho(op.modelo, "M").id_tamanho,
                   "quantidade": quantidade}],
        **extra,
    })


def test_envio_aceita_a_data_real_do_lancamento(client, db):
    op, _, _ = _cenario(db)

    corpo = _enviar(client, op, data_envio=ONTEM.isoformat(), data_prevista_retorno=HOJE.isoformat()).json()

    assert corpo["data_envio"].startswith(ONTEM.isoformat())
    assert corpo["data_prevista_retorno"] == HOJE.isoformat()


def test_envio_recusa_data_futura(client, db):
    op, _, _ = _cenario(db)

    resposta = _enviar(client, op, data_envio=(HOJE + timedelta(days=1)).isoformat())

    assert resposta.status_code == 400
    assert "futura" in resposta.json()["detail"].lower()


def test_prazo_previsto_anterior_ao_envio_e_recusado(client, db):
    op, _, _ = _cenario(db)

    resposta = _enviar(client, op, data_envio=HOJE.isoformat(), data_prevista_retorno=ONTEM.isoformat())

    assert resposta.status_code == 400
    assert "retorno" in resposta.json()["detail"].lower()


def test_remessa_pendente_mostra_dias_em_costura_e_atraso(client, db):
    op, _, _ = _cenario(db)

    corpo = _enviar(client, op, data_envio=(HOJE - timedelta(days=5)).isoformat(),
                    data_prevista_retorno=(HOJE - timedelta(days=2)).isoformat()).json()

    assert corpo["dias_em_costura"] == 5
    assert corpo["atraso_em_dias"] == 2
    assert corpo["atrasada"] is True


def test_retorno_no_prazo_nao_marca_atraso(client, db):
    op, _, _ = _cenario(db)
    preto = criar_cor(db)
    envio = _enviar(client, op, data_envio=(HOJE - timedelta(days=5)).isoformat(),
                    data_prevista_retorno=HOJE.isoformat()).json()

    corpo = _retornar(client, op, envio["id_costura"], id_cor=preto.id_cor,
                      data_retorno=(HOJE - timedelta(days=1)).isoformat()).json()

    assert corpo["dias_em_costura"] == 4
    assert corpo["atraso_em_dias"] == 0
    assert corpo["atrasada"] is False


def test_retorno_anterior_ao_envio_e_recusado(client, db):
    op, _, _ = _cenario(db)
    preto = criar_cor(db)
    envio = _enviar(client, op, data_envio=HOJE.isoformat()).json()

    resposta = _retornar(client, op, envio["id_costura"], id_cor=preto.id_cor,
                         data_retorno=ONTEM.isoformat())

    assert resposta.status_code == 400
    assert "anterior" in resposta.json()["detail"].lower()


def test_retorno_no_mesmo_dia_do_envio_e_aceito(client, db):
    """Facção de bairro devolve no mesmo dia. O que não vale é o intervalo de segundos."""
    op, _, _ = _cenario(db)
    preto = criar_cor(db)
    envio = _enviar(client, op, data_envio=HOJE.isoformat()).json()

    corpo = _retornar(client, op, envio["id_costura"], id_cor=preto.id_cor,
                      data_retorno=HOJE.isoformat(), confirmar_retorno_imediato=True).json()

    assert corpo["dias_em_costura"] == 0
    assert corpo["data_retorno"] is not None


def test_retorno_em_segundos_pede_confirmacao(client, db):
    """O padrão da base real: as duas datas automáticas, na mesma sessão."""
    op, _, _ = _cenario(db)
    preto = criar_cor(db)
    envio = _enviar(client, op).json()

    resposta = _retornar(client, op, envio["id_costura"], id_cor=preto.id_cor)

    assert resposta.status_code == 409
    assert "data" in resposta.json()["detail"].lower()
    assert db.get(CamisetaCosturaFaccao, envio["id_costura"]).data_retorno is None


def test_retorno_imediato_confirmado_passa_e_fica_registrado(client, db):
    op, _, _ = _cenario(db)
    preto = criar_cor(db)
    envio = _enviar(client, op).json()

    corpo = _retornar(client, op, envio["id_costura"], id_cor=preto.id_cor,
                      confirmar_retorno_imediato=True).json()

    assert corpo["data_retorno"] is not None
    [registro] = db.query(CamisetaBloqueio).all()
    assert (registro.operacao, registro.tipo) == ("RETORNO_FACCAO", "AVISO_CONFIRMADO")
    assert registro.login_usuario == "qa"


# ----------------- o registro dos bloqueios -----------------

def test_malha_sem_saldo_registra_bloqueio(client, db):
    modelo = criar_modelo(db)
    preto = criar_cor(db)
    rolo = criar_insumo(db, codigo="MALHA-01", saldo="5.000", cor=preto)

    resposta = client.post("/camisetas/ordens/", json={
        "id_modelo": modelo.id_modelo,
        "cores": [{"id_cor": preto.id_cor, "id_insumo_tecido": rolo.id_insumo, "peso_kg": "20.000"}],
    })

    assert resposta.status_code == 400
    [registro] = db.query(CamisetaBloqueio).all()
    assert (registro.operacao, registro.tipo) == ("ABERTURA_OP", "BLOQUEIO")
    assert registro.codigo_insumo == "MALHA-01"
    assert float(registro.quantidade_necessaria) == 20.0
    assert float(registro.saldo_disponivel) == 5.0
    assert registro.login_usuario == "qa"


def test_aviamento_insuficiente_registra_bloqueio(client, db):
    op, _, etiqueta = _cenario(db, saldo_etiqueta="10")

    resposta = _enviar(client, op)

    assert resposta.status_code == 409
    [registro] = db.query(CamisetaBloqueio).all()
    assert (registro.operacao, registro.tipo) == ("ENVIO_FACCAO", "BLOQUEIO")
    assert registro.codigo_insumo == "AV-ETIQ-01"


def test_aviamento_confirmado_registra_aviso_e_nao_bloqueio(client, db):
    """"O gestor foi avisado e assumiu a falta" não é a mesma coisa que "o sistema impediu"."""
    op, _, _ = _cenario(db, saldo_etiqueta="10")

    resposta = _enviar(client, op, confirmar_saldo_insuficiente=True)

    assert resposta.status_code == 201
    [registro] = db.query(CamisetaBloqueio).all()
    assert (registro.operacao, registro.tipo) == ("ENVIO_FACCAO", "AVISO_CONFIRMADO")


def test_envio_sem_falta_nao_registra_nada(client, db):
    op, _, _ = _cenario(db)

    assert _enviar(client, op).status_code == 201
    assert db.query(CamisetaBloqueio).count() == 0


def test_uma_falta_por_insumo_e_nao_uma_linha_so(client, db):
    """Duas faltas no mesmo envio são dois registros: o indicador conta insumos."""
    modelo = criar_modelo(db)
    tecido = criar_insumo(db, codigo="MALHA-01", saldo="50.000")
    etiqueta = criar_insumo(db, codigo="AV-ETIQ-01", categoria="AVIAMENTO", nome="Etiqueta",
                            unidade="unidades", saldo="10")
    tag = criar_insumo(db, codigo="AV-TAG-01", categoria="AVIAMENTO", nome="Tag",
                       unidade="unidades", saldo="5")
    criar_item_ficha(db, modelo, etiqueta, tipo="Etiqueta", consumo="1.0000")
    criar_item_ficha(db, modelo, tag, tipo="Tag", consumo="1.0000")
    op = criar_op_cortada(db, modelo, pecas=100, tecido=tecido)

    _enviar(client, op)

    assert {r.codigo_insumo for r in db.query(CamisetaBloqueio).all()} == {"AV-ETIQ-01", "AV-TAG-01"}


def test_listagem_de_bloqueios_separa_os_dois_tipos(client, db):
    op, _, _ = _cenario(db, saldo_etiqueta="10")
    _enviar(client, op)                                     # bloqueio
    _enviar(client, op, confirmar_saldo_insuficiente=True)   # aviso confirmado

    corpo = client.get("/camisetas/bloqueios/").json()

    assert corpo["total_bloqueios"] == 1
    assert corpo["total_avisos_confirmados"] == 1
    assert len(corpo["registros"]) == 2
    # Mais recente primeiro: é a ordem de leitura de um log.
    assert corpo["registros"][0]["tipo"] == "AVISO_CONFIRMADO"
