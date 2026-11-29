# app/services/camisetas/rendimento.py
"""Apuração do rendimento têxtil: peças por quilo, medido onde o dado existe de verdade.

A unidade de medida é a **linha de enfesto** (`CamisetaOpCor`): uma cor, um rolo, um peso
pesado na mesa. Não é a OP. Uma OP de sete cores tem sete pesos e sete contagens, e
`CamisetaOrdemProducao.id_insumo_tecido` guarda apenas o primeiro rolo — medir por OP
credita o enfesto inteiro a uma malha só.

Dois números, sempre separados:

- **apurado**: Σ peças cortadas ÷ Σ quilos enfestados. Agregado por massa, nunca média dos
  rendimentos de cada OP: média simples dá o mesmo peso a um enfesto de 18 kg e a um de
  140 kg.
- **teórico**: Σ peças previstas ÷ Σ quilos, onde a previsão é a que ficou gravada na OP na
  abertura. É a única base reproduzível, porque o consumo do modelo muda com o tempo e a
  previsão guardada preserva o parâmetro vigente naquele dia.
"""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.camisetas import CamisetaInsumo, CamisetaOrdemProducao
from app.models.camisetas_sku import CamisetaOpCor, CamisetaOpCorte, CamisetaVariacao

DUAS_CASAS = Decimal("0.01")
TRES_CASAS = Decimal("0.001")
ZERO = Decimal("0")


