"""HTTP API handler (driving adapter) for the Wallet Valuation context."""

import json


class WalletApiHandler:
    """Entry adapter: parses a request, calls the use case, maps the result to HTTP."""

    def __init__(self, calculate_wallet_value_use_case):
        self._calculate_wallet_value_use_case = calculate_wallet_value_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        currency = event["queryStringParameters"]["currency"]
        result = self._calculate_wallet_value_use_case.calculate(wallet_id, currency)
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"total": result.total, "currency": result.currency}),
        }
