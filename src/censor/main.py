import whisperx
from fastapi import FastAPI

app = FastAPI(title="Censor Project")

@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Hello World"}