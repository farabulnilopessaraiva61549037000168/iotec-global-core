from flask import Flask
from comercial_iotec import bp_comercial

app = Flask(__name__)
app.register_blueprint(bp_comercial)

@app.get("/healthz")
def healthz():
    return {"status": "ok", "servico": "iotec-render-wsgi"}, 200