# app/schemas/camisetas.py
"""
Schemas Pydantic para validação e serialização de dados do Segmento de Camisetas.
Todos os schemas com nomes em português e campos tipados.
"""

from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal

from app.schemas.camisetas_sku import (
    PESO_ENFESTO_MAXIMO_KG,
    CorteEntrada,
    ItemEnvioEntrada,
    ItemRetornoEntrada,
    OpCorEntrada,
    PedidoItemEntrada,
    PedidoItemResponse,
    OpCorResponse,
    OpCorteResponse,
    RemessaItemResponse,
    TamanhoResponse,
)

# ----------------- MODELO DE CAMISETA -----------------
class CamisetaModeloBase(BaseModel):
    nome_modelo: str
    grade_disponivel: Optional[str] = "P, M, G, GG"
    consumo_tecido_kg: Decimal = Decimal("0.1800")
    preco_venda_lisa: Decimal = Field(Decimal("0.00"), ge=0)
    acrescimo_estampa: Decimal = Field(Decimal("0.00"), ge=0)
    descricao: Optional[str] = None

class CamisetaModeloCreate(CamisetaModeloBase):
    id_grade: Optional[int] = None  # ausente → grade padrão "Adulto (P, M, G, GG)"


class CamisetaModeloUpdate(BaseModel):
    nome_modelo: str = Field(..., min_length=1, max_length=150)
    consumo_tecido_kg: Decimal = Field(..., gt=0)
    preco_venda_lisa: Decimal = Field(Decimal("0.00"), ge=0)
    acrescimo_estampa: Decimal = Field(Decimal("0.00"), ge=0)
    descricao: Optional[str] = None
    id_grade: Optional[int] = None  # ausente → mantém a grade atual

class CamisetaModeloResponse(CamisetaModeloBase):
    id_modelo: int
    id_grade: Optional[int] = None
    nome_grade: Optional[str] = None
    tamanhos: List[str] = Field(default_factory=list)
    grade_tamanhos: List[TamanhoResponse] = Field(default_factory=list)
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

# ----------------- INSUMOS (MALHAS E AVIAMENTOS) -----------------
class CamisetaInsumoBase(BaseModel):
    codigo: Optional[str] = None
    categoria: str # 'ROLO_TECIDO' ou 'AVIAMENTO'
    tipo_malha_ou_aviamento: str
    cor: Optional[str] = None
    unidade_medida: str # 'kg', 'unidades', 'metros'
    saldo_atual: Decimal = Decimal("0.000")
    estoque_minimo: Decimal = Decimal("10.000")
    preco_custo_medio: Decimal = Decimal("0.00")
    embalagem_compra: Optional[Decimal] = Field(
        None, ge=0,
        description="Quantidade da embalagem fechada do fornecedor; vazio = compra fracionada. Só vale para aviamento.",
    )
    id_cor: Optional[int] = None  # cor de camiseta que esta malha produz

class CamisetaInsumoCreate(CamisetaInsumoBase):
    """Cadastro de insumo com faixa fechada nos campos numéricos.

    A faixa fica aqui e não em `CamisetaInsumoBase` de propósito: a resposta precisa
    continuar serializando saldo negativo, que existe no banco quando falta lançar uma
    nota. Barrar o negativo na resposta esconderia justamente o caso que precisa aparecer.

    Note o que isto não resolve: custo plausível e errado (R$ 4,00/kg numa malha de
    R$ 40,00) passa por qualquer faixa. Para esse caso o que falta é ajuste de custo
    médio com justificativa, não validação.
    """
    saldo_atual: Decimal = Field(Decimal("0.000"), ge=0)
    estoque_minimo: Decimal = Field(Decimal("10.000"), ge=0)
    preco_custo_medio: Decimal = Field(Decimal("0.00"), ge=0)

class CamisetaInsumoResponse(CamisetaInsumoBase):
    id_insumo: int
    nome_cor: Optional[str] = None
    hex_cor: Optional[str] = None
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class CamisetaInsumoUpdate(BaseModel):
    """Só dados cadastrais: saldo e custo médio mudam por nota fiscal ou ajuste dedicado."""
    tipo_malha_ou_aviamento: str = Field(..., min_length=1, max_length=150)
    cor: Optional[str] = Field(None, max_length=80)
    id_cor: Optional[int] = None
    unidade_medida: str = Field(..., min_length=1, max_length=15)
    estoque_minimo: Decimal = Field(..., ge=0)
    embalagem_compra: Optional[Decimal] = Field(None, ge=0)


