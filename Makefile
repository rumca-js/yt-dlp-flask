.PHONY: help install run start dev test clean docker-build docker-run docker-push docker-publish compose-up compose-down

PORT ?= 5100
HOST ?= 0.0.0.0

IMAGE_NAME ?= yt-dlp-flask
IMAGE_TAG ?= latest
REGISTRY ?= $(USER_NAME)
IMAGE ?= $(if $(REGISTRY),$(REGISTRY)/$(IMAGE_NAME):$(IMAGE_TAG),$(IMAGE_NAME):$(IMAGE_TAG))

help:
	@echo "Available targets:"
	@echo "  make install         - Install dependencies with Poetry"
	@echo "  make run             - Start the server (default port $(PORT))"
	@echo "  make start           - Alias for run"
	@echo "  make dev             - Start the server with FLASK_DEBUG=true"
	@echo "  make test            - Run unit tests with pytest"
	@echo "  make clean           - Remove temporary download/cache files"
	@echo "  make docker-build    - Build Docker image ($(IMAGE))"
	@echo "  make docker-run      - Run Docker container on port $(PORT)"
	@echo "  make docker-publish  - Push Docker image (override with USER_NAME=... or REGISTRY=...)"
	@echo "  make compose-up      - Build and start via docker compose"
	@echo "  make compose-down    - Stop docker compose services"

install:
	poetry install

run:
	HOST=$(HOST) PORT=$(PORT) poetry run yt-dlp-flask

start: run

dev:
	HOST=$(HOST) PORT=$(PORT) FLASK_DEBUG=true poetry run yt-dlp-flask

test:
	poetry run pytest -v

clean:
	rm -rf downloads/* .pytest_cache

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm -p $(PORT):8000 -e HOST=0.0.0.0 -e PORT=8000 $(IMAGE)

docker-push:
	@if [ -z "$(REGISTRY)" ] && ! echo "$(IMAGE)" | grep -q '/'; then \
		echo "Error: set USER_NAME=<user> or REGISTRY=<registry> (e.g. make docker-publish USER_NAME=rozbujnik)"; \
		exit 1; \
	fi
	docker push $(IMAGE)

docker-publish: docker-push

compose-up:
	docker compose up --build

compose-down:
	docker compose down
