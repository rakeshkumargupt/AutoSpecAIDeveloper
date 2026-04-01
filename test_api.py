"""Quick connectivity test for the configured OpenAI-compatible endpoint."""
import os
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

api_key  = os.getenv("OPENAI_API_KEY", "")
model    = os.getenv("OPENAI_MODEL", "")
base_url = os.getenv("OPENAI_API_BASE", "").rstrip("/")

print(f"Model   : {model}")
print(f"Base URL: {base_url}")
print(f"API Key : {api_key[:12]}...")

resp = requests.post(
    f"{base_url}/chat/completions",
    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    json={
        "model": model,
        "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
        "max_tokens": 20,
    },
    timeout=60,
)

print(f"HTTP status : {resp.status_code}")
data = resp.json()
if resp.status_code == 200:
    msg = data["choices"][0]["message"]["content"]
    print(f"Response    : {msg}")
    print("\n✅  Connection successful!")
else:
    print(f"Error       : {data}")
    print("\n❌  Connection failed.")

