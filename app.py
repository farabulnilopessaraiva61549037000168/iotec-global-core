from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

@app.route('/health')
def health_check():
    return jsonify({
        "status": "online",
        "system": "IOTEC Core Engine Cloud",
        "sync": "active",
        "code": 200
    }), 200

@app.route('/')
def home():
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
        <meta charset="UTF-8">
        <title>IOTEC Ecossistema - Nuvem</title>
        <style>
            body { font-family: Arial, sans-serif; background: #0f172a; color: #f8fafc; text-align: center; padding-top: 50px; }
            .container { max-width: 600px; margin: auto; background: #1e293b; padding: 30px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.3); }
            h1 { color: #38bdf8; }
            p { color: #94a3b8; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>IOTEC Core Engine (Nuvem)</h1>
            <p>Infraestrutura pareada e operando em alta frequência global.</p>
            <p><strong>Status:</strong> Blindado e Ativo 24/7</p>
        </div>
    </body>
    </html>
    """)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
