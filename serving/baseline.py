"""Serial CPU reference endpoint for the benchmark client."""
import json
import os
from threading import Lock, Thread

import torch
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer

app = FastAPI()
name = os.getenv("MODEL_PATH", "Qwen/Qwen2.5-1.5B-Instruct")
revision = os.getenv("REVISION", "main")
torch.set_num_threads(4)
tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
model = AutoModelForCausalLM.from_pretrained(name, revision=revision, torch_dtype="auto").eval()
if os.getenv("INT8") == "1":
    if torch.backends.quantized.engine == "none" and "qnnpack" in torch.backends.quantized.supported_engines:
        torch.backends.quantized.engine = "qnnpack"
    model = torch.ao.quantization.quantize_dynamic(model.float(), {torch.nn.Linear}, dtype=torch.qint8, inplace=True)
lock = Lock()


def event(delta, usage=None):
    return "data: " + json.dumps({"choices": [{"delta": delta}], "usage": usage}) + "\n\n"


def generate(body):
    with lock:
        ids = tokenizer.apply_chat_template(body["messages"], add_generation_prompt=True, return_tensors="pt")
        streamer = TextIteratorStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True, timeout=180)
        result = []

        def decode():
            with torch.inference_mode():
                result.append(model.generate(ids, attention_mask=torch.ones_like(ids), max_new_tokens=min(512, body["max_tokens"]),
                                             do_sample=False, streamer=streamer))

        worker = Thread(target=decode)
        worker.start()
        try:
            for chunk in streamer:
                if chunk:
                    yield event({"content": chunk})
            worker.join()
            yield event({}, {"prompt_tokens": ids.shape[1], "completion_tokens": result[0].shape[1]-ids.shape[1]})
            yield "data: [DONE]\n\n"
        finally:
            worker.join()


@app.post("/v1/chat/completions")
def chat(body: dict):
    return StreamingResponse(generate(body), media_type="text/event-stream")
