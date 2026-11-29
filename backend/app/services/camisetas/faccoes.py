# app/services/camisetas/faccoes.py
"""Cadastro de facções e consolidação das remessas por oficina.

Espelha o cadastro de clientes, como o parecer recomendou — nome, nome de busca, WhatsApp,
`ativo` — com uma diferença: aqui o nome de busca é único. O ganho da tabela é poder somar
por oficina (quantas peças foram, quantas voltaram, quanto se perdeu), e dois cadastros
equivalentes desfariam a soma sem avisar.
"""
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.erros import ErroNegocio
from app.models.camisetas import CamisetaCosturaFaccao
from app.models.camisetas_faccoes import CamisetaFaccao
from app.schemas.camisetas_faccoes import FaccaoEntrada, FaccaoResponse
from app.services.documentos import normalizar_nome, somente_digitos

LIMITE_PADRAO = 50


def _texto(valor: Optional[str]) -> Optional[str]:
    limpo = " ".join((valor or "").split())
    return limpo or None


def _nome_valido(nome: str) -> tuple[str, str]:
    limpo = " ".join((nome or "").split())
    if len(limpo) < 2:
        raise ErroNegocio(400, "Informe o nome da facção.")
    return limpo, normalizar_nome(limpo)


def _ja_cadastrada(db: Session, nome_busca: str, id_faccao=None) -> Optional[CamisetaFaccao]:
    return (
        db.query(CamisetaFaccao)
        .filter(CamisetaFaccao.nome_busca == nome_busca, CamisetaFaccao.id_faccao != id_faccao)
        .first()
    )


def _resumos(db: Session, ids: list[int]) -> dict:
    if not ids:
        return {}
    linhas = (
        db.query(
            CamisetaCosturaFaccao.id_faccao,
            func.count(CamisetaCosturaFaccao.id_costura),
            func.coalesce(func.sum(CamisetaCosturaFaccao.quantidade_enviada), 0),
            func.coalesce(func.sum(CamisetaCosturaFaccao.quantidade_retornada), 0),
            # Perda somada da coluna, não de "enviadas − retornadas": remessa ainda em
            # costura não tem perda, tem saldo a receber, e a subtração a contaria como
            # perda enquanto o lote está na oficina.
            func.coalesce(func.sum(CamisetaCosturaFaccao.perdas_pecas), 0),
            func.max(CamisetaCosturaFaccao.data_envio),
        )
        .filter(CamisetaCosturaFaccao.id_faccao.in_(ids))
        .group_by(CamisetaCosturaFaccao.id_faccao)
        .all()
    )
    return {linha[0]: tuple(linha[1:]) for linha in linhas}


def montar_resposta_faccao(faccao: CamisetaFaccao, resumo=None) -> FaccaoResponse:
    qtd, enviadas, retornadas, perdas, ultima = resumo or (0, 0, 0, 0, None)
    return FaccaoResponse(
        id_faccao=faccao.id_faccao,
        nome=faccao.nome,
        telefone_whatsapp=faccao.telefone_whatsapp,
        observacoes=faccao.observacoes,
        ativo=faccao.ativo,
        remessas=int(qtd or 0),
        pecas_enviadas=int(enviadas or 0),
        pecas_retornadas=int(retornadas or 0),
        perdas_pecas=int(perdas or 0),
        ultima_remessa_em=ultima,
        criado_em=faccao.criado_em,
    )


def resposta_da_faccao(db: Session, faccao: CamisetaFaccao) -> FaccaoResponse:
    return montar_resposta_faccao(faccao, _resumos(db, [faccao.id_faccao]).get(faccao.id_faccao))


