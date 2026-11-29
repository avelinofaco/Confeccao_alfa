# app/routers/camisetas/dashboard.py
"""Indicadores do Dashboard do segmento Camisetas (somente dados reais)."""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import FUSO_HORARIO
from app.database import get_db
from app.models.camisetas import (
    CamisetaCosturaFaccao,
    CamisetaInsumo,
    CamisetaOrdemProducao,
    CamisetaPedido,
)
from app.models.camisetas_sku import CamisetaVariacao
from app.schemas.camisetas import (
    CamisetaCardDestaque,
    CamisetaDashboardCompletoResponse,
    CamisetaItemFinanceiroMensal,
)
from app.services.camisetas.financeiro import apurar_ano
from app.services.camisetas.pedidos import STATUS_ENTREGUE
from app.services.camisetas.rendimento import ApuracaoDeRendimento, apurar_rendimento

router = APIRouter()
DUAS_CASAS = Decimal("0.01")


def _tipo_de_maior_rendimento(apuracao: ApuracaoDeRendimento) -> tuple[Optional[str], Optional[Decimal]]:
    """O tipo campeão, e nulo quando não há o que comparar.

    Antes isto era a média aritmética dos rendimentos das OPs do tipo, atribuídas pelo
    primeiro rolo do enfesto. Agora vem do agregado por massa, somando as linhas de
    enfesto de cada tipo. E com um tipo só cadastrado devolve nulo: eleger um vencedor
    entre um candidato é comparar o tecido com ele mesmo.
    """
    if apuracao.tipos_comparados < 2:
        return None, None
    campeao = apuracao.por_tipo[0]
    return campeao.tipo, campeao.rendimento


def _soma(db: Session, coluna, *filtros) -> int:
    return int(db.query(func.coalesce(func.sum(coluna), 0)).filter(*filtros).scalar() or 0)


def _contar_insumos(db: Session, *filtros) -> int:
    return db.query(CamisetaInsumo).filter(*filtros).count()


def _estados_do_estoque(db: Session) -> tuple[int, int, int]:
    """Esgotado, crítico e negativo, nesta ordem — são três estados, não um.

    A contagem única `saldo_atual <= estoque_minimo` somava os três e o card chamava o
    resultado de "abaixo do limite de segurança". Um insumo com saldo 0,000 não está
    *antes* da ruptura: está nela. E saldo negativo não é falta de material, é nota não
    lançada. A soma dos três é igual à contagem antiga, então o número de destaque do card
    não muda — só passa a vir quebrado.
    """
    esgotados = _contar_insumos(db, CamisetaInsumo.saldo_atual == 0)
    criticos = _contar_insumos(
        db,
        CamisetaInsumo.saldo_atual > 0,
        CamisetaInsumo.saldo_atual <= CamisetaInsumo.estoque_minimo,
    )
    negativos = _contar_insumos(db, CamisetaInsumo.saldo_atual < 0)
    return esgotados, criticos, negativos


@router.get("/dashboard/", response_model=CamisetaDashboardCompletoResponse)
def obter_metricas_dashboard(db: Session = Depends(get_db)):
    total_cortado = _soma(db, CamisetaOrdemProducao.pecas_reais_cortadas)
    total_costurado = _soma(db, CamisetaCosturaFaccao.saldo_aprovado)
    total_entregue = _soma(db, CamisetaPedido.quantidade_total, CamisetaPedido.status_pedido == STATUS_ENTREGUE)
    total_estoque_pronto = _soma(db, CamisetaVariacao.saldo)
    esgotados, criticos, negativos = _estados_do_estoque(db)
    precisam_atencao = esgotados + criticos + negativos

    # Regra mantida: a produção total é abatida pelas peças já entregues aos clientes.
    producao_liquida = max(0, max(total_cortado, total_costurado) - total_entregue)
    rendimento = apurar_rendimento(db)
    tecido_top, rendimento_top = _tipo_de_maior_rendimento(rendimento)
    melhor_malha = rendimento.por_malha[0] if rendimento.por_malha else None

    ano_atual = datetime.now(FUSO_HORARIO).year
    grafico = [
        CamisetaItemFinanceiroMensal(
            mes_ano=a.mes_ano,
            mes_nome=a.mes_nome,
            materiais_gastos=a.gasto_materiais,
            lucro_liquido=a.lucro,
            faturamento=a.faturamento,
        )
        for a in apurar_ano(db, ano_atual)
    ]

    return CamisetaDashboardCompletoResponse(
        cards=CamisetaCardDestaque(
            producao_total_acumulada=producao_liquida,
            estoque_critico_quantidade=precisam_atencao,
            insumos_esgotados=esgotados,
            insumos_criticos=criticos,
            insumos_saldo_negativo=negativos,
            tecido_maior_rendimento=tecido_top,
            rendimento_medio_tecido=rendimento_top,
            estoque_pronto_total=total_estoque_pronto,
            total_entregue_acumulado=total_entregue,
            rendimento_apurado_pecas_kg=rendimento.rendimento_apurado,
            rendimento_teorico_pecas_kg=rendimento.rendimento_teorico,
            desvio_rendimento_percentual=rendimento.desvio_percentual,
            peso_enfestado_kg=rendimento.peso_apurado,
            pecas_cortadas_apuradas=rendimento.pecas_apuradas,
            tipos_de_malha_comparados=rendimento.tipos_comparados,
            melhor_malha_codigo=melhor_malha.codigo if melhor_malha else None,
            melhor_malha_cor=melhor_malha.cor if melhor_malha else None,
            melhor_malha_rendimento=melhor_malha.rendimento if melhor_malha else None,
        ),
        grafico_financeiro_12_meses=grafico,
    )