class CamisetaInsumoAjuste(BaseModel):
    """Ajuste manual de saldo e/ou custo médio."""
    saldo_atual: Optional[Decimal] = Field(None, ge=0)
    preco_custo_medio: Optional[Decimal] = Field(None, ge=0)

# ----------------- ENTRADA DE INSUMOS (COMPRAS/NFs) -----------------
class CamisetaEntradaInsumoCreate(BaseModel):
    """O valor é obrigatório de propósito: omitir virava R$ 0,00 calado e a nota
    sumia da coluna de matéria-prima do financeiro. Para bonificação ou ajuste
    sem valor, mande 0 explicitamente."""
    id_insumo: int
    numero_nota_fiscal: Optional[str] = None
    fornecedor: Optional[str] = None
    quantidade: Decimal
    valor_total: Decimal = Field(..., description="Valor total da nota; 0 só para bonificação ou ajuste")
    data_entrada: Optional[date] = Field(
        None,
        description="Data da nota fiscal. Vazio = momento do lançamento. Define o mês do financeiro.",
    )

class CamisetaEntradaInsumoResponse(BaseModel):
    id_entrada: int
    id_insumo: int
    numero_nota_fiscal: Optional[str] = None
    fornecedor: Optional[str] = None
    quantidade: Decimal
    valor_total: Decimal
    data_entrada: Optional[datetime] = None
    usos_producao: List[str] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)


class CamisetaEntradaInsumoUpdate(BaseModel):
    numero_nota_fiscal: Optional[str] = None
    fornecedor: Optional[str] = None
    quantidade: Decimal = Field(..., gt=0)
    valor_total: Decimal = Field(..., ge=0)
    data_entrada: Optional[date] = None

# ----------------- FICHA TÉCNICA DIGITAL -----------------
class CamisetaFichaTecnicaBase(BaseModel):
    id_modelo: int
    id_insumo: Optional[int] = None
    tipo_insumo: str
    descricao_insumo: str
    consumo_unitario: Decimal
    unidade_medida: str
    custo_unitario_estimado: Decimal = Decimal("0.00")

class CamisetaFichaTecnicaCreate(CamisetaFichaTecnicaBase):
    # Consumo zero ou negativo não é item de ficha: entrava calado e zerava a necessidade
    # daquele insumo no envio para a facção e na sugestão de compra.
    consumo_unitario: Decimal = Field(..., gt=0)

class CamisetaFichaTecnicaResponse(CamisetaFichaTecnicaBase):
    id_ficha: int
    # Linha de malha: o consumo é o do cadastro do modelo, e a tela não deixa editar por
    # aqui. Dois campos para o mesmo parâmetro divergiam sem aviso.
    definido_no_modelo: bool = False
    model_config = ConfigDict(from_attributes=True)

# ----------------- PEDIDOS COMERCIAIS -----------------
class CamisetaPedidoCreate(BaseModel):
    codigo_pedido: Optional[str] = None  # ignorado: o servidor gera PED-AAAA-NNNN
    nome_cliente: Optional[str] = None  # usado só se id_cliente não vier (frontend antigo)
    id_cliente: Optional[int] = None
    id_modelo: Optional[int] = None  # corpo antigo (com grade_p/m/g/gg)
    itens: Optional[List[PedidoItemEntrada]] = None  # Fase 1B: modelo + cor + quantidade por tamanho
    grade_p: int = Field(0, ge=0)
    grade_m: int = Field(0, ge=0)
    grade_g: int = Field(0, ge=0)
    grade_gg: int = Field(0, ge=0)
    prazo_entrega: date
    valor_total: Optional[Decimal] = Field(None, ge=0)
    observacoes: Optional[str] = None

class CamisetaPedidoStatusUpdate(BaseModel):
    status_pedido: str

class CamisetaPedidoEntregar(BaseModel):
    data_entrega: Optional[date] = None
    recebedor: Optional[str] = None
    observacoes: Optional[str] = None

