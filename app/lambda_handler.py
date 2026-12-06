from mangum import Mangum

from app.main import app

# Entrada do AWS Lambda (evento do Application Load Balancer).
# Handler a configurar na função: app.lambda_handler.handler
handler = Mangum(app, lifespan="off")
