.PHONY: install run server test lint docker-build docker-run

install:
	python3 -m venv .venv
	. .venv/bin/activate && pip install -r requirements.txt

run:
	streamlit run streamlit_app.py

server:
	python -m mcp_server.server

test:
	pytest -q

lint:
	ruff check .

docker-build:
	docker build -t mcp-rag-assistant .

docker-run:
	docker run --rm -p 8501:8501 --env-file .env -v $$(pwd)/data:/app/data mcp-rag-assistant
