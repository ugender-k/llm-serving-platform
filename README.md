# LLM Serving Platform

A production-style LLM serving platform, built to demonstrate platform
engineering (CI/CD, Kubernetes, canary rollout, observability, load testing)
rather than domain-specific AI work. The model and dataset are deliberately
kept simple so the infrastructure is what gets evaluated — see
[`docs/decisions.md`](docs/decisions.md) for why.

## Status: Phase 1 — model serving core

- [x] Phase 1: Model serving core (this phase)
- [ ] Phase 2: CI/CD (GitHub Actions)
- [ ] Phase 3: Kubernetes deployment (local kind cluster, HPA)
- [ ] Phase 4: Canary rollout + automatic rollback
- [ ] Phase 5: Observability (Prometheus + Grafana + tracing)
- [ ] Phase 6: Load testing + cost/perf report
- [ ] Phase 7: Architecture write-up

## Phase 1: what's here

- `serving/Dockerfile` — vLLM CPU-backed OpenAI-compatible server
- `serving/docker-compose.yml` — convenience build/run with a persistent
  Hugging Face cache volume
- `serving/smoke_test.sh` — Phase 1 gate check
- `data/fetch_squad_prompts.py` — SQuAD v2 puller (not used until Phase 6;
  written now while the data shape is fresh)
- `docs/decisions.md` — architecture decisions log, started here

## Run it (Phase 1 gate)

```bash
cd serving
docker compose up --build
```

First start will take a while — it's downloading the Qwen2.5-1.5B-Instruct
weights from Hugging Face (~3GB) into the `hf-cache` volume. Subsequent
restarts are fast.

In a second terminal, once it's up:

```bash
bash serving/smoke_test.sh
```

You should see a coherent JSON response answering the test question. That's
the Phase 1 gate — once it passes, Phase 2 (CI/CD) starts.

The Dockerfile uses the official vLLM CPU image. Docker selects the Linux
ARM64 variant on Apple Silicon and the Linux AMD64 variant on x86-64.