def _duas_casas(valor: Decimal) -> Decimal:
    return valor.quantize(DUAS_CASAS, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class GrupoDeRendimento:
    """Rendimento somado de um recorte: um código de malha, ou um tipo de malha."""
    chave: str
    codigo: Optional[str]
    tipo: Optional[str]
    cor: Optional[str]
    peso: Decimal
    pecas: int

    @property
    def rendimento(self) -> Optional[Decimal]:
        if self.peso <= ZERO:
            return None
        return _duas_casas(Decimal(self.pecas) / self.peso)


@dataclass(frozen=True)
class ApuracaoDeRendimento:
    peso_apurado: Decimal = ZERO
    pecas_apuradas: int = 0
    peso_previsto: Decimal = ZERO
    pecas_previstas: int = 0
    por_malha: list[GrupoDeRendimento] = field(default_factory=list)
    por_tipo: list[GrupoDeRendimento] = field(default_factory=list)

    @property
    def _apurado_bruto(self) -> Optional[Decimal]:
        if self.peso_apurado <= ZERO:
            return None
        return Decimal(self.pecas_apuradas) / self.peso_apurado

    @property
    def _teorico_bruto(self) -> Optional[Decimal]:
        if self.peso_previsto <= ZERO or self.pecas_previstas <= 0:
            return None
        return Decimal(self.pecas_previstas) / self.peso_previsto

    @property
    def rendimento_apurado(self) -> Optional[Decimal]:
        bruto = self._apurado_bruto
        return None if bruto is None else _duas_casas(bruto)

    @property
    def rendimento_teorico(self) -> Optional[Decimal]:
        bruto = self._teorico_bruto
        return None if bruto is None else _duas_casas(bruto)

    @property
    def desvio_percentual(self) -> Optional[Decimal]:
        """Quanto o apurado ficou acima (+) ou abaixo (−) do que a previsão da OP dizia.

        Calculado sobre as razões brutas, não sobre os valores já arredondados para duas
        casas: arredondar antes de dividir propaga o erro do arredondamento para dentro do
        percentual. Com os números reais da base — 5,19207 contra 5,06402 — a diferença é
        de 2,53% para 2,57%, e é o 2,53% que está certo.
        """
        teorico, apurado = self._teorico_bruto, self._apurado_bruto
        if teorico is None or apurado is None or teorico <= ZERO:
            return None
        return _duas_casas((apurado - teorico) / teorico * Decimal("100"))

    @property
    def tipos_comparados(self) -> int:
        """Quantos tipos de malha o indicador tem para comparar.

        Com um só, não há "tecido de maior rendimento" — há um tecido. O card precisa
        saber disso para dizer a verdade em vez de eleger um vencedor de si mesmo.
        """
        return len(self.por_tipo)


def _pecas_por_op_e_cor(db: Session) -> dict[tuple[int, int], int]:
    linhas = (
        db.query(
            CamisetaOpCorte.id_op,
            CamisetaVariacao.id_cor,
            func.coalesce(func.sum(CamisetaOpCorte.quantidade), 0),
        )
        .join(CamisetaVariacao, CamisetaVariacao.id_variacao == CamisetaOpCorte.id_variacao)
        .group_by(CamisetaOpCorte.id_op, CamisetaVariacao.id_cor)
        .all()
    )
    return {(id_op, id_cor): int(total or 0) for id_op, id_cor, total in linhas}


@dataclass(frozen=True)
class _Medicao:
    """Um par peso/peças já atribuído ao rolo que o produziu."""
    insumo: Optional[CamisetaInsumo]
    peso: Decimal
    pecas: int


def _medicoes_das_linhas_de_enfesto(db: Session) -> list[_Medicao]:
    pecas_por_cor = _pecas_por_op_e_cor(db)
    linhas = db.query(CamisetaOpCor).options(joinedload(CamisetaOpCor.tecido)).all()
    return [
        _Medicao(
            insumo=linha.tecido,
            peso=Decimal(str(linha.peso_kg or 0)),
            pecas=pecas_por_cor.get((linha.id_op, linha.id_cor), 0),
        )
        for linha in linhas
    ]


def _medicoes_das_ops_sem_cores(db: Session) -> list[_Medicao]:
    """OP cortada antes do corte por cor e tamanho: peso e peças ficaram na própria OP.

    Ignorá-las esconderia produção real do indicador — o mesmo tipo de perda silenciosa
    que este módulo existe para corrigir.
    """
    ops = (
        db.query(CamisetaOrdemProducao)
        .options(joinedload(CamisetaOrdemProducao.cores), joinedload(CamisetaOrdemProducao.tecido))
        .filter(CamisetaOrdemProducao.pecas_reais_cortadas.isnot(None))
        .all()
    )
    return [
        _Medicao(
            insumo=op.tecido,
            peso=Decimal(str(op.peso_malha_enviado_kg or 0)),
            pecas=int(op.pecas_reais_cortadas or 0),
        )
        for op in ops
        if not op.cores
    ]


def _agrupar(medicoes: list[_Medicao], por_tipo: bool) -> list[GrupoDeRendimento]:
    acumulado: dict[str, dict] = {}
    for m in medicoes:
        if m.insumo is None:
            continue  # rolo excluído do cadastro: sem como atribuir
        chave = (m.insumo.tipo_malha_ou_aviamento or "—") if por_tipo else m.insumo.codigo
        atual = acumulado.setdefault(chave, {
            "codigo": None if por_tipo else m.insumo.codigo,
            "tipo": m.insumo.tipo_malha_ou_aviamento,
            "cor": None if por_tipo else (m.insumo.cor or None),
            "peso": ZERO,
            "pecas": 0,
        })
        atual["peso"] += m.peso
        atual["pecas"] += m.pecas
    grupos = [
        GrupoDeRendimento(
            chave=chave, codigo=dados["codigo"], tipo=dados["tipo"], cor=dados["cor"],
            peso=dados["peso"].quantize(TRES_CASAS, rounding=ROUND_HALF_UP), pecas=dados["pecas"],
        )
        for chave, dados in acumulado.items()
    ]
    # Maior rendimento primeiro; grupo sem peça medida vai para o fim em vez de liderar.
    return sorted(grupos, key=lambda g: (g.rendimento or ZERO, g.peso), reverse=True)


def apurar_rendimento(db: Session) -> ApuracaoDeRendimento:
    """Apuração completa: agregado, teórico, desvio e os quadros por malha e por tipo."""
    medicoes = _medicoes_das_linhas_de_enfesto(db) + _medicoes_das_ops_sem_cores(db)
    # Linha enfestada e ainda não cortada tem peso e zero peça: entraria como rendimento
    # zero e derrubaria o agregado sem ter medido nada.
    medidas = [m for m in medicoes if m.pecas > 0 and m.peso > ZERO]

    previstas = (
        db.query(
            func.coalesce(func.sum(CamisetaOrdemProducao.pecas_planejadas), 0),
            func.coalesce(func.sum(CamisetaOrdemProducao.peso_malha_enviado_kg), 0),
        )
        .filter(
            CamisetaOrdemProducao.pecas_reais_cortadas.isnot(None),
            CamisetaOrdemProducao.pecas_planejadas.isnot(None),
        )
        .one()
    )

    return ApuracaoDeRendimento(
        peso_apurado=sum((m.peso for m in medidas), ZERO).quantize(TRES_CASAS, rounding=ROUND_HALF_UP),
        pecas_apuradas=sum(m.pecas for m in medidas),
        pecas_previstas=int(previstas[0] or 0),
        peso_previsto=Decimal(str(previstas[1] or 0)),
        por_malha=_agrupar(medidas, por_tipo=False),
        por_tipo=_agrupar(medidas, por_tipo=True),
    )
