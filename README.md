# MercadoLivre-Shopee Cross-Platform Margin Arbitrage Guard (CHROME_EXTENSION)

Automates real-time margin reconciliation by injecting a side panel overlay that calculates net profit after platform-specific fees, shipping subsidies, and tax nexus deductions. Prevents 'hidden loss' by alerting sellers when cross-platform price parity drops below a 12% net margin threshold.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/chrome_extension/mercadolivre-shopee-cross-platform-margin-ar
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/chrome_extension/mercadolivre-shopee-cross-platform-margin-ar/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/chrome_extension/mercadolivre-shopee-cross-platform-margin-ar`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/mercadolivre-shopee-cross-platform-margin-ar/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
