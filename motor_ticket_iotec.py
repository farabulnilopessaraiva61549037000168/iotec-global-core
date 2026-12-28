from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict

TRAVAS_OBRIGATORIAS = {
    "disparo_automatico": False,
    "lance_automatico": False,
    "cobranca_emitida_automatica": False,
    "ibge_bloqueado": "2305332",
}


@dataclass(frozen=True)
class FaixaTicket:
    faixa: str          # baixo | medio | alto | altissimo
    sku_base: str       # IOTEC-AUD-01 | IOTEC-SIS-02 | IOTEC-ANA-03 | IOTEC-TEC-04
    valor_brl: float
    escopo: str
    sla_horas: int
    margem_minima_pct: float


FAIXAS_PADRAO: Dict[str, FaixaTicket] = {
    "baixo": FaixaTicket(
        faixa="baixo",
        sku_base="IOTEC-AUD-01",
        valor_brl=490.00,
        escopo="Diagnostico expresso automatizado + relatorio de conformidade inicial",
        sla_horas=24,
        margem_minima_pct=55.0,
    ),
    "medio": FaixaTicket(
        faixa="medio",
        sku_base="IOTEC-SIS-02",
        valor_brl=1290.00,
        escopo="Setup de automacao + borda WSGI/webhook + pacote de verificacao",
        sla_horas=48,
        margem_minima_pct=60.0,
    ),
    "alto": FaixaTicket(
        faixa="alto",
        sku_base="IOTEC-ANA-03",
        valor_brl=2490.00,
        escopo="Auditoria completa + telemetria consolidada + trilha de conciliacao",
        sla_horas=72,
        margem_minima_pct=65.0,
    ),
    "altissimo": FaixaTicket(
        faixa="altissimo",
        sku_base="IOTEC-TEC-04",
        valor_brl=4990.00,
        escopo="Arquitetura dedicada + governanca multi-fluxo + revisao tecnica prioritaria",
        sla_horas=96,
        margem_minima_pct=70.0,
    ),
}


def selecionar_faixa_por_ocasiao(
    sinal: Dict[str, Any],
    faixas: Dict[str, FaixaTicket] = FAIXAS_PADRAO,
) -> Dict[str, Any]:
    """
    Seleciona a faixa de ticket de acordo com a ocasião sem quebrar margem nem travas.
    """
    ibge = str(sinal.get("ibge_municipio") or "").strip()
    if ibge == TRAVAS_OBRIGATORIAS["ibge_bloqueado"]:
        return {
            "permitido": False,
            "motivo": "ibge_bloqueado_2305332",
            "travas": TRAVAS_OBRIGATORIAS,
        }

    manual = (sinal.get("ajuste_manual_faixa") or "").strip().lower()
    if manual in faixas:
        escolhida = faixas[manual]
        motivo = "ajuste_manual_aprovado"
    else:
        perfil = (sinal.get("perfil_comprador") or "auto").strip().lower()
        conv_alto = float(sinal.get("taxa_conversao_alto_7d") or 0.0)
        abandonos = int(sinal.get("checkouts_abandonados_24h") or 0)
        orcamento = sinal.get("orcamento_declarado_brl")

        if orcamento is not None:
            val = float(orcamento)
            if val >= 4500:
                escolhida = faixas["altissimo"]
                motivo = "orcamento_declarado_altissimo"
            elif val >= 2000:
                escolhida = faixas["alto"]
                motivo = "orcamento_declarado_alto"
            elif val >= 900:
                escolhida = faixas["medio"]
                motivo = "orcamento_declarado_medio"
            else:
                escolhida = faixas["baixo"]
                motivo = "orcamento_declarado_baixo"
        elif perfil == "enterprise":
            escolhida = faixas["altissimo"] if conv_alto >= 0.08 else faixas["alto"]
            motivo = "perfil_enterprise"
        elif perfil == "entrada":
            escolhida = faixas["baixo"]
            motivo = "perfil_entrada"
        else:
            if conv_alto < 0.03 and abandonos >= 5:
                escolhida = faixas["baixo"]
                motivo = "queda_conversao_alto_ativa_entrada"
            elif conv_alto >= 0.12:
                escolhida = faixas["alto"]
                motivo = "tracao_ticket_alto"
            else:
                escolhida = faixas["medio"]
                motivo = "equilibrio_padrao"

    ordem = ["baixo", "medio", "alto", "altissimo"]
    idx = ordem.index(escolhida.faixa)
    ancora = faixas[ordem[idx + 1]] if idx + 1 < len(ordem) else None

    payload_hash = {
        "faixa": escolhida.faixa,
        "sku_base": escolhida.sku_base,
        "valor_brl": escolhida.valor_brl,
        "motivo": motivo,
        "ibge": ibge,
    }
    hash_politica = hashlib.sha256(
        json.dumps(payload_hash, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:16]

    return {
        "permitido": True,
        "motivo": motivo,
        "hash_politica": hash_politica,
        "selecionada": {
            "faixa": escolhida.faixa,
            "sku_base": escolhida.sku_base,
            "valor_brl": escolhida.valor_brl,
            "escopo": escolhida.escopo,
            "sla_horas": escolhida.sla_horas,
            "margem_minima_pct": escolhida.margem_minima_pct,
        },
        "ancora_superior": (
            {
                "faixa": ancora.faixa,
                "sku_base": ancora.sku_base,
                "valor_brl": ancora.valor_brl,
            }
            if ancora
            else None
        ),
        "travas": TRAVAS_OBRIGATORIAS,
    }