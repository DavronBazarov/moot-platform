.PHONY: up down build logs sh test check migrate makemigrations \
        messages messages-compile messages-check

up:
	docker compose up -d --build db redis mailpit web worker beat tailwind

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
	docker compose run --rm web sh -c "ruff check . && ruff format --check . && python manage.py makemigrations --check --dry-run && python scripts/i18n_validate.py && python scripts/check_icons.py && python scripts/check_templates.py && python scripts/check_classes.py && pytest"

# Yangi/o'zgargan matnlarni .po ga yig'adi (tarjimasizlari bo'sh qoladi)
messages:
	docker compose run --rm web python manage.py makemessages -l uz -l ru -l en \
		--ignore=node_modules --ignore=staticfiles --ignore=media \
		--ignore=private_media --ignore=locale

# .po → .mo (jonli saytga ta'sir qilishi uchun web'ni qayta ishga tushiring)
messages-compile:
	docker compose run --rm web python manage.py compilemessages

# O'rin egallari (%(nom)s) va HTML teglar mosligini tekshiradi
messages-check:
	docker compose run --rm web python scripts/i18n_validate.py

migrate:
	docker compose run --rm web python manage.py migrate

makemigrations:
	docker compose run --rm web python manage.py makemigrations
