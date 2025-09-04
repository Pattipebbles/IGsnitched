.PHONY: install migrate start test setup

setup:
	@echo "Setting up IGsnitched development environment..."
	pip install -r requirements.txt
	@echo "Setup complete! Copy .env.example to .env and configure your environment variables."

install:
	pip install -r requirements.txt

migrate:
	alembic upgrade head

migrate-create:
	alembic revision --autogenerate -m "$(MSG)"

start:
	uvicorn app.main:app --host 0.0.0.0 --port 5000 --reload

start-prod:
	uvicorn app.main:app --host 0.0.0.0 --port 5000

test:
	@echo "Running basic API tests..."
	@echo "Testing health endpoints..."
	curl -f http://localhost:5000/ || echo "Root endpoint failed"
	curl -f http://localhost:5000/api/dbcheck || echo "Database check failed"  
	curl -f http://localhost:5000/api/version || echo "Version endpoint failed"

dev:
	./start.sh