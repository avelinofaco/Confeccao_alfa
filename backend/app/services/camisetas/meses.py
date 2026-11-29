# app/services/camisetas/meses.py
"""Recorte de mês e arredondamento de dinheiro, num lugar só.

Três módulos precisam responder "o que caiu neste mês?" — a apuração, o DRE e a apuração por
regime. Cada um recortando o mês por conta própria é como nasce a incoerência que o parecer
apontou: faturamento por data local, nota por data em UTC e despesa por campo de texto, três
noções de mês na mesma tela.

Duas janelas, porque as colunas são de dois tipos:

- `limites_em_datas`: para coluna `Date` (data de entrega, data de pagamento).
- `limites_em_utc`: para coluna `DateTime`, que é gravada em UTC. O mês começa à meia-noite
  **no fuso do negócio** e é convertido — senão uma nota lançada às 22h do dia 30 cai no mês
  seguinte.
"""
import re
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from app.core.config import FUSO_HORARIO

PADRAO_MES_ANO = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
DUAS_CASAS = Decimal("0.01")
ZERO = Decimal("0.00")
NOMES_MESES = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)


class MesAnoInvalido(ValueError):
    """Mês fora do formato AAAA-MM."""


def validar_mes_ano(mes_ano: str) -> tuple[int, int]:
    if not mes_ano or not PADRAO_MES_ANO.match(mes_ano):
        raise MesAnoInvalido(f"Mês inválido: '{mes_ano}'. Use o formato AAAA-MM, ex.: 2026-10.")
    ano, mes = mes_ano.split("-")
    return int(ano), int(mes)


def mes_do_dia(momento: date) -> str:
    """"2026-11" a partir de uma data — o formato em que a despesa guarda o mês."""
    return f"{momento.year}-{momento.month:02d}"


def primeiro_dia_do_mes_seguinte(ano: int, mes: int) -> tuple[int, int]:
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def limites_em_datas(ano: int, mes: int) -> tuple[date, date]:
    ano_fim, mes_fim = primeiro_dia_do_mes_seguinte(ano, mes)
    return date(ano, mes, 1), date(ano_fim, mes_fim, 1)


def limites_em_utc(ano: int, mes: int) -> tuple[datetime, datetime]:
    """Início e fim do mês no fuso do negócio, convertidos para UTC (como as datas são gravadas)."""
    ano_fim, mes_fim = primeiro_dia_do_mes_seguinte(ano, mes)
    inicio = datetime(ano, mes, 1, tzinfo=FUSO_HORARIO).astimezone(timezone.utc)
    fim = datetime(ano_fim, mes_fim, 1, tzinfo=FUSO_HORARIO).astimezone(timezone.utc)
    return inicio, fim


def decimal_2(valor) -> Decimal:
    return Decimal(str(valor or 0)).quantize(DUAS_CASAS, rounding=ROUND_HALF_UP)


def hoje() -> date:
    return datetime.now(FUSO_HORARIO).date()
