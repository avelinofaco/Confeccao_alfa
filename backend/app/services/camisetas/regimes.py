# app/services/camisetas/regimes.py
"""O resultado do mês em dois regimes, e o CMV do consumo efetivo.

A apuração antiga somava `faturamento − compras do mês − despesas` e chamava o resto de
lucro. Compra de material não é custo do período: é troca de dinheiro por estoque. Em
novembro de 2026 isso produz R$ 15.728 de faturamento contra R$ 32.925 de compras —
prejuízo de R$ 17.197 num mês em que tudo o que se produziu foi vendido com margem, porque
metade daquela malha está no galpão.

Aqui as duas apurações têm nome próprio e nunca se misturam:

**Caixa** — o que entrou menos o que saiu:
  entradas = pedidos **pagos** no mês · saídas = notas de insumo do mês + despesas **pagas**.

**Competência** — o que foi ganho menos o que foi consumido:
  receita = pedidos **entregues** no mês · custo = CMV · despesas = operacionais do mês.

O **CMV** é o consumo efetivo, montado dos instantâneos de preço:

| Parcela | De onde vem |
| --- | --- |
| malha | `CamisetaOpCor.preco_kg_no_momento` × peso, nas OPs enfestadas no mês |
| aviamentos | `CamisetaCosturaFaccao.custo_aviamentos_total`, nas remessas enviadas no mês |
| facção | despesas de categoria `FACCAO` do mês |

A facção entra **só** no CMV. Somá-la outra vez nas despesas operacionais dobraria o custo
da mão de obra, e é o tipo de erro que ninguém vê numa linha de total.

OP sem instantâneo não entra e **marca o mês como incompleto**: o custo daquele enfesto não
é reconstruível (o preço de hoje já mudou com as notas que entraram depois), e número
parcial apresentado como apuração engana mais do que a ausência dele.
"""
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.camisetas import (
    CamisetaCosturaFaccao,
    CamisetaDespesa,
    CamisetaEntradaInsumo,
    CamisetaOrdemProducao,
    CamisetaPedido,
)
from app.services.camisetas.meses import (
    ZERO,
    decimal_2,
    limites_em_datas,
    limites_em_utc,
    validar_mes_ano,
)

CATEGORIA_FACCAO = "FACCAO"
STATUS_PAGO = "Pago"


@dataclass(frozen=True)
class CmvDoMes:
    """Custo do que foi efetivamente consumido no mês, e o que falta para fechá-lo."""
    malha: Decimal = ZERO
    aviamentos: Decimal = ZERO
    faccao: Decimal = ZERO
    ops_sem_instantaneo: int = 0
    remessas_sem_instantaneo: int = 0

    @property
    def total(self) -> Decimal:
        return decimal_2(self.malha + self.aviamentos + self.faccao)

    @property
    def completo(self) -> bool:
        return self.ops_sem_instantaneo == 0 and self.remessas_sem_instantaneo == 0


@dataclass(frozen=True)
class ResultadoPorRegime:
    mes_ano: str
    caixa_entradas: Decimal
    caixa_saidas: Decimal
    competencia_receita: Decimal
    competencia_despesas: Decimal
    cmv: CmvDoMes

    @property
    def caixa_resultado(self) -> Decimal:
        return decimal_2(self.caixa_entradas - self.caixa_saidas)

    @property
    def competencia_cmv(self) -> Decimal:
        return self.cmv.total

    @property
    def competencia_resultado(self) -> Decimal:
        return decimal_2(self.competencia_receita - self.cmv.total - self.competencia_despesas)


def _custo_da_malha_do_mes(db: Session, ano: int, mes: int) -> tuple[Decimal, int]:
    """Malha enfestada no mês, pelo preço gravado na abertura da OP.

    O consumo da malha acontece no **enfesto** — é ali que o peso sai do rolo —, então a
    janela é a da criação da OP, não a do corte nem a da venda.
    """
    inicio, fim = limites_em_utc(ano, mes)
    ops = (
        db.query(CamisetaOrdemProducao)
        .options(joinedload(CamisetaOrdemProducao.cores))
        .filter(CamisetaOrdemProducao.criado_em >= inicio, CamisetaOrdemProducao.criado_em < fim)
        .all()
    )
    total, sem_instantaneo = ZERO, 0
    for op in ops:
        linhas = op.cores or []
        if not linhas or any(linha.preco_kg_no_momento is None for linha in linhas):
            sem_instantaneo += 1
            continue
        total += sum(
            (Decimal(str(linha.peso_kg or 0)) * Decimal(str(linha.preco_kg_no_momento)) for linha in linhas),
            ZERO,
        )
    return decimal_2(total), sem_instantaneo


