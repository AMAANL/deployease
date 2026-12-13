import requests  # Deliberately missing from requirements.txt
from flask import Flask

app = Flask(__name__)


@app.get("/")
def index():
    return str(requests.__version__)
