from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TipoTransacao, Transacao
from app.schemas import TransacaoCreate, TransacaoOut, TransacaoUpdate

router = APIRouter(prefix="/transacoes", tags=["Transações"])


def _get_or_404(db: Session, transacao_id: int) -> Transacao:
    transacao = db.get(Transacao, transacao_id)
    if transacao is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transação não encontrada")
    return transacao


@router.post("", response_model=TransacaoOut, status_code=status.HTTP_201_CREATED)
def criar_transacao(payload: TransacaoCreate, db: Session = Depends(get_db)):
    transacao = Transacao(**payload.model_dump())
    db.add(transacao)
    db.commit()
    db.refresh(transacao)
    return transacao


@router.get("", response_model=list[TransacaoOut])
def listar_transacoes(
    tipo: TipoTransacao | None = None,
    categoria: str | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    stmt = select(Transacao)
    if tipo:
        stmt = stmt.where(Transacao.tipo == tipo)
    if categoria:
        stmt = stmt.where(Transacao.categoria == categoria)
    if data_inicio:
        stmt = stmt.where(Transacao.data >= data_inicio)
    if data_fim:
        stmt = stmt.where(Transacao.data <= data_fim)
    stmt = stmt.order_by(Transacao.data.desc(), Transacao.id.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/{transacao_id}", response_model=TransacaoOut)
def obter_transacao(transacao_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, transacao_id)


@router.put("/{transacao_id}", response_model=TransacaoOut)
def atualizar_transacao(transacao_id: int, payload: TransacaoUpdate, db: Session = Depends(get_db)):
    transacao = _get_or_404(db, transacao_id)
    for campo, valor in payload.model_dump(exclude_unset=True).items():
        setattr(transacao, campo, valor)
    db.commit()
    db.refresh(transacao)
    return transacao


@router.delete("/{transacao_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_transacao(transacao_id: int, db: Session = Depends(get_db)):
    transacao = _get_or_404(db, transacao_id)
    db.delete(transacao)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
