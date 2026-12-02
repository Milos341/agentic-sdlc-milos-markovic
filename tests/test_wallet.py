"""Tests for WALLET-STORY-001, 002 and 004, backend sub-stories."""

import json
from decimal import Decimal

import pytest

from wallet.api_handler import (
    AddStockApiHandler,
    GetWalletApiHandler,
    StockApiHandler,
    WalletApiHandler,
)
from wallet.domain import InvalidQuantityError, Stock, Wallet
from wallet.persistence import DynamoDbWalletRepository
from wallet.use_cases import (
    AddStockToWalletUseCase,
    GetWalletUseCase,
    RemoveStockUseCase,
    UpdateStockQuantityUseCase,
    WalletNotFound,
)
from wallet.valuation import ValuationResult


class FakeWalletRepository:
    """Fake WalletRepository: keeps wallets in memory and records writes."""

    def __init__(self, wallets):
        self.wallets = wallets
        self.loaded_ids = []
        self.saved = {}

    def load(self, wallet_id):
        self.loaded_ids.append(wallet_id)
        return self.wallets.get(wallet_id)

    def save(self, wallet_id, wallet):
        self.saved[wallet_id] = wallet
        self.wallets[wallet_id] = wallet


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


class FakeDynamoDbTable:
    """Fake DynamoDB table: stores items and returns numbers as Decimal."""

    def __init__(self):
        self.items = {}

    def put_item(self, **kwargs):
        stored = dict(kwargs["Item"])
        for stock in stored.get("stocks", []):
            stock["quantity"] = Decimal(stock["quantity"])
        self.items[stored["pk"]] = stored

    def get_item(self, **kwargs):
        item = self.items.get(kwargs["Key"]["pk"])
        if item is None:
            return {}
        return {"Item": item}


def test_wallet_be_001_3_s1_saved_wallet_can_be_loaded_again():
    # GIVEN a wallet with the stock "bitcoin" and quantity 2 is saved
    # through the DynamoDB Wallet Repository
    table = FakeDynamoDbTable()
    repository = DynamoDbWalletRepository(table)
    repository.save("wallet-1", Wallet([Stock(2, "bitcoin")]))

    # WHEN the wallet is loaded by its identifier
    loaded = repository.load("wallet-1")

    # THEN the loaded wallet contains the stock "bitcoin" with quantity 2
    assert loaded.stocks == [Stock(2, "bitcoin")]
    # AND the quantity is a plain int, not the Decimal DynamoDB returns
    assert isinstance(loaded.stocks[0].quantity, int)
    # AND the item was written under the wallet key
    assert table.items["WALLET#wallet-1"]["stocks"] == [
        {"stockType": "bitcoin", "quantity": Decimal(2)}
    ]


def test_wallet_be_001_3_s2_loading_an_unknown_wallet_id_returns_none():
    # GIVEN no wallet was ever saved for identifier "wallet-unknown"
    table = FakeDynamoDbTable()
    repository = DynamoDbWalletRepository(table)

    # WHEN the DynamoDB Wallet Repository loads that identifier
    loaded = repository.load("wallet-unknown")

    # THEN None is returned, the contract the use cases rely on
    assert loaded is None


def _wire_add_stock_endpoint(repository):
    """Wire the real handler and use case with only a fake repository."""
    use_case = AddStockToWalletUseCase(repository)
    return AddStockApiHandler(use_case)


def test_wallet_story_001_s1_added_stock_is_stored_and_confirmed():
    # GIVEN I have a wallet that does not contain any bitcoin
    repository = FakeWalletRepository({"wallet-1": Wallet([])})
    handler = _wire_add_stock_endpoint(repository)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"stockType": "bitcoin", "quantity": 2}),
    }

    # WHEN I add a stock of type "bitcoin" with quantity 2
    response = handler.handle(event)

    # THEN the wallet contains a stock of type "bitcoin" with quantity 2
    assert repository.saved["wallet-1"].stocks == [Stock(2, "bitcoin")]
    # AND the response confirms the stored stock
    assert response["statusCode"] == 201
    body = json.loads(response["body"])
    assert body == {"walletId": "wallet-1", "stockType": "bitcoin", "quantity": 2}


