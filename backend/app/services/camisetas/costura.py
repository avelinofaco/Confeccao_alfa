# app/services/camisetas/costura.py
"""Remessas para facções: envio e retorno por SKU, com o caminho antigo para OPs cortadas sem cor e tamanho."""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import FUSO_HORARIO
from app.core.erros import ErroNegocio
from app.models.camisetas import (
    CamisetaCosturaFaccao,
    CamisetaDespesa,
    CamisetaFichaTecnica,
    CamisetaOrdemProducao,
    get_utc_now,
)
from app.models.camisetas_sku import CamisetaRemessaItem, CamisetaVariacao
from app.schemas.camisetas import (
    CamisetaCosturaFaccaoEnviar,
    CamisetaCosturaFaccaoResponse,
    CamisetaCosturaFaccaoRetornar,
)
from app.schemas.camisetas_sku import RemessaItemResponse
from app.services.camisetas.regimes import CATEGORIA_FACCAO
from app.services.camisetas.bloqueios import (
    OPERACAO_RETORNO_FACCAO,
    TIPO_AVISO_CONFIRMADO,
    registrar_bloqueio,
    registrar_faltas,
)
from app.services.camisetas.cores import obter_cor
from app.services.camisetas.estoque import (
    AVISO_SEM_AVIAMENTOS,
    aplicar_baixa,
    calcular_necessidades,
    custo_das_necessidades,
    listar_faltas,
    momento_da_nota,
)
from app.services.camisetas.faccoes import faccao_da_remessa
from app.services.camisetas.meses import ZERO, decimal_2, mes_do_dia
from app.services.camisetas.prazos import (
    INTERVALO_MINIMO_DE_COSTURA_MINUTOS,
    atraso_em_dias,
    como_utc,
    dias_entre,
    intervalo_implausivel,
)
from app.services.camisetas.sku import (
    ENTRADA_PRODUCAO,
    descrever_variacao,
    movimentar,
    obter_ou_criar_variacao,
    tamanho_do_modelo,
)

STATUS_REMESSA_EM_COSTURA = "Em Costura Externa"
STATUS_REMESSA_RETORNADA = "Retornado e Conferido"
STATUS_OP_EM_COSTURA = "Em Costura"
STATUS_OP_FINALIZADA = "Costura Finalizada"


def status_op_apos_retorno(pecas_cortadas: int, remessas) -> str:
    """A OP só finaliza quando todas as peças cortadas foram enviadas e nenhuma remessa está pendente."""
    enviado = sum(r.quantidade_enviada or 0 for r in remessas)
    ha_pendentes = any(r.status == STATUS_REMESSA_EM_COSTURA for r in remessas)
    if enviado >= pecas_cortadas and not ha_pendentes:
        return STATUS_OP_FINALIZADA
    return STATUS_OP_EM_COSTURA


def total_enviado(op) -> int:
    return sum(r.quantidade_enviada or 0 for r in op.movimentacoes_costura or [])


def quantidades_enviadas_por_sku(op) -> dict[int, int]:
    enviados: dict[int, int] = {}
    for remessa in op.movimentacoes_costura or []:
        for item in remessa.itens:
            enviados[item.id_variacao] = enviados.get(item.id_variacao, 0) + item.qtd_enviada
    return enviados


def _envio_legado(op: CamisetaOrdemProducao, dados: CamisetaCosturaFaccaoEnviar) -> int:
    if dados.itens:
        raise ErroNegocio(400, "Esta OP foi cortada sem cor e tamanho; informe só a quantidade total.")
    quantidade = dados.quantidade_enviada or 0
    if quantidade <= 0:
        raise ErroNegocio(400, "Quantidade enviada deve ser maior que zero")
    saldo = max(0, (op.pecas_reais_cortadas or 0) - total_enviado(op))
    if quantidade > saldo:
        raise ErroNegocio(
            400, f"Quantidade a enviar ({quantidade}) ultrapassa o saldo de painéis cortados disponíveis nesta OP ({saldo}).")
    return quantidade


