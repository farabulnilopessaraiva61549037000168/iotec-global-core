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