def test_wallet_story_001_s2_invalid_quantity_is_rejected_and_wallet_unchanged():
    # GIVEN I have a wallet holding one "petroleum" stock with quantity 3
    repository = FakeWalletRepository({"wallet-1": Wallet([Stock(3, "petroleum")])})
    handler = _wire_add_stock_endpoint(repository)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"stockType": "bitcoin", "quantity": -5}),
    }

    # WHEN I add a stock with quantity -5
    response = handler.handle(event)

    # THEN the request is rejected with a clear validation error (HTTP 4xx)
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_quantity"
    assert body["message"]
    # AND the wallet is unchanged: nothing was saved
    assert repository.saved == {}
    assert repository.wallets["wallet-1"].stocks == [Stock(3, "petroleum")]


def test_wallet_story_001_s3_missing_stock_type_is_rejected_and_wallet_unchanged():
    # GIVEN I have a wallet holding one "petroleum" stock with quantity 3
    repository = FakeWalletRepository({"wallet-1": Wallet([Stock(3, "petroleum")])})
    handler = _wire_add_stock_endpoint(repository)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"quantity": 2}),
    }

    # WHEN I add a stock without a stock type
    response = handler.handle(event)

    # THEN the request is rejected with a clear validation error (HTTP 4xx)
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "missing_stock_type"
    assert body["message"]
    # AND the wallet is unchanged: nothing was saved
    assert repository.saved == {}
    assert repository.wallets["wallet-1"].stocks == [Stock(3, "petroleum")]


def test_wallet_be_002_2_s1_wallet_is_loaded_through_the_repository():
    # GIVEN a fake WalletRepository holds a wallet
    # with 2 "bitcoin" and 3 "petroleum" for identifier "wallet-1"
    repository = FakeWalletRepository(
        {"wallet-1": Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])}
    )
    use_case = GetWalletUseCase(repository)

    # WHEN the use case gets the wallet for "wallet-1"
    result = use_case.get("wallet-1")

    # THEN the repository is asked to load the wallet by its identifier
    assert repository.loaded_ids == ["wallet-1"]
    # AND the result contains the stocks "bitcoin" 2 and "petroleum" 3
    assert isinstance(result, Wallet)
    assert result.stocks == [Stock(2, "bitcoin"), Stock(3, "petroleum")]


def test_wallet_be_002_2_s2_missing_wallet_returns_wallet_not_found():
    # GIVEN a fake WalletRepository returns None
    # for identifier "wallet-unknown"
    repository = FakeWalletRepository({})
    use_case = GetWalletUseCase(repository)

    # WHEN the use case gets the wallet for "wallet-unknown"
    result = use_case.get("wallet-unknown")

    # THEN a WalletNotFound result is returned
    assert isinstance(result, WalletNotFound)
    assert result.wallet_id == "wallet-unknown"
    # AND no stock list is constructed
    assert not hasattr(result, "stocks")


class FakeGetWalletUseCase:
    """Fake use case: records calls and returns a fixed wallet."""

    def __init__(self, result):
        self._result = result
        self.calls = []

    def get(self, wallet_id):
        self.calls.append(wallet_id)
        return self._result


def test_wallet_be_002_1_s1_handler_calls_use_case_and_lists_stocks():
    # GIVEN the handler receives a view request for a wallet identifier
    # that exists with 2 "bitcoin" and 3 "petroleum"
    use_case = FakeGetWalletUseCase(
        Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    )
    handler = GetWalletApiHandler(use_case)
    event = {"pathParameters": {"walletId": "wallet-1"}}

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the "get wallet" use case is called with the wallet identifier
    assert use_case.calls == ["wallet-1"]
    # AND the handler returns a success response listing both stocks
    # with type and quantity
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body == {
        "walletId": "wallet-1",
        "stocks": [
            {"stockType": "bitcoin", "quantity": 2},
            {"stockType": "petroleum", "quantity": 3},
        ],
    }