def _custo_dos_aviamentos_do_mes(db: Session, ano: int, mes: int) -> tuple[Decimal, int]:
    """Aviamentos baixados no mês, pelo custo médio do dia do envio."""
    inicio, fim = limites_em_utc(ano, mes)
    remessas = (
        db.query(CamisetaCosturaFaccao.custo_aviamentos_total)
        .filter(CamisetaCosturaFaccao.data_envio >= inicio, CamisetaCosturaFaccao.data_envio < fim)
        .all()
    )
    total = sum((decimal_2(valor) for (valor,) in remessas if valor is not None), ZERO)
    sem_instantaneo = sum(1 for (valor,) in remessas if valor is None)
    return decimal_2(total), sem_instantaneo


def _custo_da_faccao_do_mes(db: Session, mes_ano: str) -> Decimal:
    total = (
        db.query(func.coalesce(func.sum(CamisetaDespesa.valor), 0))
        .filter(CamisetaDespesa.mes_ano == mes_ano, CamisetaDespesa.categoria == CATEGORIA_FACCAO)
        .scalar()
    )
    return decimal_2(total)


def cmv_do_mes(db: Session, mes_ano: str) -> CmvDoMes:
    ano, mes = validar_mes_ano(mes_ano)
    malha, ops_sem = _custo_da_malha_do_mes(db, ano, mes)
    aviamentos, remessas_sem = _custo_dos_aviamentos_do_mes(db, ano, mes)
    return CmvDoMes(
        malha=malha,
        aviamentos=aviamentos,
        faccao=_custo_da_faccao_do_mes(db, mes_ano),
        ops_sem_instantaneo=ops_sem,
        remessas_sem_instantaneo=remessas_sem,
    )


def _entradas_de_caixa(db: Session, ano: int, mes: int) -> Decimal:
    """Pedidos pagos no mês. Entrega sem pagamento não é caixa; é a receber."""
    inicio, fim = limites_em_datas(ano, mes)
    total = (
        db.query(func.coalesce(func.sum(CamisetaPedido.valor_total), 0))
        .filter(
            CamisetaPedido.status_pagamento == STATUS_PAGO,
            CamisetaPedido.data_pagamento >= inicio,
            CamisetaPedido.data_pagamento < fim,
        )
        .scalar()
    )
    return decimal_2(total)


def _saidas_de_caixa(db: Session, ano: int, mes: int) -> Decimal:
    """Notas de insumo do mês mais despesas pagas no mês — o desembolso, não o consumo."""
    inicio_utc, fim_utc = limites_em_utc(ano, mes)
    compras = (
        db.query(func.coalesce(func.sum(CamisetaEntradaInsumo.valor_total), 0))
        .filter(CamisetaEntradaInsumo.data_entrada >= inicio_utc, CamisetaEntradaInsumo.data_entrada < fim_utc)
        .scalar()
    )
    inicio, fim = limites_em_datas(ano, mes)
    despesas = (
        db.query(func.coalesce(func.sum(CamisetaDespesa.valor), 0))
        .filter(
            CamisetaDespesa.status_pagamento == STATUS_PAGO,
            CamisetaDespesa.data_pagamento >= inicio,
            CamisetaDespesa.data_pagamento < fim,
        )
        .scalar()
    )
    return decimal_2(Decimal(str(compras or 0)) + Decimal(str(despesas or 0)))


def _receita_por_competencia(db: Session, ano: int, mes: int) -> Decimal:
    inicio, fim = limites_em_datas(ano, mes)
    total = (
        db.query(func.coalesce(func.sum(CamisetaPedido.valor_total), 0))
        .filter(
            CamisetaPedido.data_entrega_realizada >= inicio,
            CamisetaPedido.data_entrega_realizada < fim,
        )
        .scalar()
    )
    return decimal_2(total)


def _despesas_operacionais_do_mes(db: Session, mes_ano: str) -> Decimal:
    """Despesas do mês **menos** a facção, que já está dentro do CMV."""
    total = (
        db.query(func.coalesce(func.sum(CamisetaDespesa.valor), 0))
        .filter(CamisetaDespesa.mes_ano == mes_ano, CamisetaDespesa.categoria != CATEGORIA_FACCAO)
        .scalar()
    )
    return decimal_2(total)


def resultado_por_regime(db: Session, mes_ano: str) -> ResultadoPorRegime:
    ano, mes = validar_mes_ano(mes_ano)
    return ResultadoPorRegime(
        mes_ano=mes_ano,
        caixa_entradas=_entradas_de_caixa(db, ano, mes),
        caixa_saidas=_saidas_de_caixa(db, ano, mes),
        competencia_receita=_receita_por_competencia(db, ano, mes),
        competencia_despesas=_despesas_operacionais_do_mes(db, mes_ano),
        cmv=cmv_do_mes(db, mes_ano),
    )
