from app.main import app

ROTAS_ESPERADAS = {
    ("POST", "/camisetas/seed-inicial"),
    ("GET", "/camisetas/dashboard/"),
    ("GET", "/camisetas/pedidos/"),
    ("POST", "/camisetas/pedidos/"),
    ("PUT", "/camisetas/pedidos/{id_pedido}/status"),
    ("POST", "/camisetas/pedidos/{id_pedido}/entregar"),
    ("DELETE", "/camisetas/pedidos/{id_pedido}"),
    ("GET", "/camisetas/estoque-acabado/"),
    ("GET", "/camisetas/insumos/"),
    ("POST", "/camisetas/insumos/"),
    ("POST", "/camisetas/insumos/entrada/"),
    ("GET", "/camisetas/insumos/entradas/"),
    ("PUT", "/camisetas/insumos/entradas/{id_entrada}"),
    ("DELETE", "/camisetas/insumos/entradas/{id_entrada}"),
    ("GET", "/camisetas/insumos/sugestao-compra/"),
    ("DELETE", "/camisetas/insumos/{id_insumo}"),
    ("GET", "/camisetas/modelos/"),
    ("POST", "/camisetas/modelos/"),
    ("DELETE", "/camisetas/modelos/{id_modelo}"),
    ("GET", "/camisetas/fichas/"),
    ("POST", "/camisetas/fichas/"),
    ("DELETE", "/camisetas/fichas/{id_ficha}"),
    ("GET", "/camisetas/ordens/"),
    ("GET", "/camisetas/ordens/rendimento/"),
    ("POST", "/camisetas/ordens/"),
    ("PUT", "/camisetas/ordens/{id_op}/finalizar-corte"),
    ("DELETE", "/camisetas/ordens/{id_op}"),
    ("GET", "/camisetas/financeiro/apuracao-mensal/"),
    ("GET", "/camisetas/financeiro/"),
    ("POST", "/camisetas/financeiro/"),
    ("POST", "/camisetas/financeiro/preencher-instantaneos"),
    ("GET", "/camisetas/financeiro/dre/"),
    ("GET", "/camisetas/financeiro/despesas/"),
    ("POST", "/camisetas/financeiro/despesas/"),
    ("DELETE", "/camisetas/financeiro/despesas/{id_despesa}"),
    ("PUT", "/camisetas/financeiro/despesas/{id_despesa}/pagar"),
    ("PUT", "/camisetas/financeiro/pedidos/{id_pedido}/pagamento"),
    ("GET", "/camisetas/costura/"),
    ("POST", "/camisetas/costura/enviar"),
    ("PUT", "/camisetas/costura/{id_costura}/retornar"),
    ("PATCH", "/camisetas/costura/{id_costura}/valor-peca"),
    ("DELETE", "/camisetas/costura/{id_costura}"),
    ("GET", "/camisetas/faccoes/"),
    ("POST", "/camisetas/faccoes/"),
    ("GET", "/camisetas/faccoes/{id_faccao}"),
    ("PUT", "/camisetas/faccoes/{id_faccao}"),
    ("DELETE", "/camisetas/faccoes/{id_faccao}"),
    ("GET", "/camisetas/bloqueios/"),
    ("GET", "/camisetas/clientes/"),
    ("POST", "/camisetas/clientes/"),
    ("GET", "/camisetas/clientes/{id_cliente}"),
    ("PUT", "/camisetas/clientes/{id_cliente}"),
    ("DELETE", "/camisetas/clientes/{id_cliente}"),
    ("GET", "/camisetas/cores/"),
    ("POST", "/camisetas/cores/"),
    ("PUT", "/camisetas/cores/{id_cor}"),
    ("DELETE", "/camisetas/cores/{id_cor}"),
    ("PUT", "/camisetas/insumos/{id_insumo}"),
    ("PATCH", "/camisetas/insumos/{id_insumo}/ajuste"),
    ("GET", "/camisetas/grades/"),
    ("POST", "/camisetas/grades/"),
    ("PUT", "/camisetas/grades/{id_grade}"),
    ("DELETE", "/camisetas/grades/{id_grade}"),
    ("PUT", "/camisetas/modelos/{id_modelo}"),
    ("GET", "/camisetas/produtos-prontos/"),
    ("POST", "/camisetas/produtos-prontos/inventario"),
    ("POST", "/camisetas/produtos-prontos/ajustes"),
    ("PUT", "/camisetas/produtos-prontos/variacoes/{id_variacao}/minimo"),
    ("GET", "/camisetas/produtos-prontos/movimentos/"),
    ("PUT", "/camisetas/pedidos/{id_pedido}/itens"),
    ("GET", "/camisetas/estampas/"),
    ("POST", "/camisetas/estampas/"),
    ("GET", "/camisetas/estampas/{id_estampa}"),
    ("GET", "/camisetas/estampas/{id_estampa}/imagem"),
    ("PUT", "/camisetas/estampas/{id_estampa}"),
    ("DELETE", "/camisetas/estampas/{id_estampa}"),
}


def rotas_camisetas():
    # FastAPI 0.143 guarda routers incluídos como _IncludedRouter; o esquema OpenAPI
    # é a forma pública e estável de listar todas as rotas efetivas.
    caminhos = app.openapi()["paths"]
    return {
        (metodo.upper(), caminho)
        for caminho, operacoes in caminhos.items()
        if caminho.startswith("/camisetas")
        for metodo in operacoes
    }


def test_rotas_camisetas_nao_mudam():
    assert rotas_camisetas() == ROTAS_ESPERADAS
