PORT ?= {{PORT}}

.PHONY: run test lint

run:
	uvicorn main:app --host 0.0.0.0 --port $(PORT) --reload

test:
	pytest tests/ -v

lint:
	ruff check .
