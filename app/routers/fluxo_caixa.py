from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TipoTransacao, Transacao
from app.schemas import SaldoOut

router = APIRouter(prefix="/fluxo-caixa", tags=["Fluxo de caixa"])


@router.get("/saldo", response_model=SaldoOut)
def saldo(
    data_inicio: date | None = None,
    data_fim: date | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(Transacao.tipo, func.coalesce(func.sum(Transacao.valor), 0)).group_by(Transacao.tipo)
    if data_inicio:
        stmt = stmt.where(Transacao.data >= data_inicio)
    if data_fim:
        stmt = stmt.where(Transacao.data <= data_fim)

    totais = {tipo: Decimal(total) for tipo, total in db.execute(stmt).all()}
    entradas = totais.get(TipoTransacao.entrada, Decimal("0"))
    saidas = totais.get(TipoTransacao.saida, Decimal("0"))
    return SaldoOut(total_entradas=entradas, total_saidas=saidas, saldo=entradas - saidas)