def test_wallet_be_002_1_s2_unknown_wallet_is_mapped_to_not_found():
    # GIVEN the "get wallet" use case returns a WalletNotFound result
    use_case = FakeGetWalletUseCase(WalletNotFound("wallet-unknown"))
    handler = GetWalletApiHandler(use_case)
    event = {"pathParameters": {"walletId": "wallet-unknown"}}

    # WHEN the handler maps the use case result to HTTP
    response = handler.handle(event)

    # THEN the client receives an HTTP 404 with the error code wallet_not_found
    assert response["statusCode"] == 404
    body = json.loads(response["body"])
    assert body == {"error": "wallet_not_found", "message": "Wallet not found"}
    # AND the response contains no stock list and no stack trace
    assert "stocks" not in body
    assert "Traceback" not in response["body"]


def _wire_get_wallet_endpoint(repository):
    """Wire the real get-wallet handler and use case with a fake repository."""
    return GetWalletApiHandler(GetWalletUseCase(repository))


def test_wallet_story_002_s1_wallet_contents_are_returned():
    # GIVEN I have a wallet containing 2 "bitcoin" and 3 "petroleum"
    repository = FakeWalletRepository(
        {"wallet-1": Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])}
    )
    handler = _wire_get_wallet_endpoint(repository)
    event = {"pathParameters": {"walletId": "wallet-1"}}

    # WHEN I request to view my wallet
    response = handler.handle(event)

    # THEN the response lists both stocks, each with its stock type and quantity
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body == {
        "walletId": "wallet-1",
        "stocks": [
            {"stockType": "bitcoin", "quantity": 2},
            {"stockType": "petroleum", "quantity": 3},
        ],
    }


def test_wallet_story_002_s2_unknown_wallet_is_reported_as_not_found():
    # GIVEN no wallet exists for the requested identifier
    repository = FakeWalletRepository({})
    handler = _wire_get_wallet_endpoint(repository)
    event = {"pathParameters": {"walletId": "wallet-unknown"}}

    # WHEN I request to view that wallet
    response = handler.handle(event)

    # THEN the response is a not-found error (HTTP 404)
    assert response["statusCode"] == 404
    body = json.loads(response["body"])
    assert body == {"error": "wallet_not_found", "message": "Wallet not found"}
    # AND no stock list is returned
    assert "stocks" not in body


def test_wallet_story_002_s3_saved_wallet_with_no_stocks_returns_an_empty_list():
    # GIVEN a wallet that was saved with no stocks
    repository = FakeWalletRepository({"wallet-1": Wallet([])})
    handler = _wire_get_wallet_endpoint(repository)
    event = {"pathParameters": {"walletId": "wallet-1"}}

    # WHEN I request to view that wallet
    response = handler.handle(event)

    # THEN the wallet loads and returns 200 with an empty list
    # (decided open question: a saved empty wallet is not "not found")
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body == {"walletId": "wallet-1", "stocks": []}


def test_wallet_story_004_s1_invalid_quantity_is_rejected():
    # GIVEN I have a wallet holding one "petroleum" stock with quantity 3
    repository = FakeWalletRepository({"wallet-1": Wallet([Stock(3, "petroleum")])})
    handler = _wire_add_stock_endpoint(repository)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"stockType": "bitcoin", "quantity": -5}),
    }

    # WHEN I add a stock with quantity -5
    response = handler.handle(event)

    # THEN the request is rejected with a 4xx validation error
    # (code invalid_quantity)
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_quantity"
    assert body["message"]
    # AND the wallet is unchanged and no valuation side effects occur
    assert repository.saved == {}
    assert repository.wallets["wallet-1"].stocks == [Stock(3, "petroleum")]


def test_wallet_story_004_s2_malformed_request_body_is_rejected():
    # GIVEN I have a wallet
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": '{"stockType": "bitcoin", "quantity": ',
    }

    # WHEN I send a request whose body is not valid JSON
    response = handler.handle(event)

    # THEN the request is rejected with a 400 error (code invalid_body)
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_body"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []


