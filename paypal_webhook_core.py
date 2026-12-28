import base64
import json
import os
import sqlite3
import urllib.error
import urllib.request
from flask import Blueprint, jsonify, request

paypal_bp = Blueprint("paypal_bp", __name__)

DB_PATH = os.getenv("IOTEC_FINANCIAL_DB", r"C:\IOTEC\iotec_financial.db")
PAYPAL_ENV = os.getenv("PAYPAL_ENV", "sandbox").lower()
PAYPAL_WEBHOOK_ID = os.getenv("PAYPAL_WEBHOOK_ID", "")
PAYPAL_CLIENT_ID = os.getenv("PAYPAL_CLIENT_ID", "")
PAYPAL_CLIENT_SECRET = os.getenv("PAYPAL_CLIENT_SECRET", "")
VERIFY_SIG = os.getenv("PAYPAL_VERIFY_SIGNATURE", "true").lower() == "true"


def _api_base() -> str:
    return "https://api-m.paypal.com" if PAYPAL_ENV == "live" else "https://api-m.sandbox.paypal.com"


def _init_db() -> sqlite3.Connection:
    parent = os.path.dirname(DB_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS paypal_webhook_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chave_idempotencia TEXT NOT NULL UNIQUE,
            transmission_id TEXT NOT NULL,
            event_type TEXT,
            status_retencao TEXT NOT NULL,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    return conn


def _verify_paypal_signature(headers, body_obj: dict) -> bool:
    if not VERIFY_SIG:
        return False
    required = [
        "PAYPAL-TRANSMISSION-ID",
        "PAYPAL-TRANSMISSION-TIME",
        "PAYPAL-TRANSMISSION-SIG",
        "PAYPAL-CERT-URL",
        "PAYPAL-AUTH-ALGO",
    ]
    if not PAYPAL_WEBHOOK_ID or not PAYPAL_CLIENT_ID or not PAYPAL_CLIENT_SECRET:
        return False
    if any(not headers.get(h) for h in required):
        return False

    base = _api_base()
    token_b64 = base64.b64encode(f"{PAYPAL_CLIENT_ID}:{PAYPAL_CLIENT_SECRET}".encode()).decode()
    auth_req = urllib.request.Request(
        f"{base}/v1/oauth2/token",
        data=b"grant_type=client_credentials",
        method="POST",
    )
    auth_req.add_header("Authorization", f"Basic {token_b64}")
    auth_req.add_header("Content-Type", "application/x-www-form-urlencoded")

    try:
        with urllib.request.urlopen(auth_req, timeout=15) as resp:
            access_token = json.loads(resp.read().decode()).get("access_token", "")
        if not access_token:
            return False

        verify_payload = {
            "auth_algo": headers.get("PAYPAL-AUTH-ALGO"),
            "cert_url": headers.get("PAYPAL-CERT-URL"),
            "transmission_id": headers.get("PAYPAL-TRANSMISSION-ID"),
            "transmission_sig": headers.get("PAYPAL-TRANSMISSION-SIG"),
            "transmission_time": headers.get("PAYPAL-TRANSMISSION-TIME"),
            "webhook_id": PAYPAL_WEBHOOK_ID,
            "webhook_event": body_obj,
        }
        v_req = urllib.request.Request(
            f"{base}/v1/notifications/verify-webhook-signature",
            data=json.dumps(verify_payload).encode("utf-8"),
            method="POST",
        )
        v_req.add_header("Authorization", f"Bearer {access_token}")
        v_req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(v_req, timeout=15) as resp:
            return json.loads(resp.read().decode()).get("verification_status") == "SUCCESS"
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False


@paypal_bp.route("/webhooks/paypal", methods=["POST"])
def webhook_paypal():
    body = request.get_json(silent=True) or {}
    transmission_id = (
        request.headers.get("PAYPAL-TRANSMISSION-ID")
        or body.get("id")
        or ""
    ).strip()
    if not transmission_id:
        return jsonify({"ok": False, "erro": "missing_transmission_id"}), 400

    if not _verify_paypal_signature(request.headers, body):
        return jsonify({"ok": False, "erro": "invalid_paypal_signature"}), 401

    chave = f"paypal:{transmission_id}"
    raw_dump = json.dumps(body)
    retencao = "RETIDO_ERR_0001" if "PROD-0001" in raw_dump else "AGUARDANDO_REVISAO"

    conn = _init_db()
    try:
        conn.execute(
            """
            INSERT INTO paypal_webhook_events
                (chave_idempotencia, transmission_id, event_type, status_retencao)
            VALUES (?, ?, ?, ?)
            """,
            (chave, transmission_id, body.get("event_type", ""), retencao),
        )
        conn.commit()
        duplicado = False
    except sqlite3.IntegrityError:
        duplicado = True
    finally:
        conn.close()

    return jsonify({
        "ok": True,
        "gateway": "paypal",
        "chave": chave,
        "duplicado": duplicado,
        "retencao_prod_0001": "ERR-0001",
    }), 200
