.PHONY: up test dbt
up:
	docker compose up -d --build --wait
test:
	python -m pytest -q
dbt:
	python -m src.serving.dbt_runner
