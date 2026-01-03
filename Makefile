.PHONY: run test

BASE_URL ?= http://localhost:8000
EMAIL ?= demo@example.com
PASSWORD ?= secret
DOC_FILE ?=
DATABASE_URL ?= postgresql+asyncpg://postgres:postgres@localhost:5432/extract

export DATABASE_URL
export OPENAI_API_KEY
export JWT_SECRET_KEY

run:
	docker-compose up -d db
	@if [ -z "$(OPENAI_API_KEY)" ]; then \
		echo "OPENAI_API_KEY is required (export OPENAI_API_KEY=...)"; \
		exit 1; \
	fi
	@if [ -z "$(JWT_SECRET_KEY)" ]; then \
		echo "JWT_SECRET_KEY is required (export JWT_SECRET_KEY=...)"; \
		exit 1; \
	fi
	uv run alembic upgrade head
	uv run uvicorn app.main:app --reload

test:
	@if [ -z "$(DOC_FILE)" ]; then \
		echo "DOC_FILE is required (path to a PDF)"; \
		exit 1; \
	fi
	@command -v jq >/dev/null 2>&1 || { echo "jq is required for test"; exit 1; }
	@set -euo pipefail; \
	echo "Registering user..."; \
	curl -sS -X POST $(BASE_URL)/auth/register \
		-H 'Content-Type: application/json' \
		-d '{"email":"$(EMAIL)","password":"$(PASSWORD)"}' >/dev/null || true; \
	echo "Logging in..."; \
	TOKEN=$$(curl -sS -X POST $(BASE_URL)/auth/login \
		-H 'Content-Type: application/json' \
		-d '{"email":"$(EMAIL)","password":"$(PASSWORD)"}' | jq -r .access_token); \
	echo "Creating project..."; \
	PROJECT_ID=$$(curl -sS -X POST $(BASE_URL)/projects \
		-H "Authorization: Bearer $$TOKEN" \
		-H 'Content-Type: application/json' \
		-d '{"name":"Acme Extraction"}' | jq -r .id); \
	echo "Creating config..."; \
	CONFIG_ID=$$(curl -sS -X POST $(BASE_URL)/projects/$$PROJECT_ID/configs \
		-H "Authorization: Bearer $$TOKEN" \
		-H 'Content-Type: application/json' \
		-d '{"name":"Invoice Extractor","instructions_prompt":"Extract invoice number, date, total, and vendor.","output_schema_json":{"type":"object","properties":{"invoice_number":{"type":"string"},"invoice_date":{"type":"string"},"total":{"type":"number"},"vendor":{"type":"string"}},"required":["invoice_number","total","vendor"]},"model_settings_json":{"model":"gpt-4o-mini","temperature":0.2},"ocr_settings_json":{"language":"en","force_ocr":false}}' | jq -r .id); \
	echo "Previewing extraction..."; \
	curl -sS -X POST $(BASE_URL)/configs/$$CONFIG_ID/preview \
		-H "Authorization: Bearer $$TOKEN" \
		-F file=@$(DOC_FILE) >/dev/null; \
	echo "Publishing config..."; \
	curl -sS -X POST $(BASE_URL)/configs/$$CONFIG_ID/publish \
		-H "Authorization: Bearer $$TOKEN" >/dev/null; \
	echo "Creating API key..."; \
	API_KEY=$$(curl -sS -X POST $(BASE_URL)/projects/$$PROJECT_ID/api-keys \
		-H "Authorization: Bearer $$TOKEN" | jq -r .key); \
	echo "Public extraction..."; \
	curl -sS -X POST $(BASE_URL)/v1/extract/$$CONFIG_ID \
		-H "X-API-Key: $$API_KEY" \
		-F file=@$(DOC_FILE) >/dev/null; \
	echo "OK"