def listar_faccoes(db: Session, busca=None, incluir_inativas=False, limite=LIMITE_PADRAO) -> list[FaccaoResponse]:
    query = db.query(CamisetaFaccao)
    if not incluir_inativas:
        query = query.filter(CamisetaFaccao.ativo.is_(True))
    termo = normalizar_nome(busca or "")
    if termo:
        query = query.filter(CamisetaFaccao.nome_busca.contains(termo))
    faccoes = query.order_by(CamisetaFaccao.nome_busca.asc()).limit(limite).all()
    resumos = _resumos(db, [f.id_faccao for f in faccoes])
    return [montar_resposta_faccao(f, resumos.get(f.id_faccao)) for f in faccoes]


def obter_faccao(db: Session, id_faccao: int) -> CamisetaFaccao:
    faccao = db.get(CamisetaFaccao, id_faccao)
    if faccao is None:
        raise ErroNegocio(404, "Facção não encontrada.")
    return faccao


def criar_faccao(db: Session, dados: FaccaoEntrada) -> CamisetaFaccao:
    nome, nome_busca = _nome_valido(dados.nome)
    repetida = _ja_cadastrada(db, nome_busca)
    if repetida:
        raise ErroNegocio(409, f"A facção {repetida.nome} já está cadastrada com esse nome.")
    faccao = CamisetaFaccao(
        nome=nome, nome_busca=nome_busca,
        telefone_whatsapp=somente_digitos(dados.telefone_whatsapp) or None,
        observacoes=_texto(dados.observacoes), ativo=dados.ativo,
    )
    db.add(faccao)
    db.commit()
    db.refresh(faccao)
    return faccao


def atualizar_faccao(db: Session, id_faccao: int, dados: FaccaoEntrada) -> CamisetaFaccao:
    faccao = obter_faccao(db, id_faccao)
    nome, nome_busca = _nome_valido(dados.nome)
    repetida = _ja_cadastrada(db, nome_busca, id_faccao)
    if repetida:
        raise ErroNegocio(409, f"A facção {repetida.nome} já está cadastrada com esse nome.")
    faccao.nome = nome
    faccao.nome_busca = nome_busca
    faccao.telefone_whatsapp = somente_digitos(dados.telefone_whatsapp) or None
    faccao.observacoes = _texto(dados.observacoes)
    faccao.ativo = dados.ativo
    db.commit()
    db.refresh(faccao)
    return faccao


def excluir_faccao(db: Session, id_faccao: int) -> None:
    faccao = obter_faccao(db, id_faccao)
    remessas = db.query(CamisetaCosturaFaccao.id_costura).filter_by(id_faccao=id_faccao).count()
    if remessas:
        raise ErroNegocio(
            409,
            f"A facção {faccao.nome} tem {remessas} remessa(s) registrada(s) e não pode ser excluída. "
            "Marque como inativa para parar de usá-la sem apagar o histórico.",
        )
    db.delete(faccao)
    db.commit()


def faccao_da_remessa(db: Session, id_faccao: Optional[int], nome_faccao: Optional[str]) -> CamisetaFaccao:
    """Resolve a facção do envio: pelo id do cadastro, ou pelo nome (criando se for nova).

    O caminho pelo nome existe para o corpo antigo continuar funcionando — e, de passagem,
    alimentar o cadastro em vez de gravar texto solto. Nome equivalente cai no cadastro que
    já existe: é o que impede "Joao" e "João" de virarem duas oficinas.
    """
    if id_faccao is not None:
        faccao = obter_faccao(db, id_faccao)
    else:
        if not (nome_faccao or "").strip():
            raise ErroNegocio(400, "Escolha a facção que vai receber as peças.")
        nome, nome_busca = _nome_valido(nome_faccao)
        faccao = _ja_cadastrada(db, nome_busca)
        if faccao is None:
            faccao = CamisetaFaccao(nome=nome, nome_busca=nome_busca, ativo=True)
            db.add(faccao)
            db.flush()
    if not faccao.ativo:
        raise ErroNegocio(400, f"A facção {faccao.nome} está inativa. Reative o cadastro para enviar peças.")
    return faccao