class CamisetaProdutoAcabadoResponse(BaseModel):
    id_estoque_acabado: int
    id_modelo: int
    nome_modelo: Optional[str] = None
    grade_p: int = 0
    grade_m: int = 0
    grade_g: int = 0
    grade_gg: int = 0
    quantidade_total: int = 0
    atualizado_em: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class CamisetaPedidoResponse(BaseModel):
    id_pedido: int
    codigo_pedido: str
    nome_cliente: str
    id_cliente: Optional[int] = None
    id_modelo: int
    nome_modelo: Optional[str] = None
    grade_p: int
    grade_m: int
    grade_g: int
    grade_gg: int
    quantidade_total: int
    prazo_entrega: date
    valor_total: Decimal
    status_pedido: str
    observacoes: Optional[str] = None
    data_entrega_realizada: Optional[date] = None
    token_aprovacao: Optional[str] = None
    status_aprovacao_cliente: str = "Pendente"
    observacao_cliente: Optional[str] = None
    aprovado_pelo_cliente_em: Optional[datetime] = None
    status_pagamento: str = "Pendente"
    data_pagamento: Optional[date] = None
    criado_em: Optional[datetime] = None
    itens: List[PedidoItemResponse] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)

# ----------------- CORTE E RENDIMENTO (PCP) -----------------
class CamisetaOrdemProducaoCreate(BaseModel):
    codigo_op: Optional[str] = None  # ignorado: o servidor gera OP-AAAA-NNNN
    id_modelo: int
    id_pedido: Optional[int] = None
    cores: Optional[List[OpCorEntrada]] = None  # uma linha por cor do enfesto
    id_insumo_tecido: Optional[int] = None  # corpo antigo: uma malha só (a cor vem do rolo)
    # Mesma faixa da linha de enfesto: o corpo antigo não pode ser porta de entrada para
    # um peso que o corpo novo recusa.
    peso_malha_enviado_kg: Optional[Decimal] = Field(None, gt=0, le=PESO_ENFESTO_MAXIMO_KG)
    pecas_planejadas: Optional[int] = None

class CamisetaOrdemProducaoFinalizarCorte(BaseModel):
    cortes: Optional[List[CorteEntrada]] = None  # OP com cores
    pecas_reais_cortadas: Optional[int] = None  # só OP antiga (sem cores)

class CamisetaOrdemProducaoResponse(BaseModel):
    id_op: int
    codigo_op: str
    id_modelo: int
    nome_modelo: Optional[str] = None
    id_pedido: Optional[int] = None
    codigo_pedido: Optional[str] = None
    nome_cliente_pedido: Optional[str] = None
    id_insumo_tecido: Optional[int] = None
    nome_tecido: Optional[str] = None
    peso_malha_enviado_kg: Decimal
    pecas_planejadas: Optional[int] = None
    # Parâmetro gravado na abertura. Nulo nas OPs anteriores à coluna: aí vem a faixa
    # inferida, que é o que o dado permite afirmar (`int()` em pecas_planejadas trunca).
    consumo_teorico_kg_peca: Optional[Decimal] = None
    consumo_inferido_minimo: Optional[Decimal] = None
    consumo_inferido_maximo: Optional[Decimal] = None
    # Σ peso × preço do kg gravado por linha de enfesto. Nulo se faltar algum preço.
    custo_malha_total: Optional[Decimal] = None
    pecas_reais_cortadas: Optional[int] = None
    rendimento_real_pecas_kg: Optional[Decimal] = None
    status_op: str
    data_corte: Optional[datetime] = None
    criado_em: Optional[datetime] = None
    quantidade_enviada_costura: Optional[int] = 0
    saldo_disponivel_envio: Optional[int] = 0
    legada: bool = False
    cores: List[OpCorResponse] = Field(default_factory=list)
    cortes: List[OpCorteResponse] = Field(default_factory=list)
    tamanhos: List[TamanhoResponse] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)

