# app/services/camisetas/prazos.py
"""Contas de prazo da costura externa: dias em facção, atraso e intervalo implausível.

Funções puras, sem banco: o prazo é a parte do item 3.2 que vira número no trabalho, e
número que vira texto precisa de teste direto.

Por que "implausível" e não "proibido": uma remessa que vai e volta no mesmo dia é normal
em facção de bairro. O que não é normal é intervalo de **segundos** — isso não mede a
facção, mede que as duas datas foram estampadas automaticamente na mesma sessão de
lançamento. A regra avisa e pede confirmação; a confirmação fica registrada
(`CamisetaBloqueio`), o que dá um indicador auditável em vez de uma trava que o usuário
aprende a contornar.
"""
from datetime import date, datetime, timezone
from typing import Optional

# Um lote de camisetas não é costurado em meia hora. Abaixo disso, o intervalo mede o
# lançamento, não a produção: na base real há remessas com 8 a 81 segundos.
INTERVALO_MINIMO_DE_COSTURA_MINUTOS = 30


def como_utc(momento: Optional[datetime]) -> Optional[datetime]:
    """Garante fuso no instante lido do banco.

    `DateTime(timezone=True)` preserva o fuso no PostgreSQL e **não** no SQLite, que
    devolve o mesmo valor sem `tzinfo`. Subtrair um instante ingênuo de um com fuso é erro
    de tipo; pior, `astimezone()` num ingênuo assume o fuso da máquina e erra calado. Todo
    instante vindo do banco passa por aqui antes de entrar em conta.
    """
    if momento is None:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def dias_entre(inicio: Optional[datetime], fim: Optional[datetime]) -> Optional[int]:
    """Dias corridos entre dois instantes, ou nulo se falta uma das pontas."""
    inicio, fim = como_utc(inicio), como_utc(fim)
    if inicio is None or fim is None:
        return None
    return max(0, (fim.date() - inicio.date()).days)


def atraso_em_dias(prevista: Optional[date], referencia: Optional[date]) -> Optional[int]:
    """Dias que passaram do prazo prometido. Adiantado não é atraso negativo: é zero."""
    if prevista is None or referencia is None:
        return None
    return max(0, (referencia - prevista).days)


def intervalo_implausivel(envio: Optional[datetime], retorno: Optional[datetime]) -> bool:
    """O lote voltou em menos tempo do que se leva para costurá-lo?"""
    envio, retorno = como_utc(envio), como_utc(retorno)
    if envio is None or retorno is None:
        return False
    minutos = (retorno - envio).total_seconds() / 60
    return minutos < INTERVALO_MINIMO_DE_COSTURA_MINUTOS
