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

_erro_comercial = None
try:
    from comercial_iotec import bp_comercial
    app.register_blueprint(bp_comercial)
except Exception as exc:
    _erro_comercial = str(exc)

    @app.route("/api/checkout", methods=["POST"])
    @app.route("/webhooks/asaas", methods=["POST"])
    def borda_indisponivel():
        return jsonify({"erro": "blueprint_comercial_indisponivel", "detalhe": _erro_comercial}), 503

_erro_paypal = None
try:
    from paypal_webhook_core import paypal_bp
    app.register_blueprint(paypal_bp)
except Exception as exc:
    _erro_paypal = str(exc)

    @app.route("/webhooks/paypal", methods=["POST"])
    def paypal_indisponivel():
        return jsonify({
            "ok": False,
            "erro": "blueprint_paypal_indisponivel",
            "detalhe": _erro_paypal,
            "retencao_prod_0001": "ERR-0001",
        }), 503