# ----------------- COSTURA E FACÇÕES -----------------
class CamisetaCosturaFaccaoEnviar(BaseModel):
    id_op: int
    # `id_faccao` é o caminho certo; `nome_faccao` continua aceito (corpo antigo) e cai no
    # cadastro de nome equivalente, criando um só se a oficina for nova.
    id_faccao: Optional[int] = None
    nome_faccao: Optional[str] = Field(None, min_length=1, max_length=150)
    quantidade_enviada: Optional[int] = None  # só OP antiga (cortada sem cor e tamanho)
    itens: Optional[List[ItemEnvioEntrada]] = None  # OP cortada por SKU
    margem_seguranca_aviamentos_percentual: Decimal = Field(Decimal("3.00"), ge=0, le=100)
    # Preço combinado da costura. Sem ele, o retorno avisa que a despesa de facção não foi
    # gerada — melhor um aviso do que um custo de mão de obra que fica em zero calado.
    valor_por_peca: Optional[Decimal] = Field(None, ge=0)
    # Data real do envio. Vazio = momento do lançamento. Era fixa em `get_utc_now()`, e é
    # isso — mais do que pressa — que produzia remessa com intervalo de nove segundos.
    data_envio: Optional[date] = None
    data_prevista_retorno: Optional[date] = None
    observacoes: Optional[str] = None
    # Enviar mesmo com aviamento insuficiente no estoque registrado (saldo fica negativo);
    # sem isso o servidor responde 409 com as faltas.
    confirmar_saldo_insuficiente: bool = False

class CamisetaCosturaFaccaoRetornar(BaseModel):
    itens: List[ItemRetornoEntrada]  # por cor e tamanho; o que não vier conta como não devolvido
    data_retorno: Optional[date] = None  # vazio = momento do lançamento
    observacoes: Optional[str] = None
    # Registrar retorno com intervalo implausível desde o envio (lote que "voltou" em
    # minutos). Sem isso o servidor responde 409 pedindo a data real.
    confirmar_retorno_imediato: bool = False


class CamisetaCosturaValorPecaUpdate(BaseModel):
    valor_por_peca: Decimal = Field(..., gt=0)


class CamisetaCosturaFaccaoResponse(BaseModel):
    id_costura: int
    id_op: int
    codigo_op: Optional[str] = None
    nome_modelo: Optional[str] = None
    nome_faccao: str
    id_faccao: Optional[int] = None
    quantidade_enviada: int
    margem_seguranca_aviamentos_percentual: Decimal
    valor_por_peca: Optional[Decimal] = None
    custo_aviamentos_total: Optional[Decimal] = None  # instantâneo do dia do envio
    custo_faccao_total: Optional[Decimal] = None      # valor por peça × peças que voltaram
    id_despesa: Optional[int] = None                  # despesa gerada no retorno
    quantidade_retornada: Optional[int] = None
    perdas_pecas: Optional[int] = None
    saldo_aprovado: Optional[int] = None
    status: str
    data_envio: Optional[datetime] = None
    data_retorno: Optional[datetime] = None
    data_prevista_retorno: Optional[date] = None
    # Prazo medido: dias em facção (até o retorno, ou até hoje se pendente) e o que passou
    # da data prometida. `atrasada` é o atraso em forma de pergunta respondida.
    dias_em_costura: Optional[int] = None
    atraso_em_dias: Optional[int] = None
    atrasada: bool = False
    observacoes: Optional[str] = None
    avisos: List[str] = Field(default_factory=list)
    id_modelo: Optional[int] = None
    legada: bool = False
    itens: List[RemessaItemResponse] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)

# ----------------- REGISTRO FINANCEIRO -----------------
class CamisetaRegistroFinanceiroCreate(BaseModel):
    """Lançamento manual do mês: só o custo avulso e as observações são gravados.

    Faturamento, gasto e lucro são calculados pelo sistema; se vierem no corpo,
    são ignorados.

    Campo omitido é campo não alterado: salvar só a observação não apaga o custo
    avulso que já estava gravado. Para zerar o avulso, mande 0.
    """
    mes_ano: str
    outros_custos_avulsos: Optional[Decimal] = None
    observacoes: Optional[str] = None

class CamisetaRegistroFinanceiroResponse(BaseModel):
    id_registro: Optional[int] = None  # nulo quando o mês não tem lançamento manual
    mes_ano: str
    valor_gasto_materiais: Decimal
    faturamento_receita: Decimal
    outros_custos_avulsos: Decimal = Decimal("0.00")
    total_despesas_operacionais: Decimal
    lucro_liquido: Decimal
    observacoes: Optional[str] = None
    criado_em: Optional[datetime] = None
    qtd_pedidos_entregues: int = 0
    qtd_entradas: int = 0
    qtd_despesas: int = 0
    total_despesas_lancadas: Decimal = Decimal("0.00")
    despesas_pagas: Decimal = Decimal("0.00")
    despesas_pendentes: Decimal = Decimal("0.00")
    receita_recebida: Decimal = Decimal("0.00")
    receita_a_receber: Decimal = Decimal("0.00")
    model_config = ConfigDict(from_attributes=True)

