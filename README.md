# Document Extraction Configurator API

FastAPI backend for creating, previewing, and publishing extraction configs with Docling + pydantic-ai.

## Requirements
- Python 3.10+
- Docker (optional, for local Postgres)
- OpenAI API key

## Local setup (uv)

```bash
uv venv
source .venv/bin/activate
uv pip install -e .
```

Set environment variables:

```bash
export DATABASE_URL='postgresql+asyncpg://postgres:postgres@localhost:5432/extract'
export OPENAI_API_KEY='sk-...'
export JWT_SECRET_KEY='change-me'
```

Run Postgres with docker-compose:

```bash
docker-compose up -d db
```

Run migrations:

```bash
alembic upgrade head
```

Start the API:

```bash
uvicorn app.main:app --reload
```

## Docker Compose (API + Postgres)

```bash
docker-compose up --build
```

## Sample curl flow

Register and login:

```bash
curl -s -X POST http://localhost:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","password":"secret"}'
```

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","password":"secret"}' | jq -r .access_token)
```

Create project:

```bash
PROJECT_ID=$(curl -s -X POST http://localhost:8000/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Acme Extraction"}' | jq -r .id)
```

Create config (draft):

```bash
CONFIG_ID=$(curl -s -X POST http://localhost:8000/projects/$PROJECT_ID/configs \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{
    "name":"Invoice Extractor",
    "instructions_prompt":"Extract invoice number, date, total, and vendor.",
    "output_schema_json":{
      "type":"object",
      "properties":{
        "invoice_number":{"type":"string"},
        "invoice_date":{"type":"string"},
        "total":{"type":"number"},
        "vendor":{"type":"string"}
      },
      "required":["invoice_number","total","vendor"]
    },
    "model_settings_json":{"model":"gpt-4o-mini","temperature":0.2},
    "ocr_settings_json":{"language":"en","force_ocr":false}
  }' | jq -r .id)
```

Preview extraction:

```bash
curl -s -X POST http://localhost:8000/configs/$CONFIG_ID/preview \
  -H "Authorization: Bearer $TOKEN" \
  -F file=@/path/to/document.pdf
```

Publish config:

```bash
curl -s -X POST http://localhost:8000/configs/$CONFIG_ID/publish \
  -H "Authorization: Bearer $TOKEN"
```

Create API key:

```bash
API_KEY=$(curl -s -X POST http://localhost:8000/projects/$PROJECT_ID/api-keys \
  -H "Authorization: Bearer $TOKEN" | jq -r .key)
```

Public extraction endpoint:

```bash
curl -s -X POST http://localhost:8000/v1/extract/$CONFIG_ID \
  -H "X-API-Key: $API_KEY" \
  -F file=@/path/to/document.pdf
```
# DOCextract
# DOCextract
# DOCextract
# DOCextract
