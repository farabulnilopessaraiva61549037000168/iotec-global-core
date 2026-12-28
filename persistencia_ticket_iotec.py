from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict

DB_PADRAO = Path(r"C:\IOTEC\iotec_tickets.db")


def inicializar_banco(db_path: Path = DB_PADRAO) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cotacoes_ordem (
                ordem_id TEXT PRIMARY KEY,
                hash_politica TEXT NOT NULL,
                faixa TEXT NOT NULL,
                sku_base TEXT NOT NULL,
                valor_brl REAL NOT NULL,
                motivo TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'cotado',
                evento_asaas_id TEXT,
                criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
                atualizado_em TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def registrar_cotacao_ordem(
    ordem_id: str,
    decisao: Dict[str, Any],
    db_path: Path = DB_PADRAO,
) -> Dict[str, Any]:
    inicializar_banco(db_path)
    sel = decisao["selecionada"]
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO cotacoes_ordem (
                ordem_id, hash_politica, faixa, sku_base, valor_brl, motivo, status
            ) VALUES (?, ?, ?, ?, ?, ?, 'cotado')
            ON CONFLICT(ordem_id) DO UPDATE SET
                hash_politica = excluded.hash_politica,
                faixa = excluded.faixa,
                sku_base = excluded.sku_base,
                valor_brl = excluded.valor_brl,
                motivo = excluded.motivo,
                atualizado_em = CURRENT_TIMESTAMP
            WHERE cotacoes_ordem.status = 'cotado'
            """,
            (
                ordem_id,
                decisao["hash_politica"],
                sel["faixa"],
                sel["sku_base"],
                float(sel["valor_brl"]),
                decisao["motivo"],
            ),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT ordem_id, hash_politica, faixa, sku_base, valor_brl, motivo, status, evento_asaas_id
            FROM cotacoes_ordem WHERE ordem_id = ?
            """,
            (ordem_id,),
        ).fetchone()
    return {
        "ordem_id": row[0],
        "hash_politica": row[1],
        "faixa": row[2],
        "sku_base": row[3],
        "valor_brl": row[4],
        "motivo": row[5],
        "status": row[6],
        "evento_asaas_id": row[7],
    }


def liquidar_cotacao_idempotente(
    ordem_id: str,
    hash_politica: str,
    valor_brl: float,
    evento_asaas_id: str,
    db_path: Path = DB_PADRAO,
) -> Dict[str, Any]:
    inicializar_banco(db_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT hash_politica, valor_brl, status, evento_asaas_id FROM cotacoes_ordem WHERE ordem_id = ?",
            (ordem_id,),
        ).fetchone()
        if not row:
            return {"ok": False, "motivo": "ordem_nao_encontrada"}
        hash_db, valor_db, status_db, evento_db = row
        if hash_db != hash_politica or abs(float(valor_db) - float(valor_brl)) > 0.01:
            return {"ok": False, "motivo": "divergencia_politica_ou_valor"}
        if status_db == "liquidado" and evento_db == evento_asaas_id:
            return {"ok": True, "status": "liquidado", "duplicado": True}
        conn.execute(
            """
            UPDATE cotacoes_ordem
            SET status = 'liquidado', evento_asaas_id = ?, atualizado_em = CURRENT_TIMESTAMP
            WHERE ordem_id = ?
            """,
            (evento_asaas_id, ordem_id),
        )
        conn.commit()
    return {"ok": True, "status": "liquidado", "duplicado": False}