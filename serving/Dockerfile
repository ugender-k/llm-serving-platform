# Phase 1 uses the official vLLM CPU image for Linux ARM64 and AMD64.
# Docker selects the image variant for the target platform.
FROM vllm/vllm-openai-cpu:v0.31.0

EXPOSE 8000

# Use a 256 MiB KV cache and skip model compilation for local CPU serving.
RUN uv pip install --system vllm --torch-backend cpu
