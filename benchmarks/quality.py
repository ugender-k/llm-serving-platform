"""Small deterministic sanity check. Do not use as an accuracy benchmark."""
import argparse
import json
import re
import urllib.request

CASES = [
    ("What is the capital of France? Answer in one word.", "Paris"),
    ("Calculate 12 + 7. Return only the number.", "19"),
    ("Read: The meeting is scheduled for Tuesday. On what day is the meeting? Answer in one word.", "Tuesday"),
]


def answer(url, prompt):
    data = {"model":"Qwen/Qwen2.5-1.5B-Instruct", "max_tokens":16, "temperature":0,
            "stream":True, "messages":[{"role":"user","content":prompt}]}
    req = urllib.request.Request(url+"/v1/chat/completions", json.dumps(data).encode(),
                                 {"Content-Type":"application/json"})
    chunks = []
    with urllib.request.urlopen(req,timeout=180) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            payload = line[5:].strip()
            if payload == b"[DONE]":
                return "".join(chunks)
            for choice in json.loads(payload)["choices"]:
                chunks.append(choice["delta"].get("content") or "")
    raise RuntimeError("Incomplete stream")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:8000")
    args = parser.parse_args()
    for question, expected in CASES:
        actual = answer(args.url,question)
        print(json.dumps(dict(prompt=question,expected=expected,actual=actual,
                              match=bool(re.fullmatch(expected+r"[.!]?",actual.strip(),re.I)))))
