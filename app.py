from flask import Flask, jsonify

app = Flask(__name__)

@app.route('/')
def home():
    return "IOTEC ENGINE ONLINE — Agente Arquiteto Ativo em Nuvem"

@app.route('/health')
def health_check():
    return jsonify({
        "status": "online",
        "system": "IOTEC Core Engine Cloud",
        "sync": "active",
        "code": 200
    }), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)


@app.post("/webhook/asaas")
def webhook_asaas():
    expected = (os.environ.get("ASAAS_WEBHOOK_TOKEN") or "").strip()
    got = (request.headers.get("asaas-access-token") or "").strip()
    if not expected or got != expected:
        return jsonify({"error": "unauthorized"}), 401
    payload = request.get_json(silent=True) or {}
    payment = payload.get("payment") or {}
    return jsonify({"ok": True, "event": payload.get("event"), "payment_id": payment.get("id")}), 200