def _envio_por_sku(op: CamisetaOrdemProducao, dados: CamisetaCosturaFaccaoEnviar) -> list[tuple[CamisetaVariacao, int]]:
    if not dados.itens:
        raise ErroNegocio(400, "Informe quantas peças de cada cor e tamanho vão para a facção.")
    cortes = {c.id_variacao: c for c in op.cortes}
    enviados = quantidades_enviadas_por_sku(op)
    vistos = set()
    linhas = []
    for item in dados.itens:
        corte = cortes.get(item.id_variacao)
        if corte is None:
            raise ErroNegocio(400, "Há uma cor e tamanho no envio que não foi cortado nesta OP.")
        if item.id_variacao in vistos:
            raise ErroNegocio(400, "A mesma cor e tamanho aparece duas vezes no envio.")
        vistos.add(item.id_variacao)
        disponivel = corte.quantidade - enviados.get(item.id_variacao, 0)
        if item.quantidade > disponivel:
            raise ErroNegocio(
                400, f"{descrever_variacao(corte.variacao)}: só há {max(disponivel, 0)} peça(s) cortada(s) para enviar.")
        linhas.append((corte.variacao, item.quantidade))
    return linhas


def _momento_do_envio(data_informada) -> datetime:
    """Instante do envio: a data informada vale como o início daquele dia, no fuso do negócio."""
    return momento_da_nota(data_informada)


def _validar_prazo(momento_envio: datetime, prevista) -> None:
    if prevista is None:
        return
    data_envio = momento_envio.astimezone(FUSO_HORARIO).date()
    if prevista < data_envio:
        raise ErroNegocio(400, "A data prevista de retorno não pode ser anterior à data de envio.")


def enviar_remessa(db: Session, dados: CamisetaCosturaFaccaoEnviar, login=None) -> tuple[CamisetaCosturaFaccao, list[str]]:
    """Envia peças cortadas à facção e baixa os aviamentos da ficha técnica (com margem)."""
    op = db.get(CamisetaOrdemProducao, dados.id_op)
    if op is None:
        raise ErroNegocio(404, "Ordem de corte não encontrada")
    faccao = faccao_da_remessa(db, dados.id_faccao, dados.nome_faccao)
    momento_envio = _momento_do_envio(dados.data_envio)
    _validar_prazo(momento_envio, dados.data_prevista_retorno)
    linhas = _envio_por_sku(op, dados) if op.cortes else []
    quantidade = sum(q for _, q in linhas) if op.cortes else _envio_legado(op, dados)
    itens_ficha = db.query(CamisetaFichaTecnica).filter_by(id_modelo=op.id_modelo).all()
    necessidades = calcular_necessidades(itens_ficha, quantidade, dados.margem_seguranca_aviamentos_percentual)
    faltas = listar_faltas(necessidades)
    if faltas:
        # Registrado antes de qualquer baixa, e com o tipo que diz o que de fato aconteceu:
        # bloqueio quando o envio para aqui, aviso assumido quando o gestor segue mesmo assim.
        registrar_faltas(db, faltas, login=login, id_op=op.id_op,
                         confirmado=dados.confirmar_saldo_insuficiente)
        if not dados.confirmar_saldo_insuficiente:
            raise ErroNegocio(409, "Aviamentos insuficientes no estoque para este envio.",
                              {"faltas": [f.para_dict() for f in faltas]})
    remessa = CamisetaCosturaFaccao(
        id_op=op.id_op, id_faccao=faccao.id_faccao, nome_faccao=faccao.nome, quantidade_enviada=quantidade,
        margem_seguranca_aviamentos_percentual=dados.margem_seguranca_aviamentos_percentual,
        valor_por_peca=dados.valor_por_peca,
        # Instantâneo do custo do que está sendo baixado agora. Depois da próxima nota de
        # compra, o custo médio é outro e esta remessa já não teria como ser recalculada.
        custo_aviamentos_total=custo_das_necessidades(necessidades),
        status=STATUS_REMESSA_EM_COSTURA, data_envio=momento_envio,
        data_prevista_retorno=dados.data_prevista_retorno, observacoes=dados.observacoes,
    )
    remessa.itens = [CamisetaRemessaItem(id_variacao=v.id_variacao, qtd_enviada=q) for v, q in linhas]
    db.add(remessa)
    op.status_op = STATUS_OP_EM_COSTURA
    aplicar_baixa(necessidades)
    db.commit()
    db.refresh(remessa)
    return remessa, ([] if necessidades else [AVISO_SEM_AVIAMENTOS])


