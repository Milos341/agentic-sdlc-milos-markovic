"""HTTP API handler (driving adapter) for the Wallet Valuation context."""

import json


class WalletApiHandler:
    """Entry adapter: parses a request, calls the use case, maps the result to HTTP."""

    def __init__(self, calculate_wallet_value_use_case):
        self._calculate_wallet_value_use_case = calculate_wallet_value_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        query_parameters = event.get("queryStringParameters") or {}
        currency = query_parameters.get("currency")
        if currency is None:
            return self._response(
                400,
                {
                    "error": "missing_currency",
                    "message": "Target currency is required",
                },
            )
        result = self._calculate_wallet_value_use_case.calculate(wallet_id, currency)
        return self._response(200, {"total": result.total, "currency": result.currency})

    @staticmethod
    def _response(status_code, payload):
        return {
            "statusCode": status_code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(payload),
        }
