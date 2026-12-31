# Commands for both parts of the project. Run them from the repository root.
# Each check has a backend and a frontend target, so CI can run one part alone.

export NEXT_TELEMETRY_DISABLED := 1

.PHONY: install \
	lint lint-backend lint-frontend \
	format format-backend format-frontend \
	boundaries boundaries-backend boundaries-frontend \
	test test-backend test-frontend \
	client dev

install:
	uv --directory backend sync
	pnpm --dir frontend install --frozen-lockfile
	pnpm --dir frontend exec playwright install chromium

lint: lint-backend lint-frontend

lint-backend:
	uv --directory backend run ruff check .

lint-frontend:
	pnpm --dir frontend run lint

# Checks the format; it does not rewrite files.
format: format-backend format-frontend

format-backend:
	uv --directory backend run ruff format --check .

format-frontend:
	pnpm --dir frontend run format

boundaries: boundaries-backend boundaries-frontend

boundaries-backend:
	uv --directory backend run lint-imports

boundaries-frontend:
	pnpm --dir frontend run boundaries

test: test-backend test-frontend

test-backend:
	uv --directory backend run pytest

test-frontend:
	pnpm --dir frontend run test

# Writes the API client of the web app from backend/openapi.json.
client:
	pnpm --dir frontend run client

# Starts the API and the web app. Ctrl+C stops both.
dev:
	node scripts/dev.mjs