class FakeCalculateWalletValueUseCase:
    """Fake valuation use case: records calls and returns a fixed result."""

    def __init__(self, result):
        self._result = result
        self.calls = []

    def calculate(self, wallet_id, currency):
        self.calls.append((wallet_id, currency))
        return self._result


def test_wallet_story_004_s3_missing_target_currency_is_rejected():
    # GIVEN I have a wallet
    # AND the valuation handler is wired with a fake use case
    use_case = FakeCalculateWalletValueUseCase(
        ValuationResult(total=206, currency="USD")
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": None,
    }

    # WHEN I request a valuation without a target currency
    response = handler.handle(event)

    # THEN the request is rejected with a 400 error (code missing_currency)
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body == {
        "error": "missing_currency",
        "message": "Target currency is required",
    }
    # AND the "calculate wallet value" use case is not called
    assert use_case.calls == []


def test_wallet_be_004_1_s1_non_json_body_is_rejected():
    # GIVEN the AddStockApiHandler receives a request whose body
    # is not valid JSON
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": "not-json{",
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN a 400 error with the code invalid_body is returned
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "invalid_body"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]


def test_wallet_be_004_1_s2_negative_non_integer_or_boolean_quantity_is_rejected():
    # GIVEN the AddStockApiHandler receives a request with
    # quantity -5, a non-integer quantity, or a boolean quantity
    invalid_bodies = [
        json.dumps({"stockType": "bitcoin", "quantity": -5}),
        json.dumps({"stockType": "bitcoin", "quantity": 2.5}),
        json.dumps({"stockType": "bitcoin", "quantity": True}),
    ]

    for invalid_body in invalid_bodies:
        use_case = FakeAddStockUseCase()
        handler = AddStockApiHandler(use_case)
        event = {
            "pathParameters": {"walletId": "wallet-1"},
            "body": invalid_body,
        }

        # WHEN the handler processes the request
        response = handler.handle(event)

        # THEN a 400 error with the code invalid_quantity is returned
        assert response["statusCode"] == 400, invalid_body
        body = json.loads(response["body"])
        assert body["error"] == "invalid_quantity", invalid_body
        assert body["message"]
        # AND the "add stock" use case is not called
        assert use_case.calls == []
        # AND the error response contains no stack trace or internal details
        assert "Traceback" not in response["body"]


def test_wallet_be_004_1_s3_missing_stock_type_is_rejected():
    # GIVEN the AddStockApiHandler receives a request without a stock type
    use_case = FakeAddStockUseCase()
    handler = AddStockApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "body": json.dumps({"quantity": 2}),
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN a 400 error with the code missing_stock_type is returned
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body["error"] == "missing_stock_type"
    assert body["message"]
    # AND the "add stock" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]


def test_wallet_be_004_1_s4_missing_target_currency_is_rejected():
    # GIVEN the WalletApiHandler receives a valuation request
    # without a target currency
    use_case = FakeCalculateWalletValueUseCase(
        ValuationResult(total=206, currency="USD")
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {},
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN a 400 error with the code missing_currency is returned
    assert response["statusCode"] == 400
    body = json.loads(response["body"])
    assert body == {
        "error": "missing_currency",
        "message": "Target currency is required",
    }
    # AND the "calculate wallet value" use case is not called
    assert use_case.calls == []
    # AND the error response contains no stack trace or internal details
    assert "Traceback" not in response["body"]


def test_wallet_be_004_2_s1_domain_refuses_zero_or_negative_quantities():
    # GIVEN a Wallet holding no stocks
    for invalid_quantity in (0, -5):
        wallet = Wallet([])

        # WHEN add_stock is called with a stock whose quantity is
        # 0 or negative
        with pytest.raises(InvalidQuantityError):
            wallet.add_stock(Stock(invalid_quantity, "bitcoin"))

        # THEN InvalidQuantityError is raised
        # AND the wallet's stocks are unchanged
        assert wallet.stocks == []


def test_wallet_be_003_2_s1_updating_a_quantity_replaces_the_existing_entry():
    # GIVEN a fake WalletRepository holds a wallet with "bitcoin" 5
    repository = FakeWalletRepository({"wallet-1": Wallet([Stock(5, "bitcoin")])})
    use_case = UpdateStockQuantityUseCase(repository)

    # WHEN the use case sets the "bitcoin" quantity to 3
    use_case.update("wallet-1", "bitcoin", 3)

    # THEN the wallet saved through the repository contains
    # a single "bitcoin" stock with quantity 3
    assert repository.saved["wallet-1"].stocks == [Stock(3, "bitcoin")]


def test_wallet_be_003_2_s2_removing_a_stock_deletes_the_entry():
    # GIVEN a fake WalletRepository holds a wallet
    # with 2 "bitcoin" and 3 "petroleum"
    repository = FakeWalletRepository(
        {"wallet-1": Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])}
    )
    use_case = RemoveStockUseCase(repository)

    # WHEN the use case removes "bitcoin"
    use_case.remove("wallet-1", "bitcoin")

    # THEN the wallet saved through the repository contains
    # only "petroleum" with quantity 3
    assert repository.saved["wallet-1"].stocks == [Stock(3, "petroleum")]


