.PHONY: dev migrate test schema audit check

dev:
	uv run python manage.py runserver 0.0.0.0:8000

migrate:
	uv run python manage.py migrate

makemigrations:
	uv run python manage.py makemigrations

test:
	uv run pytest

schema:
	uv run python manage.py spectacular --file openapi.yaml
	@echo "OpenAPI schema generated at openapi.yaml"

audit:
	uv run pip-audit

check:
	uv run python manage.py check
