# Arambh — Makefile shortcuts

.PHONY: up up-bg up-infra down build logs shell-backend shell-ai test clean seed eval

## Start all services (sequential build to avoid OOM on Docker Desktop)
up:
	docker compose build --no-cache --parallel=false
	docker compose up

## Start in background
up-bg:
	docker compose build --no-cache --parallel=false
	docker compose up -d

## Build images one at a time (use this when Docker Desktop runs out of memory)
build:
	docker compose build --parallel=false backend
	docker compose build --parallel=false ai-services
	docker compose build --parallel=false crawler
	docker compose build --parallel=false frontend

## Start infrastructure only (MongoDB, Redis, Qdrant) — useful for local dev
up-infra:
	docker compose up -d mongodb redis qdrant

## Start without rebuilding (fastest — assumes images are already built)
start:
	docker compose up

## Stop all services
down:
	docker compose down

## Stop and remove all volumes (DELETES DATA)
clean:
	docker compose down -v --remove-orphans

## Rebuild a single service without touching others
rebuild-backend:
	docker compose build --no-cache backend
	docker compose up -d backend

rebuild-ai:
	docker compose build --no-cache ai-services
	docker compose up -d ai-services

rebuild-crawler:
	docker compose build --no-cache crawler
	docker compose up -d crawler

rebuild-frontend:
	docker compose build --no-cache frontend
	docker compose up -d frontend

## View logs
logs:
	docker compose logs -f

logs-backend:
	docker compose logs -f backend

logs-ai:
	docker compose logs -f ai-services

logs-crawler:
	docker compose logs -f crawler

## Shell access
shell-backend:
	docker compose exec backend bash

shell-ai:
	docker compose exec ai-services bash

shell-mongo:
	docker compose exec mongodb mongosh -u admin -p arambh_secret arambh

## Run tests
test:
	docker compose exec ai-services pytest tests/ -v
	docker compose exec backend pytest tests/ -v

test-ai:
	docker compose exec ai-services pytest tests/ -v

## RAG evaluation (all 4 ablation configs)
eval:
	docker compose exec ai-services python -m app.utils.evaluation

## With monitoring stack
up-monitoring:
	docker compose --profile monitoring up -d

## Help
help:
	@echo "Available commands:"
	@echo "  make up           - Build (sequential) + start all services"
	@echo "  make up-bg        - Build + start all services in background"
	@echo "  make build        - Build images one at a time (low memory)"
	@echo "  make start        - Start without rebuilding"
	@echo "  make up-infra     - Start only MongoDB/Redis/Qdrant"
	@echo "  make down         - Stop all services"
	@echo "  make clean        - Stop + delete all data volumes"
	@echo "  make rebuild-ai   - Rebuild ai-services only"
	@echo "  make eval         - Run RAG evaluation suite"
	@echo "  make logs         - View all logs"
	@echo "  make shell-ai     - Shell into ai-services"
	@echo "  make shell-mongo  - Mongo shell"