# ----------------- SUGESTÃO DE COMPRA DE INSUMOS -----------------
class CamisetaLinhaSugestaoResponse(BaseModel):
    """O que falta de um insumo para os pedidos que vão entrar em produção."""
    id_insumo: int
    codigo: str
    descricao: str
    unidade: str
    nome_cor: Optional[str] = None
    necessario: Decimal
    saldo_atual: Decimal
    estoque_minimo: Decimal
    comprar: Decimal
    preco_referencia: Decimal
    origem_preco: str
    custo_estimado: Decimal
    pecas: int
    embalagens: int = 0
    sobra: Decimal = Decimal("0")
    model_config = ConfigDict(from_attributes=True)


class CamisetaPedidoConsideradoResponse(BaseModel):
    codigo_pedido: str
    nome_cliente: str
    status_pedido: str
    prazo_entrega: Optional[date] = None
    pecas: int
    conta_tecido: bool
    pecas_pendentes_aviamento: int
    model_config = ConfigDict(from_attributes=True)


class CamisetaSugestaoCompraResponse(BaseModel):
    tecidos: List[CamisetaLinhaSugestaoResponse]
    aviamentos: List[CamisetaLinhaSugestaoResponse]
    total_estimado: Decimal
    pedidos_considerados: List[CamisetaPedidoConsideradoResponse]
    alertas: List[str]
    model_config = ConfigDict(from_attributes=True)


class CamisetaApuracaoMensalResponse(BaseModel):
    mes_ano: str
    tem_dados_reais: bool
    gasto_materiais_real: Decimal
    faturamento_vendas_real: Decimal
    outros_custos: Decimal
    lucro_apurado: Decimal
    qtd_entradas_estoque: int
    qtd_pedidos_vendas: int


class CamisetaDespesaCreate(BaseModel):
    mes_ano: str
    categoria: str
    descricao: str
    valor: Decimal = Field(..., gt=0)
    data_vencimento: Optional[date] = None
    data_pagamento: Optional[date] = None
    status_pagamento: str = "Pago"


class CamisetaDespesaPagar(BaseModel):
    data_pagamento: Optional[date] = None


class CamisetaDespesaResponse(BaseModel):
    id_despesa: int
    mes_ano: str
    categoria: str
    descricao: str
    valor: Decimal
    data_vencimento: Optional[date] = None
    data_pagamento: Optional[date] = None
    status_pagamento: str
    criado_em: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class CamisetaPedidoPagamentoUpdate(BaseModel):
    status_pagamento: str
    data_pagamento: Optional[date] = None


class CamisetaPedidoFinanceiroItem(BaseModel):
    id_pedido: int
    codigo_pedido: str
    nome_cliente: str
    valor_total: Decimal
    data_entrega_realizada: Optional[date] = None
    status_pagamento: str
    data_pagamento: Optional[date] = None


class CamisetaDreMensalResponse(BaseModel):
    mes_ano: str
    faturamento_entregas: Decimal
    receita_recebida: Decimal
    receita_a_receber: Decimal
    # `gasto_materiais` são as **compras** do mês — caixa. Fica, porque é o desembolso real,
    # mas deixa de ser apresentado como custo do período: para isso existe o CMV.
    gasto_materiais: Decimal
    # ----- regime de caixa: o que entrou menos o que saiu -----
    caixa_entradas: Decimal = Decimal("0.00")
    caixa_saidas: Decimal = Decimal("0.00")
    caixa_resultado: Decimal = Decimal("0.00")
    # ----- regime de competência: o que foi ganho menos o que foi consumido -----
    competencia_receita: Decimal = Decimal("0.00")
    competencia_cmv: Decimal = Decimal("0.00")
    competencia_despesas: Decimal = Decimal("0.00")
    competencia_resultado: Decimal = Decimal("0.00")
    # ----- de onde vem o CMV, e o que falta para fechá-lo -----
    cmv_malha: Decimal = Decimal("0.00")
    cmv_aviamentos: Decimal = Decimal("0.00")
    cmv_faccao: Decimal = Decimal("0.00")
    cmv_completo: bool = True
    ops_sem_instantaneo: int = 0
    remessas_sem_instantaneo: int = 0
    margem_bruta: Decimal
    total_despesas_lancadas: Decimal
    despesas_pagas: Decimal
    despesas_pendentes: Decimal
    outros_custos_avulsos: Decimal
    total_despesas_operacionais: Decimal
    lucro_liquido: Decimal
    margem_liquida_percentual: Decimal
    despesas_por_categoria: dict[str, Decimal] = Field(default_factory=dict)
    despesas: List[CamisetaDespesaResponse] = Field(default_factory=list)
    pedidos_do_mes: List[CamisetaPedidoFinanceiroItem] = Field(default_factory=list)