def test_wallet_be_003_2_s3_no_save_happens_for_a_missing_wallet():
    # GIVEN a fake WalletRepository returns None
    # for the requested identifier
    actions = [
        ("update", lambda use_case: use_case.update("wallet-x", "bitcoin", 3)),
        ("remove", lambda use_case: use_case.remove("wallet-x", "bitcoin")),
    ]
    for action_name, action in actions:
        repository = FakeWalletRepository({})
        update_use_case = UpdateStockQuantityUseCase(repository)
        remove_use_case = RemoveStockUseCase(repository)

        # WHEN the use case updates or removes a stock in that wallet
        use_case = update_use_case if action_name == "update" else remove_use_case
        result = action(use_case)

        # THEN a WalletNotFound result is returned
        assert isinstance(result, WalletNotFound), action_name
        assert result.wallet_id == "wallet-x"
        # AND the repository is not asked to save anything
        assert repository.saved == {}, action_name


class RecordingUpdateUseCase:
    """Fake update use case: records calls and returns a fixed result."""

    def __init__(self, result=None):
        self.result = result
        self.calls = []

    def update(self, wallet_id, stock_type, quantity):
        self.calls.append((wallet_id, stock_type, quantity))
        return self.result


class RecordingRemoveUseCase:
    """Fake remove use case: records calls and returns a fixed result."""

    def __init__(self, result=None):
        self.result = result
        self.calls = []

    def remove(self, wallet_id, stock_type):
        self.calls.append((wallet_id, stock_type))
        return self.result


def test_wallet_be_003_1_s1_valid_update_and_remove_request():
    # GIVEN the handler receives a request for an existing wallet
    # with a stock type and a valid new quantity (update)
    # or a stock type (remove)
    update_use_case = RecordingUpdateUseCase()
    remove_use_case = RecordingRemoveUseCase()
    handler = StockApiHandler(update_use_case, remove_use_case)
    update_event = {
        "httpMethod": "PUT",
        "pathParameters": {"walletId": "wallet-1", "stockType": "bitcoin"},
        "body": json.dumps({"quantity": 3}),
    }
    remove_event = {
        "httpMethod": "DELETE",
        "pathParameters": {"walletId": "wallet-1", "stockType": "bitcoin"},
    }

    # WHEN the handler processes the requests
    update_response = handler.handle(update_event)
    remove_response = handler.handle(remove_event)

    # THEN the corresponding use case is called with the wallet
    # identifier and parsed values
    assert update_use_case.calls == [("wallet-1", "bitcoin", 3)]
    assert remove_use_case.calls == [("wallet-1", "bitcoin")]
    # AND a success response confirming the resulting stock or removal
    # is returned
    assert update_response["statusCode"] == 200
    assert json.loads(update_response["body"]) == {
        "walletId": "wallet-1",
        "stockType": "bitcoin",
        "quantity": 3,
    }
    assert remove_response["statusCode"] == 200
    assert json.loads(remove_response["body"]) == {
        "walletId": "wallet-1",
        "stockType": "bitcoin",
        "removed": True,
    }


