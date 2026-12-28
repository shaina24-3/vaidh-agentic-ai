"""Loads bge-m3 once and serves query vectors on localhost, so short-lived workers never reload 2.3 GB."""
from fastapi import FastAPI
from pydantic import BaseModel
from .corpus import encode_local

app = FastAPI()
class Q(BaseModel): text: str

@app.on_event("startup")
def warm(): encode_local("warm up")
@app.get("/health")
def health(): return {"ok": True}
@app.post("/embed")
def embed(q: Q): return {"vector": encode_local(q.text).tolist()}
