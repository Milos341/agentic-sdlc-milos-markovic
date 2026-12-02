"""Tests for WALLET-STORY-001, backend sub-stories BE-001.1 and BE-001.2."""

import json

import pytest

from wallet.api_handler import AddStockApiHandler
from wallet.domain import InvalidQuantityError, Stock, Wallet
from wallet.use_cases import AddStockToWalletUseCase


class FakeWalletRepository:
    """Fake WalletRepository: keeps wallets in memory and records writes."""

    def __init__(self, wallets):
        self._wallets = wallets
        self.loaded_ids = []
        self.saved = {}

    def load(self, wallet_id):
        self.loaded_ids.append(wallet_id)
        return self._wallets.get(wallet_id)

    def save(self, wallet_id, wallet):
        self.saved[wallet_id] = wallet
        self._wallets[wallet_id] = wallet


def test_wallet_be_001_2_s1_stock_is_added_to_the_wallet():
    # GIVEN a fake WalletRepository holds an empty wallet
    repository = FakeWalletRepository({"wallet-1": Wallet([])})
    use_case = AddStockToWalletUseCase(repository)

    # WHEN the use case adds a stock "bitcoin" with quantity 2
    use_case.add_stock("wallet-1", "bitcoin", 2)

    # THEN the wallet saved through the repository contains
    # the stock "bitcoin" with quantity 2
    assert repository.saved["wallet-1"].stocks == [Stock(2, "bitcoin")]


def test_wallet_be_001_2_s2_domain_rejects_an_invalid_quantity():
    # GIVEN a fake WalletRepository holds an empty wallet
    repository = FakeWalletRepository({"wallet-1": Wallet([])})
    use_case = AddStockToWalletUseCase(repository)

    # WHEN the use case adds a stock with quantity -5
    with pytest.raises(InvalidQuantityError):
        use_case.add_stock("wallet-1", "bitcoin", -5)

    # THEN an invalid-quantity error is raised
    # AND nothing is saved through the repository
    assert repository.saved == {}


def test_wallet_be_001_2_s3_adding_to_a_missing_wallet_creates_it():
    # GIVEN a fake WalletRepository holds no wallet with identifier "wallet-1"
    repository = FakeWalletRepository({})
    use_case = AddStockToWalletUseCase(repository)

    # WHEN the use case adds a stock "bitcoin" with quantity 2 for that identifier
    use_case.add_stock("wallet-1", "bitcoin", 2)

    # THEN a wallet is saved for that identifier
    # containing the stock "bitcoin" with quantity 2
    assert repository.saved["wallet-1"].stocks == [Stock(2, "bitcoin")]


def test_wallet_be_001_2_s4_adding_an_existing_stock_type_sums_quantities():
    # GIVEN a fake WalletRepository holds a wallet with "bitcoin" and quantity 2
    repository = FakeWalletRepository({"wallet-1": Wallet([Stock(2, "bitcoin")])})
    use_case = AddStockToWalletUseCase(repository)

    # WHEN the use case adds a stock "bitcoin" with quantity 3
    use_case.add_stock("wallet-1", "bitcoin", 3)

    # THEN the wallet saved through the repository contains
    # a single "bitcoin" stock with quantity 5
    assert repository.saved["wallet-1"].stocks == [Stock(5, "bitcoin")]


class FakeAddStockUseCase:
    """Fake use case: records the values it receives."""

    def __init__(self):
        self.calls = []

    def add_stock(self, wallet_id, stock_type, quantity):
        self.calls.append((wallet_id, stock_type, quantity))


def test_wallet_be_001_1_s1_handler_calls_use_case_and_returns_created_stock():
    # GIVEN the Wallet API Handler receives a request with stock type "bitcoin"
    # and quantity 2 for wallet "wallet-1"
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"stockType": "bitcoin", "quantity": 2}),
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the "add stock" use case is called with the parsed values
    assert use_case.calls == [("wallet-1", "bitcoin", 2)]
    # AND the handler returns a success response containing the stored stock
    assert response["statusCode"] == 201
    body = json.loads(response["body"])
    assert body == {"walletId": "wallet-1", "stockType": "bitcoin", "quantity": 2}


def test_wallet_be_001_1_s2_invalid_quantity_is_rejected_without_calling_use_case():
    # GIVEN the Wallet API Handler receives a request with quantity -5
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"stockType": "bitcoin", "quantity": -5}),
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the handler returns a 4xx validation error with a descriptive message
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_quantity"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]


def test_wallet_be_001_1_s3_missing_stock_type_is_rejected_without_calling_use_case():
    # GIVEN the Wallet API Handler receives a request without a stock type
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"quantity": 2}),
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the handler returns a 400 error with the code missing_stock_type
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "missing_stock_type"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]


def test_wallet_be_001_1_s4_invalid_json_body_is_rejected_without_calling_use_case():
    # GIVEN the Wallet API Handler receives a request whose body is not valid JSON
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": '{"stockType": "bitcoin", "quantity": ',
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the handler returns a 400 error with the code invalid_body
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_body"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]


def test_wallet_be_001_1_s5_non_numeric_quantity_is_rejected_without_calling_use_case():
    # GIVEN the Wallet API Handler receives a request with a non-numeric quantity
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"stockType": "bitcoin", "quantity": "two"}),
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the handler returns a 400 error with the code invalid_quantity
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_quantity"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]
