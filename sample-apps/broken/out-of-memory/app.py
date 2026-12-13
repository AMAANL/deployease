from flask import Flask

app = Flask(__name__)

# Deliberately allocates memory beyond container limit when requested
_leaks: list[bytearray] = []


@app.get("/")
def index():
    _leaks.append(bytearray(256 * 1024 * 1024))
    return "Allocated 256MB"
