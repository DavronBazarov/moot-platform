.PHONY: up down build logs sh test check migrate makemigrations

up:
	docker compose up -d --build db redis web worker beat mailpit tailwind

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f --tail=100

sh:
	docker compose run --rm web bash

test:
	docker compose run --rm web pytest

check:
	docker compose run --rm web sh -c "ruff check . && ruff format --check . && python manage.py makemigrations --check --dry-run && pytest"

migrate:
	docker compose run --rm web python manage.py migrate

makemigrations:
	docker compose run --rm web python manage.py makemigrations
