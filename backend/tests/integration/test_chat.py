import json
import os

import httpx


def test_demo_chat():
    with httpx.Client(base_url=os.getenv("TEST_API_URL", "http://127.0.0.1:8000"), timeout=30) as client:
        profile = {"city": "Bengaluru", "diet": "veg", "budget": 1000}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def chat(text, **kwargs):
            response = client.post("/api/chat", json={"text": text, **kwargs})
            response.raise_for_status()
            return [json.loads(line[6:]) for line in response.text.splitlines() if line]

        assert chat("dosa under 400")[-1]["dishes"]
        assert chat("Add D0001")[-1]["cart"]["total"] == 343
        assert chat("make it two")[-1]["cart"]["total"] == 686
        preview = chat("preview")[-1]["preview"]
        order = chat("yes", preview=preview)[-1]["order"]
        assert chat("track", order=order)[-1]["reply"] == "Placed"
