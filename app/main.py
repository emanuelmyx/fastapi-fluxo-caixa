from fastapi import FastAPI

from app.routers import fluxo_caixa, transacoes

app = FastAPI(
    title="API de Fluxo de Caixa",
    description="Registro de entradas e saídas e consulta de saldo.",
    version="1.0.0",
)

app.include_router(transacoes.router)
app.include_router(fluxo_caixa.router)


@app.get("/health", tags=["Infra"])
def health():
    """Usado como health check pelo ALB / ECS."""
    return {"status": "ok"}
