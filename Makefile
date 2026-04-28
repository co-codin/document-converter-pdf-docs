.PHONY: setup setup-backend setup-frontend dev dev-backend dev-frontend docker clean help

help:
	@echo "Targets:"
	@echo "  make setup     - one-time: create backend venv, install Python and frontend deps"
	@echo "  make dev       - run backend (:8000) and frontend (:5173) together"
	@echo "  make docker    - run via docker compose (port 8080)"
	@echo "  make clean     - remove venv, node_modules, build artifacts"

setup: setup-backend setup-frontend

setup-backend:
	cd backend && uv venv .venv --seed && .venv/bin/python -m pip install -q -r requirements.txt

setup-frontend:
	cd frontend && npm install

dev:
	@trap 'kill 0' INT TERM EXIT; \
	(cd backend && .venv/bin/uvicorn main:app --reload --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

dev-backend:
	cd backend && .venv/bin/uvicorn main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

docker:
	docker compose up --build

clean:
	rm -rf backend/.venv backend/__pycache__ frontend/node_modules frontend/dist
