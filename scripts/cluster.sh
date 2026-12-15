set -eu
kind get clusters | grep -qx inference || kind create cluster --name inference
docker build -t llm-serving-platform:phase1-cpu serving
kind load docker-image llm-serving-platform:phase1-cpu --name inference
kubectl --context kind-inference create namespace lab --dry-run=client -o yaml | kubectl --context kind-inference apply -f -