def test_wallet_be_003_1_s2_unknown_wallet_is_mapped_to_not_found():
    # GIVEN the update/remove use case returns a WalletNotFound result
    not_found = WalletNotFound("wallet-x")
    update_use_case = RecordingUpdateUseCase(not_found)
    remove_use_case = RecordingRemoveUseCase(not_found)
    handler = StockApiHandler(update_use_case, remove_use_case)

    for event in (
        {
            "httpMethod": "PUT",
            "pathParameters": {
                "walletId": "wallet-x",
                "stockType": "bitcoin",
            },
            "body": json.dumps({"quantity": 3}),
        },
        {
            "httpMethod": "DELETE",
            "pathParameters": {
                "walletId": "wallet-x",
                "stockType": "bitcoin",
            },
        },
    ):
        # WHEN the handler maps the use case result to HTTP
        response = handler.handle(event)

        # THEN the client receives an HTTP 404 with the error code
        # wallet_not_found
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body == {
            "error": "wallet_not_found",
            "message": "Wallet not found",
        }
        # AND no wallet is created and the response contains no stack trace
        assert "Traceback" not in response["body"]


def _wire_stock_endpoint(repository):
    """Wire the real update/remove handler and use cases with a fake repository."""
    return StockApiHandler(
        UpdateStockQuantityUseCase(repository), RemoveStockUseCase(repository)
    )


def test_wallet_story_003_s1_change_the_quantity_of_a_stock():
    # GIVEN I have a wallet containing "bitcoin" with quantity 5
    repository = FakeWalletRepository({"wallet-1": Wallet([Stock(5, "bitcoin")])})
    handler = _wire_stock_endpoint(repository)
    event = {
        "httpMethod": "PUT",
        "pathParameters": {"walletId": "wallet-1", "stockType": "bitcoin"},
        "body": json.dumps({"quantity": 3}),
    }

    # WHEN I change the "bitcoin" quantity to 3
    response = handler.handle(event)

    # THEN the wallet contains a single "bitcoin" stock with quantity 3
    assert repository.saved["wallet-1"].stocks == [Stock(3, "bitcoin")]
    # AND the response confirms the updated stock
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {
        "walletId": "wallet-1",
        "stockType": "bitcoin",
        "quantity": 3,
    }


def test_wallet_story_003_s2_remove_a_stock():
    # GIVEN I have a wallet containing 2 "bitcoin" and 3 "petroleum"
    repository = FakeWalletRepository(
        {"wallet-1": Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])}
    )
    handler = _wire_stock_endpoint(repository)
    event = {
        "httpMethod": "DELETE",
        "pathParameters": {"walletId": "wallet-1", "stockType": "bitcoin"},
    }

    # WHEN I remove the "bitcoin" stock
    response = handler.handle(event)

    # THEN the wallet contains only "petroleum" with quantity 3
    assert repository.saved["wallet-1"].stocks == [Stock(3, "petroleum")]
    # AND the response confirms the removal
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {
        "walletId": "wallet-1",
        "stockType": "bitcoin",
        "removed": True,
    }


def test_wallet_story_003_s3_unknown_wallet_is_rejected():
    # GIVEN no wallet exists for the requested identifier
    repository = FakeWalletRepository({})
    handler = _wire_stock_endpoint(repository)

    for event in (
        {
            "httpMethod": "PUT",
            "pathParameters": {
                "walletId": "wallet-x",
                "stockType": "bitcoin",
            },
            "body": json.dumps({"quantity": 3}),
        },
        {
            "httpMethod": "DELETE",
            "pathParameters": {
                "walletId": "wallet-x",
                "stockType": "bitcoin",
            },
        },
    ):
        # WHEN I change or remove a stock in that wallet
        response = handler.handle(event)

        # THEN the response is a 404 with the error code wallet_not_found
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body == {
            "error": "wallet_not_found",
            "message": "Wallet not found",
        }
        # AND no wallet is created
        assert repository.saved == {}
        assert repository.wallets == {}