def _sem_repeticao(itens) -> None:
    vistos = set()
    for item in itens:
        if (item.id_cor, item.id_tamanho) in vistos:
            raise ErroNegocio(400, "A mesma cor e tamanho aparece duas vezes no retorno.")
        vistos.add((item.id_cor, item.id_tamanho))


def _retorno_com_itens(remessa: CamisetaCosturaFaccao, itens) -> list[tuple[CamisetaRemessaItem, int]]:
    enviados = {(i.variacao.id_cor, i.variacao.id_tamanho): i for i in remessa.itens}
    retornos: dict[int, int] = {}
    for item in itens:
        enviado = enviados.get((item.id_cor, item.id_tamanho))
        if enviado is None:
            raise ErroNegocio(400, "Há uma cor e tamanho no retorno que não foi enviado nesta remessa.")
        if item.quantidade > enviado.qtd_enviada:
            raise ErroNegocio(
                400, f"{descrever_variacao(enviado.variacao)}: voltaram {item.quantidade}, mas foram enviadas {enviado.qtd_enviada}.")
        retornos[enviado.id_item] = item.quantidade
    return [(enviado, retornos.get(enviado.id_item, 0)) for enviado in remessa.itens]


def _validar_legado(db: Session, modelo, itens) -> None:
    """Cor e tamanho existem? Vale antes de criar qualquer SKU."""
    for item in itens:
        tamanho_do_modelo(db, modelo, item.id_tamanho)
        obter_cor(db, item.id_cor)


def _validar_retorno(db: Session, remessa: CamisetaCosturaFaccao, itens) -> None:
    """Validação estrutural do retorno, antes do aviso de prazo.

    Item que não foi enviado nesta remessa é erro de requisição (400). Um 409 de intervalo
    implausível na frente dele esconderia a causa real do problema.
    """
    if remessa.itens:
        _retorno_com_itens(remessa, itens)
        return
    _validar_legado(db, remessa.op.modelo, itens)


def _retorno_legado(db: Session, remessa: CamisetaCosturaFaccao, itens) -> list[tuple[CamisetaVariacao, int]]:
    modelo = remessa.op.modelo
    _validar_legado(db, modelo, itens)  # valida tudo antes de criar SKUs
    return [(obter_ou_criar_variacao(db, modelo, i.id_cor, i.id_tamanho), i.quantidade) for i in itens if i.quantidade > 0]


def _entradas_do_retorno(db: Session, remessa: CamisetaCosturaFaccao, itens) -> list[tuple[CamisetaVariacao, int]]:
    if not remessa.itens:
        return _retorno_legado(db, remessa, itens)
    pares = _retorno_com_itens(remessa, itens)
    for item, quantidade in pares:
        item.qtd_retornada = quantidade
    return [(item.variacao, quantidade) for item, quantidade in pares if quantidade > 0]


def momento_do_retorno(data_informada, data_envio: Optional[datetime]) -> datetime:
    """Instante do retorno a partir da data informada, nunca anterior ao envio.

    Data informada vale como o início daquele dia (mesma convenção da nota fiscal) — menos
    quando é o **mesmo dia** do envio: aí o início do dia cairia antes da remessa ter saído,
    e o instante certo é o do próprio lançamento. Facção de bairro devolve no mesmo dia, e
    esse caso tem de ser registrável.
    """
    if data_informada is None:
        return get_utc_now()
    if data_envio is not None:
        data_de_envio = como_utc(data_envio).astimezone(FUSO_HORARIO).date()
        if data_informada < data_de_envio:
            raise ErroNegocio(400, "A data de retorno não pode ser anterior à data de envio da remessa.")
        if data_informada == data_de_envio:
            return get_utc_now()
    return momento_da_nota(data_informada)


