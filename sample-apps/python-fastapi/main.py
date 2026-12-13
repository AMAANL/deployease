from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def index():
    return {"message": "Hello from FastAPI on DeployEase!"}


@app.get("/health")
def health():
    return {"status": "ok"}
