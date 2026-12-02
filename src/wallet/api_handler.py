"""HTTP API handlers (driving adapters) for the Wallet Valuation context."""

import json
import logging

from wallet.domain import InvalidQuantityError, RateProviderError
from wallet.use_cases import WalletNotFound


def _response(status_code, payload):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload),
    }


def _error(status_code, error, message):
    return _response(status_code, {"error": error, "message": message})


class WalletApiHandler:
    """Entry adapter: parses a request, calls the use case, maps the result to HTTP."""

    def __init__(self, calculate_wallet_value_use_case):
        self._calculate_wallet_value_use_case = calculate_wallet_value_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        query_parameters = event.get("queryStringParameters") or {}
        currency = query_parameters.get("currency")
        if currency is None:
            return _error(400, "missing_currency", "Target currency is required")
        try:
            result = self._calculate_wallet_value_use_case.calculate(
                wallet_id, currency
            )
        except RateProviderError as error:
            logging.getLogger(__name__).warning(
                "Rate provider failure while valuing wallet %s: %s", wallet_id, error
            )
            return _error(
                503, "valuation_unavailable", "Valuation is currently unavailable"
            )
        if isinstance(result, WalletNotFound):
            return _error(404, "wallet_not_found", "Wallet not found")
        return _response(200, {"total": result.total, "currency": result.currency})


class AddStockApiHandler:
    """Entry adapter for adding a stock: parses the request, calls the use case."""

    def __init__(self, add_stock_use_case):
        self._add_stock_use_case = add_stock_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        body = self._parse_body(event)
        if body is None:
            return _error(400, "invalid_body", "Request body must be valid JSON")
        stock_type = body.get("stockType")
        if not stock_type:
            return _error(400, "missing_stock_type", "Stock type is required")
        quantity = body.get("quantity")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return _error(400, "invalid_quantity", "Quantity must be a positive number")
        try:
            self._add_stock_use_case.add_stock(wallet_id, stock_type, quantity)
        except InvalidQuantityError as error:
            return _error(400, "invalid_quantity", str(error))
        return _response(
            201,
            {"walletId": wallet_id, "stockType": stock_type, "quantity": quantity},
        )

    @staticmethod
    def _parse_body(event):
        try:
            body = json.loads(event["body"])
        except (KeyError, TypeError, json.JSONDecodeError):
            return None
        return body if isinstance(body, dict) else None


class GetWalletApiHandler:
    """Entry adapter for viewing a wallet: parses the request, calls the use case."""

    def __init__(self, get_wallet_use_case):
        self._get_wallet_use_case = get_wallet_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        result = self._get_wallet_use_case.get(wallet_id)
        if isinstance(result, WalletNotFound):
            return _error(404, "wallet_not_found", "Wallet not found")
        return _response(
            200,
            {
                "walletId": wallet_id,
                "stocks": [
                    {"stockType": stock.stock_type, "quantity": stock.quantity}
                    for stock in result.stocks
                ],
            },
        )


class StockApiHandler:
    """Entry adapter for changing or removing a stock in a wallet."""

    def __init__(self, update_use_case, remove_use_case):
        self._update_use_case = update_use_case
        self._remove_use_case = remove_use_case

    def handle(self, event):
        wallet_id = event["pathParameters"]["walletId"]
        stock_type = event["pathParameters"]["stockType"]
        http_method = event["httpMethod"]
        if http_method == "PUT":
            body = AddStockApiHandler._parse_body(event)
            if body is None:
                return _error(400, "invalid_body", "Request body must be valid JSON")
            quantity = body.get("quantity")
            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity <= 0
            ):
                return _error(
                    400, "invalid_quantity", "Quantity must be a positive number"
                )
            result = self._update_use_case.update(wallet_id, stock_type, quantity)
            if isinstance(result, WalletNotFound):
                return _error(404, "wallet_not_found", "Wallet not found")
            return _response(
                200,
                {
                    "walletId": wallet_id,
                    "stockType": stock_type,
                    "quantity": quantity,
                },
            )
        if http_method == "DELETE":
            result = self._remove_use_case.remove(wallet_id, stock_type)
            if isinstance(result, WalletNotFound):
                return _error(404, "wallet_not_found", "Wallet not found")
            return _response(
                200,
                {
                    "walletId": wallet_id,
                    "stockType": stock_type,
                    "removed": True,
                },
            )
        return _error(405, "method_not_allowed", "Method not allowed")
