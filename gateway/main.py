"""Gateway / load balancer - Owner: Member 3. STARTER: health endpoint only."""
from fastapi import FastAPI

app = FastAPI(title="gateway")


@app.get("/health")
def health():
    return {"status": "ok"}
