from motor_ticket_iotec import selecionar_faixa_por_ocasiao
from persistencia_ticket_iotec import (
    liquidar_cotacao_idempotente,
    registrar_cotacao_ordem,
)
from datetime import datetime, timezone
import hmac, json, os, sqlite3
from pathlib import Path
from flask import Blueprint, jsonify, request

bp_comercial = Blueprint("comercial_iotec", __name__)

LEASE_DIR = Path(os.environ.get("IOTEC_LEASE_DIR", r"C:\IOTEC\state\leases_operacao"))
DB_PATH   = Path(os.environ.get("IOTEC_LEDGER_DB", r"C:\IOTEC\state\iotec_ledger.sqlite3"))
TABELA_SKU = {
    "IOTEC-AUD-01": 490.00,
    "IOTEC-SIS-02": 1290.00,
    "IOTEC-ANA-03": 790.00,
    "IOTEC-TEC-04": 1890.00,
}

def _db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS eventos_asaas (
            event_id TEXT PRIMARY KEY,
            ordem_id TEXT NOT NULL,
            evento TEXT NOT NULL,
            valor_brl REAL NOT NULL,
            processado_em TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS resumo_receita (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            receita_confirmada_brl REAL NOT NULL DEFAULT 0.0
        )
    """)
    conn.execute("INSERT OR IGNORE INTO resumo_receita (id, receita_confirmada_brl) VALUES (1, 0.0)")
    return conn

def _lease_ativo(ordem_id: str):
    arq = LEASE_DIR / f"lease_{ordem_id}.json"
    if not arq.exists():
        return False, None
    lease = json.loads(arq.read_text(encoding="utf-8"))
    if lease.get("estado") not in {"ATIVO", "ATIVO_FAILOVER"}:
        return False, lease
    exp = lease.get("expira_em")
    if not exp:
        return False, lease
    dt = datetime.fromisoformat(exp)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt > datetime.now(timezone.utc), lease

@bp_comercial.post("/api/checkout")
def api_checkout():
    dados = request.get_json(silent=True) or {}
    ordem_id = (dados.get("ordem_id") or "").strip()
    sku = (dados.get("sku") or "").strip()
    if not ordem_id or sku not in TABELA_SKU:
        return jsonify({"erro": "ordem_id ou sku invalido"}), 400
    if sku == "A5_EDITAIS_B2G":
        return jsonify({"erro": "A5_EDITAIS_B2G retido fora da vitrine"}), 403

    valido, lease = _lease_ativo(ordem_id)
    if not valido:
        return jsonify({"erro": "lease_inativo_ou_ausente", "ordem_id": ordem_id}), 423

    return jsonify({
        "status": "AGUARDANDO_LIQUIDACAO_ASAAS",
        "ordem_id": ordem_id,
        "sku": sku,
        "valor_brl": TABELA_SKU[sku],
        "executor": lease.get("executor"),
        "entrega_liberada": False,
    }), 202

@bp_comercial.post("/webhooks/asaas")
def webhook_asaas():
    esperado = os.environ.get("ASAAS_WEBHOOK_TOKEN", "")
    recebido = request.headers.get("asaas-access-token", "")
    if not esperado or not hmac.compare_digest(esperado, recebido):
        return jsonify({"erro": "assinatura_invalida"}), 401

    payload = request.get_json(silent=True) or {}
    event_id = str(payload.get("id") or "")
    evento = str(payload.get("event") or "")
    pagamento = payload.get("payment") or {}
    ordem_id = str(pagamento.get("externalReference") or "")
    valor = float(pagamento.get("value") or 0.0)

    if evento not in {"PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"}:
        return jsonify({"status": "ignorado", "evento": evento}), 200

    with _db() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO eventos_asaas (event_id, ordem_id, evento, valor_brl, processado_em) VALUES (?, ?, ?, ?, ?)",
            (event_id, ordem_id, evento, valor, datetime.now(timezone.utc).isoformat()),
        )
        if cur.rowcount == 0:
            receita = conn.execute("SELECT receita_confirmada_brl FROM resumo_receita WHERE id = 1").fetchone()[0]
            return jsonify({"status": "ok", "duplicado": True, "receita_confirmada_brl": receita}), 200

        conn.execute(
            "UPDATE resumo_receita SET receita_confirmada_brl = receita_confirmada_brl + ? WHERE id = 1",
            (valor,),
        )
        receita = conn.execute("SELECT receita_confirmada_brl FROM resumo_receita WHERE id = 1").fetchone()[0]

    return jsonify({
        "status": "liquidado",
        "ordem_id": ordem_id,
        "entrega_liberada": True,
        "receita_confirmada_brl": receita,
    }), 200

@bp_comercial.post("/api/cotacao-ticket")
def api_cotacao_ticket():
    dados = request.get_json(silent=True) or {}
    ordem_id = str(dados.get("ordem_id") or "").strip()
    if not ordem_id:
        return jsonify({"erro": "ordem_id_obrigatorio"}), 400

    decisao = selecionar_faixa_por_ocasiao(dados)
    if not decisao.get("permitido"):
        return jsonify(decisao), 423

    registro = registrar_cotacao_ordem(ordem_id, decisao)
    return jsonify({"ordem_id": ordem_id, "registro": registro, **decisao}), 200
