# app/services/camisetas/estoque.py
"""Regras de estoque do segmento Camisetas."""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import FUSO_HORARIO
from app.core.erros import ErroNegocio
from app.models.camisetas import CamisetaInsumo, get_utc_now
from app.services.camisetas.insumos import CATEGORIA_ROLO_TECIDO

DUAS_CASAS = Decimal("0.01")
ZERO = Decimal("0")


def momento_da_nota(data_nota: Optional[date]) -> datetime:
    """Instante UTC em que a nota fiscal deve ser gravada.

    A data informada vale como o início daquele dia no fuso do negócio — a mesma
    convenção que a apuração mensal usa para recortar o mês. É isso que faz uma nota
    de agosto lançada em novembro cair em agosto no financeiro.

    Sem data informada, usa o momento do lançamento.
    """
    if data_nota is None:
        return get_utc_now()
    if data_nota > datetime.now(FUSO_HORARIO).date():
        raise ErroNegocio(400, "A data da nota fiscal não pode ser futura.")
    inicio_do_dia = datetime(data_nota.year, data_nota.month, data_nota.day, tzinfo=FUSO_HORARIO)
    return inicio_do_dia.astimezone(timezone.utc)


def calcular_custo_medio(saldo_anterior: Decimal, custo_anterior: Decimal,
                         quantidade: Decimal, valor_total: Decimal) -> Decimal:
    """Custo médio ponderado depois de uma entrada de nota fiscal.

    - Entrada sem valor (bonificação, ajuste) não altera o custo.
    - Saldo zero ou negativo: o custo passa a ser o da própria nota.
    """
    if valor_total <= ZERO:
        return custo_anterior
    if saldo_anterior > ZERO:
        novo_custo = (saldo_anterior * custo_anterior + valor_total) / (saldo_anterior + quantidade)
    else:
        novo_custo = valor_total / quantidade
    return novo_custo.quantize(DUAS_CASAS, rounding=ROUND_HALF_UP)


TRES_CASAS = Decimal("0.001")
AVISO_SEM_AVIAMENTOS = (
    "A ficha técnica deste modelo não tem aviamentos ligados ao estoque; nenhum aviamento foi baixado."
)


@dataclass(frozen=True)
class NecessidadeAviamento:
    insumo: CamisetaInsumo
    quantidade: Decimal


@dataclass(frozen=True)
class FaltaAviamento:
    codigo: str
    descricao: str
    necessario: Decimal
    disponivel: Decimal
    unidade: str

    def para_dict(self) -> dict:
        return {
            "codigo": self.codigo,
            "descricao": self.descricao,
            "necessario": float(self.necessario),
            "disponivel": float(self.disponivel),
            "unidade": self.unidade,
        }


def calcular_necessidades(itens_ficha, quantidade_pecas: int, margem_percentual: Decimal) -> list[NecessidadeAviamento]:
    """Consumo de cada aviamento ligado ao estoque para o lote, já com a margem de segurança.

    Itens que apontam para o mesmo insumo são somados. São ignorados os itens sem insumo e
    os que apontam para rolo de malha: a malha já saiu do estoque no enfesto, pelo peso
    real pesado na mesa, e baixá-la outra vez aqui drenaria o saldo sem contrapartida
    física. Filtrar pela categoria, e não pelo nome do tipo, é o que torna a regra à prova
    de como o usuário resolveu nomear o item na ficha.
    """
    multiplicador = Decimal("1") + Decimal(str(margem_percentual)) / Decimal("100")
    insumos = {}
    totais = {}
    for item in itens_ficha:
        if item.insumo is None or item.insumo.categoria == CATEGORIA_ROLO_TECIDO:
            continue
        chave = item.insumo.id_insumo
        insumos[chave] = item.insumo
        consumo = Decimal(str(item.consumo_unitario)) * quantidade_pecas * multiplicador
        totais[chave] = totais.get(chave, ZERO) + consumo
    return [
        NecessidadeAviamento(insumo=insumos[chave], quantidade=total.quantize(TRES_CASAS, rounding=ROUND_HALF_UP))
        for chave, total in totais.items()
    ]


def custo_das_necessidades(necessidades: list[NecessidadeAviamento]) -> Decimal:
    """Quanto custa, pelo custo médio de hoje, o aviamento que está sendo baixado.

    Calculado no momento da baixa porque é ali que o preço vale: o custo médio do insumo
    muda a cada nota de compra, e sem este instantâneo o custo de uma remessa antiga
    mudaria sozinho. É a parcela de aviamento do CMV (ver services/camisetas/regimes.py).
    """
    total = sum(
        (n.quantidade * Decimal(str(n.insumo.preco_custo_medio or 0)) for n in necessidades),
        ZERO,
    )
    return total.quantize(DUAS_CASAS, rounding=ROUND_HALF_UP)


def listar_faltas(necessidades: list[NecessidadeAviamento]) -> list[FaltaAviamento]:
    return [
        FaltaAviamento(
            codigo=n.insumo.codigo,
            descricao=n.insumo.tipo_malha_ou_aviamento,
            necessario=n.quantidade,
            disponivel=Decimal(str(n.insumo.saldo_atual or 0)),
            unidade=n.insumo.unidade_medida,
        )
        for n in necessidades
        if Decimal(str(n.insumo.saldo_atual or 0)) < n.quantidade
    ]


def aplicar_baixa(necessidades: list[NecessidadeAviamento]) -> None:
    """Baixa os aviamentos do estoque; o saldo pode ficar negativo (pendência de inventário)."""
    for n in necessidades:
        n.insumo.saldo_atual = Decimal(str(n.insumo.saldo_atual or 0)) - n.quantidade
        n.insumo.atualizado_em = get_utc_now()
