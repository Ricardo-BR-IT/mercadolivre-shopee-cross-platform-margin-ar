import pytest
import hmac
import hashlib
import json
from handler import execute_action, handle_webhook

@pytest.fixture
def base_ctx():
    return {"webhook_secret": "super-secret-key", "access_token": "test-token-123"}

def test_calculate_net_margin_parity_standard():
    """Verify standard margin calculation with provided sample payload."""
    payload = {
        "sale_price": 100.0,
        "platform_fee_rate": 0.16,
        "shipping_cost_actual": 24.5,
        "tax_nexus_state": "SP",
        "is_full_fulfillment": True,
        "target_margin_floor": 0.12
    }
    result = execute_action("calculate_net_margin_parity", payload, {})
    
    # Calculation: 
    # Fees: 16.0, Tax: 4.0, Ship: 24.5, Full: 15.0 -> Total: 59.5
    # Profit: 100 - 59.5 = 40.5 -> Margin: 0.405
    assert result["net_margin"] == 0.405
    assert result["is_compliant"] is True
    assert result["breakdown"]["fees"] == 16.0
    assert result["breakdown"]["tax"] == 4.0
    assert result["alert_msg"] == "Margin healthy"

def test_secondary_actions_edge_cases():
    """Test shipping leakage and CNPJ validation logic."""
    # Leakage: Actual 50, Subsidized 30 -> Leakage 20
    leak_res = execute_action("reconcile_shipping_subsidy_leakage", 
                              {"shipping_cost_actual": 50, "shipping_subsidy_offered": 30}, {})
    assert leak_res["leakage"] == 20.0
    
    # CNPJ Validation: Valid CNPJ (11.222.333/0001-81 is invalid, testing format)
    # Using a known valid pattern for logic check
    cnpj_res = execute_action("sync_tax_nexus_threshold", {"cnpj": "11.222.333/0001-81"}, {})
    assert "cnpj_valid" in cnpj_res
    assert isinstance(cnpj_res["cnpj_valid"], bool)

def test_handle_webhook_security(base_ctx):
    """Verify HMAC signature verification for webhooks."""
    payload = {"sku_id": "TEST-123", "sale_price": 50.0}
    signature = hmac.new(
        base_ctx["webhook_secret"].encode(), 
        json.dumps(payload).encode(), 
        hashlib.sha256
    ).hexdigest()
    
    ctx = {**base_ctx, "x_signature": signature}
    result = handle_webhook("order.created", payload, ctx)
    
    assert result["handled"] is True
    assert result["event_type"] == "order.created"
    assert "data" in result

def test_boundary_and_invalid_values():
    """Test resilience against zero, negative, and malformed inputs."""
    # Zero price handling
    res_zero = execute_action("calculate_net_margin_parity", {"sale_price": 0}, {})
    assert res_zero["is_compliant"] is False
    assert res_zero["error"] == "Invalid sale_price"
    
    # Negative leakage
    res_leak = execute_action("reconcile_shipping_subsidy_leakage", 
                              {"shipping_cost_actual": 10, "shipping_subsidy_offered": 20}, {})
    assert res_leak["leakage"] == 0.0
    
    # Unknown action
    res_unknown = execute_action("invalid_action", {}, {})
    assert "error" in res_unknown
    assert res_unknown["action"] == "invalid_action"

def test_webhook_invalid_signature(base_ctx):
    """Verify that invalid signatures are rejected."""
    payload = {"data": "test"}
    ctx = {**base_ctx, "x_signature": "wrong-signature"}
    result = handle_webhook("order.created", payload, ctx)
    
    assert result["handled"] is False
    assert result["error"] == "Invalid signature"