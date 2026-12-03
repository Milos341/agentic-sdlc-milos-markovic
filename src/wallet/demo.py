"""Runnable kata demo: add stocks and print the wallet valuation."""

import json

from wallet.api_handler import AddStockApiHandler, WalletApiHandler
from wallet.rate_provider import HttpRateProvider
from wallet.use_cases import AddStockToWalletUseCase, CalculateWalletValueUseCase
from wallet.valuation import ValuationService

WALLET_ID = "demo-wallet"
RATE_PROVIDER_URL = "https://rates.example.com"
RESPONSES = {
    f"{RATE_PROVIDER_URL}/rates?from=bitcoin&to=USD": (200, '{"rate": 100}'),
    f"{RATE_PROVIDER_URL}/rates?from=petroleum&to=USD": (200, '{"rate": 2}'),
}


class InMemoryWalletRepository:
    """In-memory WalletRepository port implementation for the demo."""

    def __init__(self):
        self._wallets = {}

    def load(self, wallet_id):
        return self._wallets.get(wallet_id)

    def save(self, wallet_id, wallet):
        self._wallets[wallet_id] = wallet


def fake_http_get(url):
    """Built-in fake http_get: serves the demo's canned provider responses."""

    return RESPONSES[url]


def run():
    """Wire the real components, add demo stocks and return the valuation text."""

    repository = InMemoryWalletRepository()
    add_stock_handler = AddStockApiHandler(AddStockToWalletUseCase(repository))
    for stock_type, quantity in (("bitcoin", 2), ("petroleum", 3)):
        add_stock_handler.handle(
            {
                "pathParameters": {"walletId": WALLET_ID},
                "body": json.dumps({"stockType": stock_type, "quantity": quantity}),
            }
        )

    rate_provider = HttpRateProvider(fake_http_get, RATE_PROVIDER_URL)
    calculate_handler = WalletApiHandler(
        CalculateWalletValueUseCase(repository, ValuationService(rate_provider))
    )
    response = calculate_handler.handle(
        {
            "pathParameters": {"walletId": WALLET_ID},
            "queryStringParameters": {"currency": "USD"},
        }
    )
    return response["body"]


if __name__ == "__main__":
    print(run())