def _conferir_intervalo(db: Session, remessa, momento: datetime, dados, login) -> None:
    """Intervalo implausível avisa e pede confirmação; a confirmação fica registrada."""
    if not intervalo_implausivel(remessa.data_envio, momento):
        return
    if not dados.confirmar_retorno_imediato:
        raise ErroNegocio(
            409,
            f"Esta remessa saiu há menos de {INTERVALO_MINIMO_DE_COSTURA_MINUTOS} minutos. "
            "Informe a data real do envio e do retorno, ou confirme que o lote foi e voltou nesse intervalo.",
        )
    registrar_bloqueio(
        db,
        operacao=OPERACAO_RETORNO_FACCAO,
        tipo=TIPO_AVISO_CONFIRMADO,
        descricao=f"Retorno da remessa {remessa.id_costura} ({remessa.nome_faccao}) registrado com intervalo "
                  f"menor que {INTERVALO_MINIMO_DE_COSTURA_MINUTOS} minutos desde o envio, confirmado pelo gestor.",
        login=login,
        id_op=remessa.id_op,
    )


AVISO_SEM_VALOR_DA_FACCAO = (
    "Esta remessa não tem valor por peça, então a despesa de facção não foi gerada. "
    "Lance a mão de obra manualmente em Financeiro, ou informe o valor por peça no próximo envio."
)


def _gerar_despesa_da_faccao(db: Session, remessa: CamisetaCosturaFaccao, quantidade: int,
                             momento: datetime) -> list[str]:
    """Despesa de costura do mês do retorno, pelo que a facção entregou.

    Pelo retornado e não pelo enviado: é o que a oficina produziu. E no mês do retorno, que
    é quando o serviço foi concluído — a remessa pode atravessar a virada do mês.

    Sem valor por peça não há lançamento de R$ 0,00: despesa zerada entraria calada no DRE e
    manteria a mão de obra fora do custo, que é exatamente o defeito a corrigir.
    """
    valor_por_peca = Decimal(str(remessa.valor_por_peca or 0))
    if valor_por_peca <= ZERO or quantidade <= 0:
        return [AVISO_SEM_VALOR_DA_FACCAO] if valor_por_peca <= ZERO else []
    dia = como_utc(momento).astimezone(FUSO_HORARIO).date()
    codigo_op = remessa.op.codigo_op if remessa.op else "OP"
    despesa = CamisetaDespesa(
        mes_ano=mes_do_dia(dia),
        categoria=CATEGORIA_FACCAO,
        descricao=f"Costura da {codigo_op} na facção {remessa.nome_faccao}: "
                  f"{quantidade} peças × {valor_por_peca:.2f}",
        valor=decimal_2(valor_por_peca * quantidade),
        data_vencimento=dia,
        status_pagamento="Pendente",
    )
    db.add(despesa)
    db.flush()
    remessa.id_despesa = despesa.id_despesa
    return []


