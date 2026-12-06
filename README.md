# API de Fluxo de Caixa

API REST de fluxo de caixa construída com **FastAPI**, **PostgreSQL** e **SQLAlchemy** (ORM) com migrações via **Alembic**. O usuário registra **entradas** e **saídas** e consulta o saldo. A aplicação é contêinerizada com **Docker** e **Docker Compose**.

Projeto base para o desafio técnico final de Computação em Nuvem, com três formas de implantação na AWS: **EC2**, **Lambda + ALB** e **ECS (ECR)**.

## Sumário

1. [Endpoints](#endpoints)
2. [Estrutura do projeto](#estrutura-do-projeto)
3. [Variáveis de ambiente](#variáveis-de-ambiente)
4. [Execução local](#execução-local)
5. [Migrações](#migrações)
6. [Arquiteturas de deploy](#arquiteturas-de-deploy)
   - [1. EC2 com Docker Compose](#1-ec2-com-docker-compose)
   - [2. Lambda (ZIP) + RDS + ALB](#2-lambda-zip--rds--alb)
   - [3. ECS (Fargate) + ECR + RDS](#3-ecs-fargate--ecr--rds)

## Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/health` | Health check (usado por ALB/ECS) |
| POST | `/transacoes` | Registra uma entrada ou saída |
| GET | `/transacoes` | Lista transações (filtros: `tipo`, `categoria`, `data_inicio`, `data_fim`, `skip`, `limit`) |
| GET | `/transacoes/{id}` | Consulta uma transação |
| PUT | `/transacoes/{id}` | Atualiza uma transação (campos parciais) |
| DELETE | `/transacoes/{id}` | Remove uma transação |
| GET | `/fluxo-caixa/saldo` | Total de entradas, saídas e saldo (filtros: `data_inicio`, `data_fim`) |

Documentação interativa (Swagger): `/docs`.

Exemplo:

```bash
curl -X POST http://localhost:8000/transacoes \
  -H "Content-Type: application/json" \
  -d '{"tipo":"entrada","descricao":"Venda de produto","valor":1500.50,"data":"2026-12-01","categoria":"vendas"}'

curl http://localhost:8000/fluxo-caixa/saldo
```

## Estrutura do projeto

```
fluxo-caixa/
├── app/
│   ├── main.py              # aplicação FastAPI
│   ├── lambda_handler.py    # entrada do Lambda (Mangum)
│   ├── config.py            # configuração via variáveis de ambiente
│   ├── database.py          # engine e sessão SQLAlchemy
│   ├── models.py            # modelo ORM (transacoes)
│   ├── schemas.py           # schemas Pydantic
│   └── routers/             # rotas (transacoes, fluxo_caixa)
├── migrations/              # migrações Alembic
├── scripts/build_lambda.sh  # gera o ZIP do Lambda
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh     # roda as migrações e inicia a API
├── requirements.txt         # dependências do contêiner
└── requirements-lambda.txt  # dependências do pacote Lambda
```

## Variáveis de ambiente

| Variável | Uso |
|----------|-----|
| `DATABASE_URL` | URL do banco: `postgresql+psycopg2://USUARIO:SENHA@HOST:5432/BANCO` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Usadas apenas pelo Docker Compose (contêiner PostgreSQL) |

## Execução local

```bash
cp .env.example .env      # ajuste a senha
docker compose up --build
```

API em http://localhost:8000/docs. As migrações são aplicadas automaticamente na inicialização do contêiner `api`.

## Migrações

As migrações ficam em `migrations/versions`. Comandos (com `DATABASE_URL` definida e as dependências instaladas):

```bash
alembic upgrade head                                  # aplica migrações
alembic revision --autogenerate -m "descricao"        # cria nova migração
alembic downgrade -1                                  # desfaz a última
```

Nos deploys com Docker (EC2 e ECS) as migrações rodam sozinhas no `docker-entrypoint.sh`. No Lambda elas **não** rodam automaticamente (ver arquitetura 2).

---

## Arquiteturas de deploy

### 1. EC2 com Docker Compose

A API e o PostgreSQL rodam como contêineres na mesma instância EC2, orquestrados pelo `docker-compose.yml`. Os dados do banco ficam em um volume Docker.

```mermaid
flowchart LR
    U([Usuário]) -->|HTTP :8000| IGW[Internet Gateway]

    subgraph AWS["AWS - VPC"]
        IGW --> SG{{"Security Group<br/>22 (admin) / 8000 (API)"}}
        subgraph EC2["Instância EC2 (subnet pública)"]
            subgraph DC["Docker Compose"]
                API["Contêiner api<br/>FastAPI + Uvicorn"]
                DB[("Contêiner db<br/>PostgreSQL 16")]
                VOL[["Volume pgdata"]]
                API -->|"5432 (rede interna do Compose)"| DB
                DB --- VOL
            end
        end
        SG --> API
    end
```

**Passo a passo**

1. Crie uma instância EC2 (Amazon Linux 2023 ou Ubuntu) em subnet pública, com IP público.
2. Security Group: libere a porta **22** (seu IP) e **8000** (ou 80, ajustando o mapeamento de portas no Compose).
3. Instale Docker e o plugin Compose. No Amazon Linux 2023:
   ```bash
   sudo dnf install -y docker git
   sudo systemctl enable --now docker
   sudo usermod -aG docker ec2-user   # reconecte a sessão SSH depois
   sudo mkdir -p /usr/local/lib/docker/cli-plugins
   sudo curl -SL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 \
     -o /usr/local/lib/docker/cli-plugins/docker-compose
   sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
   ```
4. Envie o projeto para a instância (`git clone` ou `scp`), crie o `.env` a partir do `.env.example` e suba:
   ```bash
   docker compose up -d --build
   ```
5. Teste: `curl http://IP_PUBLICO:8000/health`.

---

### 2. Lambda (ZIP) + RDS + ALB

O código e as dependências são empacotados em um **ZIP** e executados no **AWS Lambda** (adaptador Mangum). O **Application Load Balancer** recebe as requisições e as encaminha ao Lambda (target group do tipo *Lambda function*). O Lambda acessa o **RDS PostgreSQL** em subnets privadas.

```mermaid
flowchart LR
    U([Usuário]) -->|HTTP :80| ALB

    subgraph AWS["AWS - VPC"]
        subgraph PUB["Subnets públicas (2 AZs)"]
            ALB["Application Load Balancer"]
        end
        TG["Target Group<br/>tipo: Lambda"]
        subgraph PRIV["Subnets privadas (2 AZs)"]
            LAMBDA["Função Lambda<br/>Python 3.12 + FastAPI + Mangum<br/>(pacote ZIP)"]
            RDS[("RDS PostgreSQL")]
        end
        ALB --> TG
        TG -->|"invoca (evento ALB)"| LAMBDA
        LAMBDA -->|"5432 (SG do Lambda → SG do RDS)"| RDS
    end
```

**Passo a passo**

1. **RDS**: crie uma instância PostgreSQL (sem acesso público, em subnets privadas) com o banco `fluxo_caixa`. O Security Group do RDS deve aceitar a porta **5432** vindo do Security Group do Lambda e do ambiente usado para rodar as migrações.
2. **Gerar o ZIP** (precisa de Python 3 e `zip`; o script baixa wheels compatíveis com o Lambda x86_64, mesmo em Windows/macOS):
   ```bash
   bash scripts/build_lambda.sh      # gera fluxo-caixa-lambda.zip
   ```
3. **Lambda**: crie a função com runtime **Python 3.12**, arquitetura **x86_64**, handler **`app.lambda_handler.handler`**, e envie o ZIP (acima de 50 MB, envie via S3). Coloque a função na VPC (subnets privadas e um Security Group próprio). Defina a variável `DATABASE_URL` apontando para o endpoint do RDS. Timeout sugerido: 30 s.
4. **Migrações**: o Lambda não executa o Alembic. Rode uma vez a partir de um ambiente com acesso ao RDS (por exemplo, a instância EC2 da arquitetura 1, na mesma VPC):
   ```bash
   docker run --rm -e DATABASE_URL="postgresql+psycopg2://USUARIO:SENHA@ENDPOINT_RDS:5432/fluxo_caixa" \
     IMAGEM_DA_API alembic upgrade head
   ```
   (ou `alembic upgrade head` com as dependências instaladas localmente).
5. **ALB**: crie o ALB (internet-facing, subnets públicas) com um listener HTTP:80 e um *target group* do tipo **Lambda function** apontando para a função. Ao registrar o target, a AWS concede ao ALB a permissão de invocar a função (ou use `aws lambda add-permission` com o principal `elasticloadbalancing.amazonaws.com`).
6. Teste: `curl http://DNS_DO_ALB/health` e `http://DNS_DO_ALB/docs`.

> O Lambda dentro da VPC não tem internet por padrão. Isso não é necessário para esta API, pois ela só fala com o RDS.

---

### 3. ECS (Fargate) + ECR + RDS

A imagem Docker é construída e publicada no **Amazon ECR**. O **ECS (Fargate)** executa a imagem como um *service* atrás de um **ALB**, reutilizando o **RDS PostgreSQL** criado na arquitetura 2. As migrações rodam na inicialização do contêiner.

```mermaid
flowchart LR
    DEV(["Desenvolvedor<br/>docker build / push"]) -->|push da imagem| ECR[("Amazon ECR<br/>fluxo-caixa:latest")]
    U([Usuário]) -->|HTTP :80| ALB

    subgraph AWS["AWS - VPC"]
        subgraph PUB["Subnets públicas (2 AZs)"]
            ALB["Application Load Balancer"]
        end
        subgraph PRIV["Subnets privadas (2 AZs)"]
            subgraph ECS["Cluster ECS - Serviço Fargate"]
                T1["Task: contêiner api :8000"]
            end
            RDS[("RDS PostgreSQL<br/>(reaproveitado)")]
        end
        ALB -->|"Target Group (IP) :8000<br/>health check /health"| T1
        T1 -->|"5432 (SG da task → SG do RDS)"| RDS
    end

    ECR -.->|pull da imagem| T1
```

**Passo a passo**

1. **Repositório ECR** e **push** da imagem:
   ```bash
   aws ecr create-repository --repository-name fluxo-caixa --region REGIAO
   aws ecr get-login-password --region REGIAO | \
     docker login --username AWS --password-stdin ID_CONTA.dkr.ecr.REGIAO.amazonaws.com
   docker build -t fluxo-caixa .
   docker tag fluxo-caixa:latest ID_CONTA.dkr.ecr.REGIAO.amazonaws.com/fluxo-caixa:latest
   docker push ID_CONTA.dkr.ecr.REGIAO.amazonaws.com/fluxo-caixa:latest
   ```
2. **Cluster ECS** (Fargate) e **Task Definition**: imagem do ECR, porta **8000**, variável `DATABASE_URL` com o endpoint do RDS (de preferência via Secrets Manager/SSM), role de execução `ecsTaskExecutionRole` (para baixar a imagem do ECR e enviar logs ao CloudWatch). Se for construir a imagem em Mac com Apple Silicon, use `docker build --platform linux/amd64`.
3. **ALB** com target group do tipo **IP**, porta **8000**, health check em **`/health`**.
4. **Service ECS**: associe ao ALB, escolha subnets e Security Group da task. O SG da task deve aceitar a porta 8000 vindo do SG do ALB, e o SG do RDS deve aceitar a 5432 vindo do SG da task.
5. Teste: `curl http://DNS_DO_ALB/health`. As migrações são aplicadas pelo `docker-entrypoint.sh` ao iniciar a task (com várias tasks simultâneas, rode as migrações uma vez antes, como na arquitetura 2).
