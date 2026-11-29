# app/services/camisetas/consumo.py
"""O consumo de malha por peça: uma autoridade só, e o instantâneo que a OP guarda.

Duas regras vivem aqui.

**Uma autoridade.** O parâmetro de consumo de malha é `CamisetaModelo.consumo_tecido_kg`.
A linha de malha da ficha técnica é a mesma informação em outro lugar: era editável,
aparecia na tela e era ignorada por todo o cálculo, então as duas podiam divergir sem
aviso — e divergiam (ficha 0,1800 contra consumo 0,2000 no modelo 2 da base real). Agora a
escrita por qualquer um dos dois caminhos alinha o outro, e a resposta da ficha sempre
apresenta o número do modelo.

**Um instantâneo.** Quem decide o que é malha é a **categoria do insumo**, campo
controlado, e não o `tipo_insumo`, que é texto livre: a ficha real diz "Tecido / Ribana",
e o código antigo procurava a palavra "Tecido Principal".
"""
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Optional

from app.models.camisetas import CamisetaFichaTecnica, CamisetaModelo, CamisetaOrdemProducao
from app.schemas.camisetas import CamisetaFichaTecnicaResponse
from app.services.camisetas.insumos import CATEGORIA_ROLO_TECIDO

CASAS_DO_CONSUMO = Decimal("0.00001")
DUAS_CASAS = Decimal("0.01")
ZERO = Decimal("0")


def e_item_de_malha(item: CamisetaFichaTecnica) -> bool:
    """Item da ficha que aponta para um rolo de malha — pela categoria, não pelo nome."""
    return item.insumo is not None and item.insumo.categoria == CATEGORIA_ROLO_TECIDO


def sincronizar_consumo_da_malha(modelo: CamisetaModelo) -> None:
    """Alinha toda linha de malha da ficha ao parâmetro do modelo.

    Chamado depois de qualquer escrita no consumo do modelo. A coluna da ficha continua
    existindo (a tela lista por ali), mas deixa de poder discordar.
    """
    for item in modelo.fichas_tecnicas:
        if e_item_de_malha(item):
            item.consumo_unitario = modelo.consumo_tecido_kg


def montar_resposta_ficha(item: CamisetaFichaTecnica) -> CamisetaFichaTecnicaResponse:
    """Resposta de um item da ficha; em linha de malha, o consumo vem do modelo.

    A sincronização já mantém a coluna alinhada. Apresentar o número do modelo mesmo assim
    é o que garante que uma linha gravada antes da correção — ou por fora da aplicação —
    não volte a mostrar um valor que o cálculo não usa.
    """
    de_malha = e_item_de_malha(item)
    consumo = item.modelo.consumo_tecido_kg if de_malha and item.modelo else item.consumo_unitario
    return CamisetaFichaTecnicaResponse(
        id_ficha=item.id_ficha,
        id_modelo=item.id_modelo,
        id_insumo=item.id_insumo,
        tipo_insumo=item.tipo_insumo,
        descricao_insumo=item.descricao_insumo,
        consumo_unitario=consumo,
        unidade_medida=item.unidade_medida,
        custo_unitario_estimado=item.custo_unitario_estimado or ZERO,
        definido_no_modelo=de_malha,
    )


def intervalo_de_consumo_inferido(peso_kg, pecas_planejadas) -> Optional[tuple[Decimal, Decimal]]:
    """Faixa de consumo que explica a previsão de uma OP aberta antes do instantâneo.

    `pecas_planejadas = int(peso / consumo)` **trunca**, então a reconstrução não devolve
    um valor, devolve um intervalo: de `peso / (previstas + 1)` (exclusive) a
    `peso / previstas` (inclusive). Com 140 kg e 700 peças, o consumo está entre 0,19972 e
    0,20000 kg/peça — escrever "0,200" seria inventar uma precisão que o dado não tem.

    Os dois extremos são arredondados **para dentro** do intervalo (teto no mínimo, piso no
    máximo), de modo que qualquer número apresentado seja de fato possível. Na prática a
    coluna do modelo guarda 4 casas, o que estreita a faixa a 0,1998–0,2000; a faixa aqui
    não depende dessa escala de propósito.
    """
    if not pecas_planejadas or pecas_planejadas <= 0 or peso_kg is None:
        return None
    peso = Decimal(str(peso_kg))
    if peso <= ZERO:
        return None
    minimo = (peso / Decimal(pecas_planejadas + 1)).quantize(CASAS_DO_CONSUMO, rounding=ROUND_CEILING)
    maximo = (peso / Decimal(pecas_planejadas)).quantize(CASAS_DO_CONSUMO, rounding=ROUND_FLOOR)
    return minimo, maximo


def custo_da_malha(op: CamisetaOrdemProducao) -> Optional[Decimal]:
    """Σ peso × preço do kg gravado na abertura, ou nulo se algum preço não foi gravado.

    Nulo e não soma parcial: metade do custo apresentado como total é pior do que nenhum
    número. OP aberta antes desta mudança não tem o instantâneo e fica sem custo — o preço
    corrente do rolo não serve, porque já mudou com as notas que entraram depois.
    """
    if not op.cores:
        return None
    total = ZERO
    for linha in op.cores:
        if linha.preco_kg_no_momento is None:
            return None
        total += Decimal(str(linha.peso_kg or 0)) * Decimal(str(linha.preco_kg_no_momento))
    return total.quantize(DUAS_CASAS, rounding=ROUND_HALF_UP)