def registrar_retorno(db: Session, id_costura: int, dados: CamisetaCosturaFaccaoRetornar,
                      login=None) -> tuple[CamisetaCosturaFaccao, list[str]]:
    """Confere o retorno por cor e tamanho, apura as perdas, lança as peças e a despesa da facção.

    Devolve a remessa e os avisos — o envio já fazia assim, e a falta de valor por peça
    precisa chegar à tela em vez de sumir num lançamento de R$ 0,00.
    """
    remessa = db.get(CamisetaCosturaFaccao, id_costura)
    if remessa is None:
        raise ErroNegocio(404, "Remessa de costura não encontrada")
    if remessa.status != STATUS_REMESSA_EM_COSTURA:
        raise ErroNegocio(409, "Esta remessa já teve o retorno registrado.")
    _sem_repeticao(dados.itens)
    retornado = sum(i.quantidade for i in dados.itens)
    if retornado > remessa.quantidade_enviada:
        raise ErroNegocio(400, f"O retorno ({retornado}) não pode ser maior que o enviado ({remessa.quantidade_enviada}).")
    _validar_retorno(db, remessa, dados.itens)
    momento = momento_do_retorno(dados.data_retorno, remessa.data_envio)
    _conferir_intervalo(db, remessa, momento, dados, login)
    for variacao, quantidade in _entradas_do_retorno(db, remessa, dados.itens):
        movimentar(db, variacao, quantidade, ENTRADA_PRODUCAO, motivo=f"Retorno da facção {remessa.nome_faccao}",
                   id_costura=remessa.id_costura)
    remessa.quantidade_retornada = retornado
    remessa.perdas_pecas = remessa.quantidade_enviada - retornado
    remessa.saldo_aprovado = retornado
    remessa.data_retorno = momento
    remessa.status = STATUS_REMESSA_RETORNADA
    if dados.observacoes:
        remessa.observacoes = (remessa.observacoes or "") + " | Retorno: " + dados.observacoes
    db.flush()
    avisos = _gerar_despesa_da_faccao(db, remessa, retornado, momento)
    if remessa.op:
        remessa.op.status_op = status_op_apos_retorno(remessa.op.pecas_reais_cortadas or 0, remessa.op.movimentacoes_costura)
    db.commit()
    db.refresh(remessa)
    return remessa, avisos


def atualizar_valor_peca(db: Session, id_costura: int, valor_por_peca: Decimal) -> CamisetaCosturaFaccao:
    """Atualiza o valor por peça da remessa e cria ou ajusta a despesa FACCAO quando já retornada."""
    remessa = db.get(CamisetaCosturaFaccao, id_costura)
    if remessa is None:
        raise ErroNegocio(404, "Remessa de costura não encontrada")
    remessa.valor_por_peca = decimal_2(valor_por_peca)
    if remessa.status == STATUS_REMESSA_RETORNADA and (remessa.quantidade_retornada or 0) > 0:
        despesa = db.get(CamisetaDespesa, remessa.id_despesa) if remessa.id_despesa else None
        if despesa is not None:
            codigo_op = remessa.op.codigo_op if remessa.op else "OP"
            despesa.valor = decimal_2(remessa.valor_por_peca * remessa.quantidade_retornada)
            despesa.descricao = (
                f"Costura da {codigo_op} na facção {remessa.nome_faccao}: "
                f"{remessa.quantidade_retornada} peças × {remessa.valor_por_peca:.2f}"
            )
        else:
            _gerar_despesa_da_faccao(
                db, remessa, remessa.quantidade_retornada, remessa.data_retorno or remessa.data_envio
            )
    db.commit()
    db.refresh(remessa)
    return remessa


def _resposta_dos_itens(remessa: CamisetaCosturaFaccao) -> list[RemessaItemResponse]:
    itens = sorted(remessa.itens, key=lambda i: (i.variacao.cor.nome.casefold(), i.variacao.tamanho.ordem))
    return [
        RemessaItemResponse(
            id_variacao=i.id_variacao, id_cor=i.variacao.id_cor, nome_cor=i.variacao.cor.nome, hex_cor=i.variacao.cor.hex,
            id_tamanho=i.variacao.id_tamanho, rotulo=i.variacao.tamanho.rotulo,
            qtd_enviada=i.qtd_enviada, qtd_retornada=i.qtd_retornada,
        )
        for i in itens
    ]


def _prazo_da_remessa(remessa) -> tuple[Optional[int], Optional[int]]:
    """Dias em facção e atraso. Remessa pendente conta até hoje — é o que mostra o atraso
    enquanto ele ainda pode ser cobrado, em vez de só no retorno."""
    fim = como_utc(remessa.data_retorno) or get_utc_now()
    dias = dias_entre(remessa.data_envio, fim)
    atraso = atraso_em_dias(remessa.data_prevista_retorno, fim.astimezone(FUSO_HORARIO).date())
    return dias, atraso


