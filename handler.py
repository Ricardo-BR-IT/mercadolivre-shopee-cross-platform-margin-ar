import json
import hmac
import hashlib
import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import datetime, timezone
from typing import Dict, Any

def _to_decimal(val: Any, default: str = "0.00") -> Decimal:
    """Safely convert input to Decimal with rounding."""
    try:
        return Decimal(str(val)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal(default)

def _validate_cnpj(cnpj: str) -> bool:
    """Validates Brazilian CNPJ using Mod-11 algorithm."""
    val = re.sub(r"\D", "", str(cnpj))
    if len(val) != 14 or val == val[0] * 14: return False
    def calc(digits, weights):
        s = sum(int(d) * w for d, w in zip(digits, weights))
        res = s % 11
        return 0 if res < 2 else 11 - res
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return val[-2:] == f"{calc(val[:12], w1)}{calc(val[:13], w2)}"

def calculate_net_margin_parity(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Calculates net margin with zero-division protection."""
    price = _to_decimal(payload.get("sale_price", 100.0))
    if price <= 0:
        return {"error": "Invalid sale_price", "net_margin": 0.0, "is_compliant": False}
    
    fee_rate = _to_decimal(payload.get("platform_fee_rate", 0.16))
    ship_cost = _to_decimal(payload.get("shipping_cost_actual", 0.0))
    tax_rate = Decimal("0.04") if payload.get("tax_nexus_state") == "SP" else Decimal("0.06")
    fulfillment = Decimal("15.00") if payload.get("is_full_fulfillment") else Decimal("0.00")
    
    total_costs = (price * fee_rate) + ship_cost + (price * tax_rate) + fulfillment
    net_profit = price - total_costs
    margin = net_profit / price
    
    threshold = _to_decimal(payload.get("target_margin_floor", 0.12))
    return {
        "net_margin": float(margin.quantize(Decimal("0.0001"))),
        "is_compliant": margin >= threshold,
        "breakdown": {"fees": float(price * fee_rate), "tax": float(price * tax_rate), "fulfillment": float(fulfillment)},
        "alert_msg": "Margin below threshold" if margin < threshold else "Margin healthy"
    }

def execute_action(action: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Routes domain actions for the Margin Arbitrage Guard."""
    if action == "calculate_net_margin_parity":
        return calculate_net_margin_parity(payload)
    elif action == "reconcile_shipping_subsidy_leakage":
        actual = _to_decimal(payload.get("shipping_cost_actual", 0))
        subsidized = _to_decimal(payload.get("shipping_subsidy_offered", 0))
        return {"leakage": float(max(Decimal("0.00"), actual - subsidized)), "status": "reconciled"}
    elif action == "sync_tax_nexus_threshold":
        cnpj = payload.get("cnpj", "")
        return {"cnpj_valid": _validate_cnpj(cnpj), "timestamp": datetime.now(timezone.utc).isoformat()}
    return {"error": "Unknown action", "action": action}

def handle_webhook(event_type: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Processes incoming Chrome Extension webhooks with HMAC verification."""
    secret = tenant_ctx.get("webhook_secret", "")
    if secret:
        signature = tenant_ctx.get("x_signature", "")
        computed = hmac.new(secret.encode(), json.dumps(payload).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, computed):
            return {"handled": False, "error": "Invalid signature"}
            
    result = execute_action("calculate_net_margin_parity", payload, tenant_ctx) if event_type in ["order.created", "orders/paid"] else {}
    return {
        "handled": True,
        "event_type": event_type,
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "data": result
    }

def get_sync_headers(tenant_ctx: Dict[str, Any]) -> Dict[str, str]:
    """Helper for authenticated Chrome Extension API sync."""
    token = tenant_ctx.get("access_token")
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"} if token else {}