# ----------------- DASHBOARD -----------------
class CamisetaCardDestaque(BaseModel):
    producao_total_acumulada: int
    # Total de insumos que pedem atenção = esgotados + críticos + negativos. O número
    # continua o mesmo de antes; o que mudou é que agora vem quebrado nos três estados,
    # porque "saldo zero" está *em* ruptura e "abaixo do mínimo" é o aviso antes dela.
    estoque_critico_quantidade: int
    insumos_esgotados: int = 0          # saldo igual a zero
    insumos_criticos: int = 0           # saldo entre zero e o mínimo, exclusive de zero
    insumos_saldo_negativo: int = 0     # saldo abaixo de zero: falta lançar nota
    tecido_maior_rendimento: Optional[str] = None   # nulo enquanto não houver corte registrado
    rendimento_medio_tecido: Optional[Decimal] = None
    estoque_pronto_total: Optional[int] = 0
    total_entregue_acumulado: Optional[int] = 0
    # Rendimento têxtil. Apurado e teórico são grandezas diferentes e andam sempre juntos:
    # o card antigo mostrava um número só, rotulado "Rendimento Real Apurado", sem teórico
    # ao lado e sem desvio. O apurado é Σ peças ÷ Σ kg das linhas de enfesto; o teórico sai
    # da previsão gravada em cada OP, que preserva o parâmetro vigente no dia da abertura.
    rendimento_apurado_pecas_kg: Optional[Decimal] = None
    rendimento_teorico_pecas_kg: Optional[Decimal] = None
    desvio_rendimento_percentual: Optional[Decimal] = None
    peso_enfestado_kg: Decimal = Decimal("0.000")
    pecas_cortadas_apuradas: int = 0
    # Quantos tipos de malha o indicador tem para comparar. Com um só não existe "tecido de
    # maior rendimento": existe um tecido, e o card precisa dizer isso.
    tipos_de_malha_comparados: int = 0
    melhor_malha_codigo: Optional[str] = None
    melhor_malha_cor: Optional[str] = None
    melhor_malha_rendimento: Optional[Decimal] = None

class CamisetaRendimentoGrupo(BaseModel):
    """Uma linha do quadro de rendimento: por código de malha ou por tipo de malha."""
    chave: str
    codigo: Optional[str] = None
    tipo: Optional[str] = None
    cor: Optional[str] = None
    peso_kg: Decimal
    pecas: int
    rendimento_pecas_kg: Optional[Decimal] = None


class CamisetaRendimentoResponse(BaseModel):
    """Quadro completo, em lugar de um único vencedor — é o que a gestão usa para decidir."""
    rendimento_apurado_pecas_kg: Optional[Decimal] = None
    rendimento_teorico_pecas_kg: Optional[Decimal] = None
    desvio_rendimento_percentual: Optional[Decimal] = None
    peso_enfestado_kg: Decimal
    pecas_cortadas: int
    pecas_previstas: int
    tipos_de_malha_comparados: int
    por_malha: List[CamisetaRendimentoGrupo] = []
    por_tipo: List[CamisetaRendimentoGrupo] = []


class CamisetaItemFinanceiroMensal(BaseModel):
    mes_ano: str
    mes_nome: Optional[str] = None
    materiais_gastos: Decimal # Saídas (compra matéria-prima)
    lucro_liquido: Decimal    # Entradas líquidas
    faturamento: Decimal      # Faturamento bruto (total ganho)

class CamisetaDashboardCompletoResponse(BaseModel):
    cards: CamisetaCardDestaque
    grafico_financeiro_12_meses: List[CamisetaItemFinanceiroMensal]
