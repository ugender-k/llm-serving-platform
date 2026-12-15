from locust import HttpUser, task


class Chat(HttpUser):
    @task
    def chat(self):
        with self.client.post("/v1/chat/completions", json={
            "model":"Qwen/Qwen2.5-1.5B-Instruct", "temperature":0, "max_tokens":32,
            "messages":[{"role":"user","content":"Explain a KV cache."}]
        }, timeout=180, catch_response=True) as response:
            if not response.ok or not response.json().get("choices"):
                response.failure("No completion")
