from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models import TipoTransacao


class TransacaoBase(BaseModel):
    tipo: TipoTransacao
    descricao: str = Field(min_length=1, max_length=255)
    valor: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    data: date
    categoria: str | None = Field(default=None, max_length=100)


class TransacaoCreate(TransacaoBase):
    pass


class TransacaoUpdate(BaseModel):
    tipo: TipoTransacao | None = None
    descricao: str | None = Field(default=None, min_length=1, max_length=255)
    valor: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    data: date | None = None
    categoria: str | None = Field(default=None, max_length=100)


class TransacaoOut(TransacaoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criado_em: datetime


class SaldoOut(BaseModel):
    total_entradas: Decimal
    total_saidas: Decimal
    saldo: Decimal
