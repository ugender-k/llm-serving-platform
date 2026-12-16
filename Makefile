.PHONY: check serve smoke ui baseline prompts bench cluster deploy
check:
	python3 -m unittest discover -s tests
	PYTHONPYCACHEPREFIX=.local/pycache python3 -m compileall -q serving benchmarks data
	docker compose -f serving/docker-compose.yml config -q
	for f in scripts/*.sh serving/*.sh; do bash -n "$$f" || exit 1; done
serve:
	docker compose -f serving/docker-compose.yml up --build -d
smoke:
	bash serving/smoke_test.sh
ui:
	cd playground && npm install && npm run dev
baseline:
	uv run --python 3.11 --extra baseline uvicorn serving.baseline:app --port 8001
prompts:
	python3 data/fetch_squad_prompts.py
bench:
	python3 benchmarks/run.py vllm
cluster:
	bash scripts/cluster.sh
deploy:
	bash scripts/deploy.sh

.PHONY: metrics kind-smoke metrics-check
metrics:
	bash scripts/metrics.sh
kind-smoke:
	bash scripts/kind-smoke.sh
metrics-check:
	python3 scripts/metrics-check.py

.PHONY: kind-load
kind-load:
	bash scripts/kind-load.sh

.PHONY: kind-ui
kind-ui:
	bash scripts/kind-ui.sh

.PHONY: cd-plan cd-once cd-watch
cd-plan:
	python3 scripts/deliver.py --plan
cd-once:
	python3 scripts/deliver.py
cd-watch:
	python3 scripts/deliver.py --watch
