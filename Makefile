# Convenience shortcuts. Run `make help` to list them.
.DEFAULT_GOAL := help
COMPOSE ?= docker compose

help:          ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

env:           ## Create .env from the template (first time only)
	@test -f .env || (cp .env.example .env && echo "Created .env - edit it and set JWT_SECRET_KEY, ADMIN_API_KEY, GEMINI_API_KEY")

build:         ## Build ALL images (backend, frontend, workers)
	$(COMPOSE) build

build-backend: ## Build only the backend image
	$(COMPOSE) build api

build-frontend: ## Build only the frontend image
	$(COMPOSE) build books-chat-ui

up:            ## Build and start the full stack in the background
	$(COMPOSE) up --build -d

dev:           ## Start the stack with frontend hot reload
	$(COMPOSE) -f docker-compose.yml -f docker-compose.frontend.yml up --build -d

down:          ## Stop the stack (keeps data)
	$(COMPOSE) down

reset:         ## Stop the stack and DELETE all data volumes
	$(COMPOSE) down -v

ps:            ## Show container status
	$(COMPOSE) ps

logs:          ## Follow API and frontend logs
	$(COMPOSE) logs -f api books-chat-ui

seed:          ## Insert 100 sample authors and books (run once)
	$(COMPOSE) exec -T api python - < seed_100.py

reindex:       ## Rebuild the keyword search index from PostgreSQL
	$(COMPOSE) exec api python -m scripts.reindex_books

migrate:       ## Apply database migrations
	$(COMPOSE) exec api alembic upgrade head

test:          ## Run the backend tests (no Docker needed)
	python -m pytest

.PHONY: help env build build-backend build-frontend up dev down reset ps logs seed reindex migrate test
