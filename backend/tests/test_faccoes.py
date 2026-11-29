"""Facção como cadastro, não como texto digitado na remessa.

`nome_faccao` era `String(150)` preenchido com o que viesse na requisição, sem normalização
e sem busca de cadastro. "Joao" e "João" eram parceiros distintos, e não havia como somar
nada por oficina — quantas peças passaram por lá, quantas voltaram, quanto se perdeu.

O cadastro espelha o de clientes: nome, nome de busca sem acento, WhatsApp, `ativo`. A
diferença é que aqui o nome de busca é **único**: consolidar por oficina é o motivo de a
tabela existir.
"""
from app.models.camisetas_faccoes import CamisetaFaccao
from tests.fabricas import (
    criar_cor,
    criar_insumo,
    criar_item_ficha,
    criar_modelo,
    criar_op_cortada,
    tamanho,
)


def _cenario(db, pecas=100):
    modelo = criar_modelo(db)
    tecido = criar_insumo(db, codigo="MALHA-01", saldo="50.000")
    etiqueta = criar_insumo(db, codigo="AV-ETIQ-01", categoria="AVIAMENTO", nome="Etiqueta",
                            unidade="unidades", saldo="500")
    criar_item_ficha(db, modelo, etiqueta, tipo="Etiqueta", consumo="1.0000")
    return criar_op_cortada(db, modelo, pecas=pecas, tecido=tecido)


def _enviar(client, op, **extra):
    corpo = {"id_op": op.id_op, "quantidade_enviada": 50, **extra}
    return client.post("/camisetas/costura/enviar", json=corpo)


def test_cadastrar_faccao_guarda_o_nome_de_busca(client, db):
    resposta = client.post("/camisetas/faccoes/", json={"nome": "  Costuras   do   João  "})

    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert corpo["nome"] == "Costuras do João"  # espaços colapsados, acento preservado
    faccao = db.get(CamisetaFaccao, corpo["id_faccao"])
    assert faccao.nome_busca == "costuras do joao"


def test_nome_equivalente_e_recusado(client, db):
    client.post("/camisetas/faccoes/", json={"nome": "Joao Costuras"})

    repetido = client.post("/camisetas/faccoes/", json={"nome": "João Costuras"})

    assert repetido.status_code == 409
    assert "Joao Costuras" in repetido.json()["detail"]


def test_envio_por_id_liga_a_remessa_ao_cadastro(client, db):
    op = _cenario(db)
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Oficina Maria"}).json()

    corpo = _enviar(client, op, id_faccao=faccao["id_faccao"]).json()

    assert corpo["id_faccao"] == faccao["id_faccao"]
    assert corpo["nome_faccao"] == "Oficina Maria"


def test_envio_por_nome_reaproveita_o_cadastro_equivalente(client, db):
    """O caso que a tabela existe para resolver: "João" e "Joao" são a mesma oficina."""
    op = _cenario(db)
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Joao Costuras"}).json()

    corpo = _enviar(client, op, nome_faccao="  JOÃO   COSTURAS ").json()

    assert corpo["id_faccao"] == faccao["id_faccao"]
    assert db.query(CamisetaFaccao).count() == 1


def test_envio_por_nome_novo_cadastra_a_faccao(client, db):
    """O caminho antigo continua funcionando, e passa a alimentar o cadastro."""
    op = _cenario(db)

    corpo = _enviar(client, op, nome_faccao="Oficina Nova").json()

    assert corpo["id_faccao"] is not None
    faccao = db.get(CamisetaFaccao, corpo["id_faccao"])
    assert (faccao.nome, faccao.nome_busca) == ("Oficina Nova", "oficina nova")


def test_envio_sem_faccao_e_recusado(client, db):
    op = _cenario(db)

    resposta = _enviar(client, op)

    assert resposta.status_code == 400
    assert "facção" in resposta.json()["detail"].lower()


def test_envio_para_faccao_inativa_e_recusado(client, db):
    op = _cenario(db)
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Oficina Fechada", "ativo": False}).json()

    resposta = _enviar(client, op, id_faccao=faccao["id_faccao"])

    assert resposta.status_code == 400
    assert "inativ" in resposta.json()["detail"].lower()


def test_resumo_consolida_as_remessas_por_oficina(client, db):
    """O indicador que não existia: produção e perda somadas por facção."""
    op = _cenario(db, pecas=100)
    preto = criar_cor(db)
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Oficina Maria"}).json()
    primeira = _enviar(client, op, id_faccao=faccao["id_faccao"], quantidade_enviada=60).json()
    _enviar(client, op, id_faccao=faccao["id_faccao"], quantidade_enviada=40)
    retorno = client.put(f"/camisetas/costura/{primeira['id_costura']}/retornar", json={
        "itens": [{"id_cor": preto.id_cor, "id_tamanho": tamanho(op.modelo, "M").id_tamanho, "quantidade": 57}],
        "confirmar_retorno_imediato": True,
    })
    assert retorno.status_code == 200, retorno.text

    [corpo] = client.get("/camisetas/faccoes/").json()

    assert corpo["remessas"] == 2
    assert corpo["pecas_enviadas"] == 100
    assert corpo["pecas_retornadas"] == 57
    assert corpo["perdas_pecas"] == 3
    assert corpo["ultima_remessa_em"] is not None


def test_excluir_faccao_com_remessa_e_recusado(client, db):
    op = _cenario(db)
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Oficina Maria"}).json()
    _enviar(client, op, id_faccao=faccao["id_faccao"])

    resposta = client.delete(f"/camisetas/faccoes/{faccao['id_faccao']}")

    assert resposta.status_code == 409
    assert "remessa" in resposta.json()["detail"].lower()


def test_excluir_faccao_sem_remessa_funciona(client, db):
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Cadastrei Errado"}).json()

    assert client.delete(f"/camisetas/faccoes/{faccao['id_faccao']}").status_code == 204
    assert db.query(CamisetaFaccao).count() == 0


def test_editar_faccao_mantem_o_nome_de_busca_coerente(client, db):
    faccao = client.post("/camisetas/faccoes/", json={"nome": "Oficina Antiga"}).json()

    resposta = client.put(f"/camisetas/faccoes/{faccao['id_faccao']}", json={
        "nome": "Oficina Renomeada", "telefone_whatsapp": "85999990000",
    })

    assert resposta.status_code == 200, resposta.text
    atual = db.get(CamisetaFaccao, faccao["id_faccao"])
    assert (atual.nome, atual.nome_busca) == ("Oficina Renomeada", "oficina renomeada")


def test_listagem_busca_sem_acento_e_esconde_inativas(client, db):
    client.post("/camisetas/faccoes/", json={"nome": "Costuras do João"})
    client.post("/camisetas/faccoes/", json={"nome": "Oficina Fechada", "ativo": False})

    encontradas = client.get("/camisetas/faccoes/", params={"busca": "joao"}).json()
    todas = client.get("/camisetas/faccoes/").json()
    com_inativas = client.get("/camisetas/faccoes/", params={"incluir_inativas": True}).json()

    assert [f["nome"] for f in encontradas] == ["Costuras do João"]
    assert len(todas) == 1
    assert len(com_inativas) == 2
