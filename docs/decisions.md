# Architecture decisions

## 1. CPU backend instead of GPU, for now
Running vLLM on its CPU backend rather than fighting GPU passthrough into a
local `kind`/`minikube` cluster. This project's point is to demonstrate
platform engineering — CI/CD, Kubernetes, canary rollout, observability,
load testing — not raw inference throughput. The CPU backend gives real
signals for all of that with far less infrastructure friction than getting
the NVIDIA device plugin and GPU Operator working inside a local kind
cluster. GPU acceleration is planned as a later, optional phase: the same
manifests should port to the GPU VM or a cloud GPU node pool with minimal
changes once the platform works end-to-end on CPU.

## 2. Serving engine: vLLM
Chosen over TGI because of existing hands-on experience with it (used in the
AI inferencing course, served on the GPU VM via the `vllm/vllm-openai`
Docker image). Its built-in OpenAI-compatible server also avoids hand-rolling
a FastAPI wrapper around a raw model.

## 3. Model: Qwen/Qwen2.5-1.5B-Instruct
Small enough to run acceptably on CPU, instruction-tuned for coherent
answers, Apache-2.0 licensed (no usage restrictions for a public portfolio
repo), and officially supported by vLLM.

## 4. Dataset role: SQuAD v2 as a traffic generator, not training data
No fine-tuning happens anywhere in this project. SQuAD (context, question)
pairs are pulled starting in Phase 6 to drive realistic, varied-length
prompts during load testing, instead of a single hardcoded test string.

## 5. Applied AI evaluation

Keep Qwen fixed and vary serving settings. Compare against a serial CPU baseline. Keep the API direct and local. Use separate scaling and rollout trials to avoid competing replica controllers on a 24 GB host.

## 6. Local release boundary

GitHub Actions publishes images. A local operator selects a revision and starts a deployment. Argo evaluates candidate scrape health inside kind. This avoids exposing a personal machine to public pull requests.
