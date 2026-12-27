import os
from flask import Flask, jsonify

app = Flask(__name__)

@app.get("/healthz")
def healthz():
    return jsonify({
        "ok": True,
        "servico": os.environ.get("RENDER_SERVICE_NAME", "iotec-wsgi"),
        "travas": {
            "disparo_automatico": False,
            "lance_automatico": False,
            "cobranca_emitida_automatica": False,
            "ibge_bloqueado": "2305332",
        },
    }), 200

try:
    from comercial_iotec import bp_comercial
    app.register_blueprint(bp_comercial)
except Exception as exc:
    @app.route("/api/checkout", methods=["POST"])
    @app.route("/webhooks/asaas", methods=["POST"])
    def borda_indisponivel():
        return jsonify({"erro": "blueprint_comercial_indisponivel", "detalhe": str(exc)}), 503