def _custo_da_faccao(remessa) -> Optional[Decimal]:
    """O que esta remessa vai custar de costura, pelo que já voltou. Sem valor combinado, nulo."""
    valor = Decimal(str(remessa.valor_por_peca or 0))
    if valor <= ZERO:
        return None
    base = remessa.quantidade_retornada if remessa.quantidade_retornada is not None else remessa.quantidade_enviada
    return decimal_2(valor * (base or 0))


def montar_resposta_remessa(remessa, avisos=None) -> CamisetaCosturaFaccaoResponse:
    op = remessa.op
    dias, atraso = _prazo_da_remessa(remessa)
    return CamisetaCosturaFaccaoResponse(
        id_costura=remessa.id_costura,
        id_op=remessa.id_op,
        codigo_op=op.codigo_op if op else "OP",
        nome_modelo=op.modelo.nome_modelo if op and op.modelo else "Modelo",
        nome_faccao=remessa.nome_faccao,
        id_faccao=remessa.id_faccao,
        quantidade_enviada=remessa.quantidade_enviada,
        valor_por_peca=remessa.valor_por_peca,
        custo_aviamentos_total=remessa.custo_aviamentos_total,
        custo_faccao_total=_custo_da_faccao(remessa),
        id_despesa=remessa.id_despesa,
        margem_seguranca_aviamentos_percentual=remessa.margem_seguranca_aviamentos_percentual,
        quantidade_retornada=remessa.quantidade_retornada,
        perdas_pecas=remessa.perdas_pecas,
        saldo_aprovado=remessa.saldo_aprovado,
        status=remessa.status,
        data_envio=remessa.data_envio,
        data_retorno=remessa.data_retorno,
        data_prevista_retorno=remessa.data_prevista_retorno,
        dias_em_costura=dias,
        atraso_em_dias=atraso,
        atrasada=bool(atraso),
        observacoes=remessa.observacoes,
        avisos=list(avisos or []),
        id_modelo=op.id_modelo if op else None,
        legada=not remessa.itens,
        itens=_resposta_dos_itens(remessa),
    )


def excluir_remessa(db: Session, id_costura: int) -> None:
    """Exclui uma remessa enviada à facção se ainda estiver em costura externa, estornando os aviamentos."""
    remessa = db.get(CamisetaCosturaFaccao, id_costura)
    if remessa is None:
        raise ErroNegocio(404, "Remessa de costura não encontrada")
    if remessa.status != STATUS_REMESSA_EM_COSTURA:
        raise ErroNegocio(409, "Apenas remessas com status 'Em Costura Externa' podem ser excluídas.")

    op = remessa.op
    if op:
        # Estorna os aviamentos baixados de volta ao estoque
        itens_ficha = db.query(CamisetaFichaTecnica).filter_by(id_modelo=op.id_modelo).all()
        necessidades = calcular_necessidades(
            itens_ficha,
            remessa.quantidade_enviada,
            remessa.margem_seguranca_aviamentos_percentual,
        )
        for n in necessidades:
            n.insumo.saldo_atual = Decimal(str(n.insumo.saldo_atual or 0)) + n.quantidade
            n.insumo.atualizado_em = get_utc_now()

        # Atualiza status da OP
        remessas_restantes = [r for r in (op.movimentacoes_costura or []) if r.id_costura != id_costura]
        if not remessas_restantes:
            from app.services.camisetas.ordens import STATUS_OP_AGUARDANDO, STATUS_OP_CORTADA
            op.status_op = STATUS_OP_CORTADA if (op.pecas_reais_cortadas or 0) > 0 else STATUS_OP_AGUARDANDO
        else:
            op.status_op = status_op_apos_retorno(op.pecas_reais_cortadas or 0, remessas_restantes)

    db.delete(remessa)
    db.commit()

