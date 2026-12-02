"""HTTP API handler (driving adapter) for the Wallet Valuation context."""

import json

from wallet.use_cases import WalletNotFound


class WalletApiHandler:
    """Entry adapter: parses a request, calls the use case, maps the result to HTTP."""

    def __init__(self, calculate_wallet_value_use_case):
        self._calculate_wallet_value_use_case = calculate_wallet_value_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        query_parameters = event.get("queryStringParameters") or {}
        currency = query_parameters.get("currency")
        if currency is None:
            return self._error(400, "missing_currency", "Target currency is required")
        result = self._calculate_wallet_value_use_case.calculate(wallet_id, currency)
        if isinstance(result, WalletNotFound):
            return self._error(404, "wallet_not_found", "Wallet not found")
        return self._response(200, {"total": result.total, "currency": result.currency})

    def _error(self, status_code, error, message):
        return self._response(status_code, {"error": error, "message": message})

    @staticmethod
    def _response(status_code, payload):
        return {
            "statusCode": status_code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(payload),
        }
