"""Tests for VALUATION-STORY-001 and VALUATION-STORY-002."""

import ast
import json
import logging
from pathlib import Path

import pytest

from wallet.api_handler import WalletApiHandler
from wallet.domain import (
    RateProviderError,
    Stock,
    Wallet,
)
from wallet.use_cases import CalculateWalletValueUseCase, WalletNotFound
from wallet.valuation import ValuationResult, ValuationService


class FakeRateProvider:
    """Fake RateProvider: returns fixed rates, no network involved."""

    def __init__(self, rates):
        self._rates = rates

    def rate(self, stock_type, currency):
        return self._rates[(stock_type, currency)]


def test_valuation_be_001_3_s1_each_stock_is_converted_and_summed():
    # GIVEN a wallet with 2 bitcoin and 3 petroleum
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    # AND a fake rate provider: 100 USD per bitcoin, 2 USD per petroleum
    rates = FakeRateProvider({("bitcoin", "USD"): 100, ("petroleum", "USD"): 2})
    service = ValuationService(rates)

    # WHEN the wallet is valued in USD
    result = service.value(wallet, "USD")

    # THEN the total is 2 * 100 + 3 * 2 = 206, expressed in USD
    assert result.total == 206
    assert result.currency == "USD"


class FakeWalletRepository:
    """Fake WalletRepository: serves wallets by identifier and records loads."""

    def __init__(self, wallets):
        self._wallets = wallets
        self.loaded_ids = []

    def load(self, wallet_id):
        self.loaded_ids.append(wallet_id)
        return self._wallets.get(wallet_id)


class RecordingValuationService:
    """Wraps the real ValuationService to record calls made by the use case."""

    def __init__(self, rate_provider):
        self._delegate = ValuationService(rate_provider)
        self.calls = []

    def value(self, wallet, currency):
        self.calls.append((wallet, currency))
        return self._delegate.value(wallet, currency)


def test_valuation_be_001_2_s1_wallet_is_loaded_and_valued_in_requested_currency():
    # GIVEN a fake WalletRepository holds a wallet with 2 bitcoin and 3 petroleum
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    repository = FakeWalletRepository({"wallet-1": wallet})
    # AND a fake RateProvider returns 100 USD per bitcoin and 2 USD per petroleum
    rates = FakeRateProvider({("bitcoin", "USD"): 100, ("petroleum", "USD"): 2})
    valuation_service = RecordingValuationService(rates)
    use_case = CalculateWalletValueUseCase(repository, valuation_service)

    # WHEN the use case calculates the wallet value in USD
    result = use_case.calculate("wallet-1", "USD")

    # THEN the repository is asked to load the wallet by its identifier
    assert repository.loaded_ids == ["wallet-1"]
    # AND the Valuation Domain Service is asked to value the loaded wallet in USD
    assert valuation_service.calls == [(wallet, "USD")]
    # AND the result contains the total 206 and the currency USD
    assert result.total == 206
    assert result.currency == "USD"


def test_valuation_be_001_2_s3_no_valuation_is_attempted_for_a_missing_wallet():
    # GIVEN a fake WalletRepository holds no wallet with the requested identifier
    repository = FakeWalletRepository({})
    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    valuation_service = RecordingValuationService(rates)
    use_case = CalculateWalletValueUseCase(repository, valuation_service)

    # WHEN the use case calculates the wallet value in USD
    result = use_case.calculate("missing-wallet", "USD")

    # THEN a not-found use case result is returned for that identifier
    assert isinstance(result, WalletNotFound)
    assert result.wallet_id == "missing-wallet"
    # AND the Valuation Domain Service is not called
    assert valuation_service.calls == []


def test_valuation_be_001_2_s2_target_currency_is_passed_through_unchanged():
    # GIVEN a fake WalletRepository holds a wallet with 2 bitcoin and 3 petroleum
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    repository = FakeWalletRepository({"wallet-1": wallet})
    # AND a fake RateProvider returns 90 EUR per bitcoin and 2 EUR per petroleum
    rates = FakeRateProvider({("bitcoin", "EUR"): 90, ("petroleum", "EUR"): 2})
    valuation_service = RecordingValuationService(rates)
    use_case = CalculateWalletValueUseCase(repository, valuation_service)

    # WHEN the use case calculates the wallet value in EUR
    result = use_case.calculate("wallet-1", "EUR")

    # THEN the Valuation Domain Service is called with target currency EUR
    assert valuation_service.calls == [(wallet, "EUR")]
    # AND the result contains the total 186 and the currency EUR
    assert result.total == 186
    assert result.currency == "EUR"


class FakeCalculateWalletValueUseCase:
    """Fake use case: records calls and returns a fixed result."""

    def __init__(self, result):
        self._result = result
        self.calls = []

    def calculate(self, wallet_id, currency):
        self.calls.append((wallet_id, currency))
        return self._result


def test_valuation_be_001_1_s1_handler_calls_use_case_and_returns_total_and_currency():
    # GIVEN the Wallet API Handler receives a valuation request
    # with wallet identifier "wallet-1" and target currency "USD"
    use_case = FakeCalculateWalletValueUseCase(
        ValuationResult(total=206, currency="USD")
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the "calculate wallet value" use case is called
    # with the wallet identifier and target currency "USD"
    assert use_case.calls == [("wallet-1", "USD")]
    # AND the handler returns a success response
    # containing the total value and the currency "USD"
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body == {"total": 206, "currency": "USD"}


def test_valuation_be_001_1_s2_missing_currency_is_rejected_without_calling_use_case():
    # GIVEN the Wallet API Handler receives a valuation request
    # without a target currency
    use_case = FakeCalculateWalletValueUseCase(
        ValuationResult(total=206, currency="USD")
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": None,
    }

    # WHEN the handler processes the request
    response = handler.handle(event)

    # THEN the handler returns a 4xx validation error with a descriptive message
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


def test_valuation_be_001_1_s3_wallet_not_found_is_mapped_to_404_without_total():
    # GIVEN the "calculate wallet value" use case returns a not-found result
    # for the requested wallet identifier
    use_case = FakeCalculateWalletValueUseCase(WalletNotFound("missing-wallet"))
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "missing-wallet"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN the handler maps the use case result to HTTP
    response = handler.handle(event)

    # THEN the client receives an HTTP 404
    assert response["statusCode"] == 404
    # AND the body carries the agreed error shape
    body = json.loads(response["body"])
    assert body == {"error": "wallet_not_found", "message": "Wallet not found"}
    # AND no total valuation value is returned
    assert "total" not in body


class RecordingRateProvider:
    """Fake RateProvider: returns fixed rates and records every lookup."""

    def __init__(self, rates):
        self._rates = rates
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        return self._rates[(stock_type, currency)]


def test_valuation_be_001_3_s2_rates_are_requested_per_stock_type_not_per_unit():
    # GIVEN a wallet holds 2 "bitcoin" and 3 "petroleum"
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    # AND a fake RateProvider returns a rate for each requested stock type to USD
    bitcoin_to_usd = 100
    petroleum_to_usd = 2
    rates = RecordingRateProvider(
        {
            ("bitcoin", "USD"): bitcoin_to_usd,
            ("petroleum", "USD"): petroleum_to_usd,
        }
    )
    service = ValuationService(rates)

    # WHEN the Valuation Domain Service computes the total wallet value in USD
    result = service.value(wallet, "USD")

    # THEN exactly two rate lookups are made: bitcoin to USD and petroleum to USD
    assert rates.lookups == [("bitcoin", "USD"), ("petroleum", "USD")]
    # AND the total equals 2 * the bitcoin rate plus 3 * the petroleum rate
    assert result.total == 2 * bitcoin_to_usd + 3 * petroleum_to_usd


FORBIDDEN_DOMAIN_IMPORTS = {
    "boto3",
    "botocore",
    "requests",
    "urllib3",
    "httpx",
    "urllib",
    "http",
    "socket",
}


def _imported_module_roots(source_path):
    """Return the top-level module names imported by a Python source file."""

    tree = ast.parse(source_path.read_text())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


class RateLookupError(Exception):
    """Test-local failure raised by the fake provider."""


class RaisingRateProvider:
    """Fake RateProvider that fails a rate lookup with a given error."""

    def __init__(self, error):
        self._error = error

    def rate(self, stock_type, currency):
        raise self._error


def test_valuation_be_001_3_s3_domain_rules_run_without_aws_or_http_dependencies():
    # GIVEN the Valuation Domain Service is configured with a fake RateProvider
    # AND no AWS services and no external HTTP provider are available
    wallet = Wallet([Stock(2, "bitcoin")])
    service = ValuationService(FakeRateProvider({("bitcoin", "USD"): 100}))
    error = RateLookupError("rate unavailable")
    failing_service = ValuationService(RaisingRateProvider(error))

    # WHEN the valuation unit tests are run
    wallet_source = Path(__file__).parent.parent / "src" / "wallet"
    imported_roots = set().union(
        _imported_module_roots(wallet_source / "valuation.py"),
        _imported_module_roots(wallet_source / "domain.py"),
    )
    result = service.value(wallet, "USD")
    partial_result = None
    with pytest.raises(RateLookupError) as exc_info:
        partial_result = failing_service.value(wallet, "USD")

    # THEN the domain rules execute directly through the RateProvider port
    assert result.total == 200
    assert result.currency == "USD"
    # AND normal and failure cases are covered without network or cloud dependencies
    assert exc_info.value is error
    assert partial_result is None
    assert not isinstance(partial_result, ValuationResult)
    assert imported_roots.isdisjoint(FORBIDDEN_DOMAIN_IMPORTS)


def test_valuation_story_001_s1_end_to_end_request_returns_total_and_currency():
    # GIVEN a wallet with 2 "bitcoin" and 3 "petroleum"
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    repository = FakeWalletRepository({"wallet-1": wallet})
    # AND a fake rate provider supplying 100 USD per bitcoin and 2 USD per petroleum
    rates = FakeRateProvider({("bitcoin", "USD"): 100, ("petroleum", "USD"): 2})
    # AND the real handler, use case and domain service are wired together
    use_case = CalculateWalletValueUseCase(repository, ValuationService(rates))
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN the investor requests the value of the wallet in USD
    response = handler.handle(event)

    # THEN the response is a 200 success
    assert response["statusCode"] == 200
    assert response["headers"] == {"Content-Type": "application/json"}
    # AND the body contains a total of 206 USD
    assert json.loads(response["body"]) == {"total": 206, "currency": "USD"}


def test_valuation_story_001_s2_end_to_end_uses_chosen_currency_rates():
    # GIVEN the same wallet with 2 "bitcoin" and 3 "petroleum"
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    repository = FakeWalletRepository({"wallet-1": wallet})
    # AND a fake rate provider holding BOTH USD and EUR rates
    rates = FakeRateProvider(
        {
            ("bitcoin", "USD"): 100,
            ("petroleum", "USD"): 2,
            ("bitcoin", "EUR"): 90,
            ("petroleum", "EUR"): 2,
        }
    )
    # AND the real handler, use case and domain service are wired together
    use_case = CalculateWalletValueUseCase(repository, ValuationService(rates))
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "EUR"},
    }

    # WHEN the investor requests the value of the same wallet in EUR
    response = handler.handle(event)

    # THEN the response is a 200 success
    assert response["statusCode"] == 200
    assert response["headers"] == {"Content-Type": "application/json"}
    # AND the body contains the EUR total 186 (2 * 90 + 3 * 2), not the USD total 206
    assert json.loads(response["body"]) == {"total": 186, "currency": "EUR"}


class PartialFailureRateProvider:
    """Fake RateProvider: succeeds for some pairs, raises for others."""

    def __init__(self, rates, error):
        self._rates = rates
        self._error = error
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        if (stock_type, currency) in self._rates:
            return self._rates[(stock_type, currency)]
        raise self._error


def test_valuation_be_002_2_s1_a_failing_rate_aborts_the_whole_valuation():
    # GIVEN a wallet holds 2 "bitcoin" and 3 "petroleum"
    wallet = Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])
    # AND a fake RateProvider succeeds for bitcoin and raises
    # RateProviderError for petroleum
    rates = PartialFailureRateProvider(
        {("bitcoin", "USD"): 100}, RateProviderError("petroleum rate unavailable")
    )
    service = ValuationService(rates)

    # WHEN the Valuation Domain Service computes the wallet value in USD
    result = None
    with pytest.raises(RateProviderError) as exc_info:
        result = service.value(wallet, "USD")

    # THEN RateProviderError propagates to the caller
    assert exc_info.value is rates._error
    # AND no ValuationResult is created or returned
    assert result is None
    assert not isinstance(result, ValuationResult)


class SaveRecordingWalletRepository:
    """Fake WalletRepository: records every save, keeps wallets in memory."""

    def __init__(self, wallets):
        self.wallets = wallets
        self.saved = {}

    def load(self, wallet_id):
        return self.wallets.get(wallet_id)

    def save(self, wallet_id, wallet):
        self.saved[wallet_id] = wallet
        self.wallets[wallet_id] = wallet


def test_valuation_be_002_2_s2_the_wallet_is_not_modified_by_a_failed_valuation():
    # GIVEN a fake WalletRepository holds a wallet
    # with 2 "bitcoin" and 3 "petroleum"
    original_stocks = [Stock(2, "bitcoin"), Stock(3, "petroleum")]
    repository = SaveRecordingWalletRepository({"wallet-1": Wallet(original_stocks)})
    # AND a fake RateProvider raises RateProviderError
    error = RateProviderError("provider down")
    rates = RaisingRateProvider(error)
    use_case = CalculateWalletValueUseCase(repository, ValuationService(rates))

    # WHEN the "calculate wallet value" use case runs
    with pytest.raises(RateProviderError) as exc_info:
        use_case.calculate("wallet-1", "USD")

    # THEN the error propagates out of the use case
    assert exc_info.value is error
    # AND the repository is not asked to save anything
    assert repository.saved == {}
    # AND the wallet in the repository is unchanged
    assert repository.wallets["wallet-1"].stocks == original_stocks


class RaisingCalculateWalletValueUseCase:
    """Fake use case: raises a given error when called."""

    def __init__(self, error):
        self._error = error
        self.calls = []

    def calculate(self, wallet_id, currency):
        self.calls.append((wallet_id, currency))
        raise self._error


def test_valuation_be_002_1_s1_rate_provider_error_becomes_503_without_total():
    # GIVEN the "calculate wallet value" use case raises RateProviderError
    use_case = RaisingCalculateWalletValueUseCase(
        RateProviderError("provider 503: connection reset by peer")
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN the handler maps the failure to HTTP
    response = handler.handle(event)

    # THEN an HTTP 5xx error response with a valuation-unavailable
    # error code is returned
    assert response["statusCode"] == 503
    body = json.loads(response["body"])
    assert body["error"] == "valuation_unavailable"
    # AND the response body contains no total field
    assert "total" not in body
    # AND the response contains no stack trace, provider URL or provider payload
    assert "Traceback" not in response["body"]
    assert "connection reset" not in response["body"]
    assert "provider" not in response["body"]


def test_valuation_be_002_1_s2_provider_details_stay_out_of_the_client_response(
    caplog,
):
    # GIVEN the raised RateProviderError message contains
    # provider-specific diagnostic text
    diagnostic = "GET https://rates.example.com failed: upstream timeout after 3s"
    use_case = RaisingCalculateWalletValueUseCase(RateProviderError(diagnostic))
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN the handler builds the error response
    with caplog.at_level(logging.WARNING, logger="wallet.api_handler"):
        response = handler.handle(event)

    # THEN the client response contains only a generic
    # valuation-unavailable message
    body = json.loads(response["body"])
    assert body["error"] == "valuation_unavailable"
    assert body["message"] == "Valuation is currently unavailable"
    # AND diagnostic context is logged, not returned
    assert diagnostic in caplog.text
    assert "rates.example.com" not in response["body"]
    assert "timeout" not in response["body"]
    assert "Traceback" not in response["body"]


def test_valuation_story_002_s1_provider_failure_returns_valuation_unavailable():
    # GIVEN I have a wallet containing 2 stocks of type "bitcoin"
    repository = SaveRecordingWalletRepository(
        {"wallet-1": Wallet([Stock(2, "bitcoin")])}
    )
    # AND the external rate provider is unavailable: every lookup fails
    use_case = CalculateWalletValueUseCase(
        repository, ValuationService(RaisingRateProvider(RateProviderError("down")))
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN I request the value of my wallet in USD
    response = handler.handle(event)

    # THEN the response is an error indicating that valuation is unavailable
    assert response["statusCode"] == 503
    body = json.loads(response["body"])
    assert body["error"] == "valuation_unavailable"
    # AND the response contains no total valuation value
    assert "total" not in body
    assert "total" not in response["body"]


def test_valuation_story_002_s2_no_partial_total_is_computed_or_persisted():
    # GIVEN I have a wallet containing 2 "bitcoin" and 3 "petroleum"
    original_stocks = [Stock(2, "bitcoin"), Stock(3, "petroleum")]
    repository = SaveRecordingWalletRepository({"wallet-1": Wallet(original_stocks)})
    # AND the rate provider supplies the bitcoin rate but fails for petroleum
    use_case = CalculateWalletValueUseCase(
        repository,
        ValuationService(
            PartialFailureRateProvider(
                {("bitcoin", "USD"): 100},
                RateProviderError("no petroleum rate"),
            )
        ),
    )
    handler = WalletApiHandler(use_case)
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN I request the value of the wallet in USD
    response = handler.handle(event)

    # THEN no valuation result is produced for the wallet
    assert response["statusCode"] == 503
    body = json.loads(response["body"])
    assert "total" not in body
    # AND the stored wallet is unchanged
    assert repository.saved == {}
    assert repository.wallets["wallet-1"].stocks == original_stocks


class FakeHttpGet:
    """Fake HTTP client: returns canned (status, body) per URL, records calls."""

    def __init__(self, responses):
        self._responses = responses
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        return self._responses[url]


def test_valuation_be_003_1_s1_non_200_provider_response_for_a_pair_raises_error():
    # GIVEN the mocked provider returns a non-200 status
    # for the requested stock type/currency pair
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {"https://rates.example.com/rates?from=gold&to=USD": (404, "{}")}
    )
    provider = HttpRateProvider(http_get, "https://rates.example.com")

    # WHEN the adapter is asked for that rate
    # THEN RateProviderError is raised
    with pytest.raises(RateProviderError):
        provider.rate("gold", "USD")

    # AND no rate value is returned and no default rate is invented
    # (the lookup happened, the error propagated)
    assert http_get.urls == ["https://rates.example.com/rates?from=gold&to=USD"]


def test_valuation_be_003_1_s2_response_without_a_usable_rate_raises_error():
    # GIVEN the mocked provider returns 200 with a body that has
    # no rate field or a non-numeric rate
    from wallet.rate_provider import HttpRateProvider

    unusable_bodies = ["{}", '{"no_rate": 42}', '{"rate": "unavailable"}']
    for body in unusable_bodies:
        http_get = FakeHttpGet(
            {
                "https://rates.example.com/rates?from=gold&to=USD": (200, body),
            }
        )
        provider = HttpRateProvider(http_get, "https://rates.example.com")

        # WHEN the adapter processes the response
        # THEN RateProviderError is raised
        with pytest.raises(RateProviderError):
            provider.rate("gold", "USD")

    # AND no rate value is returned to the domain
    # (every lookup raised, nothing escaped the adapter)
    assert http_get.urls == [
        "https://rates.example.com/rates?from=gold&to=USD",
    ]


def test_valuation_be_003_2_s1_an_unconvertible_stock_type_aborts_the_valuation():
    # GIVEN a wallet holds 2 "bitcoin" and 1 "gold"
    wallet = Wallet([Stock(2, "bitcoin"), Stock(1, "gold")])
    # AND a fake RateProvider returns a bitcoin-to-USD rate and raises
    # RateProviderError for gold
    error = RateProviderError("no gold rate")
    rates = PartialFailureRateProvider({("bitcoin", "USD"): 100}, error)
    service = ValuationService(rates)

    # WHEN the Valuation Domain Service computes the wallet value in USD
    result = None
    with pytest.raises(RateProviderError) as exc_info:
        result = service.value(wallet, "USD")

    # THEN RateProviderError propagates to the caller
    assert exc_info.value is error
    # AND no partial total (bitcoin only) is produced or returned
    assert result is None
    assert not isinstance(result, ValuationResult)


class CurrencyRecordingRaisingRateProvider:
    """Fake RateProvider: records every (stock_type, currency) and always fails."""

    def __init__(self, error):
        self._error = error
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        raise self._error


def test_valuation_be_003_2_s2_no_alternative_currency_is_tried():
    # GIVEN a wallet holds 2 "bitcoin"
    wallet = Wallet([Stock(2, "bitcoin")])
    # AND a fake RateProvider raises RateProviderError for every
    # bitcoin-to-CHF request
    error = RateProviderError("no CHF rates")
    rates = CurrencyRecordingRaisingRateProvider(error)
    service = ValuationService(rates)

    # WHEN the wallet value is computed in CHF
    result = None
    with pytest.raises(RateProviderError) as exc_info:
        result = service.value(wallet, "CHF")

    # THEN the valuation fails with RateProviderError
    assert exc_info.value is error
    # AND the service does not request any rate for a different
    # target currency
    assert rates.lookups == [("bitcoin", "CHF")]
    # AND no ValuationResult is returned
    assert result is None
    assert not isinstance(result, ValuationResult)


def _wire_valuation_endpoint(repository, rate_provider):
    """Wire the real handler, use case and domain service with fakes."""
    from wallet.rate_provider import HttpRateProvider  # noqa: F401

    use_case = CalculateWalletValueUseCase(repository, ValuationService(rate_provider))
    return WalletApiHandler(use_case)


def test_valuation_story_003_s1_unsupported_stock_type_produces_an_explicit_error():
    # GIVEN I have a wallet containing a stock of type "gold"
    # AND no exchange rate exists for "gold" to USD (the provider answers 404)
    repository = SaveRecordingWalletRepository({"wallet-1": Wallet([Stock(1, "gold")])})
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {"https://rates.example.com/rates?from=gold&to=USD": (404, "{}")}
    )
    handler = _wire_valuation_endpoint(
        repository, HttpRateProvider(http_get, "https://rates.example.com")
    )
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "USD"},
    }

    # WHEN I request the value of my wallet in USD
    response = handler.handle(event)

    # THEN the response is an error indicating that valuation is unavailable
    assert response["statusCode"] == 503
    body = json.loads(response["body"])
    assert body["error"] == "valuation_unavailable"
    # AND no rate is invented or substituted and no total value is returned
    assert "total" not in body
    assert http_get.urls == ["https://rates.example.com/rates?from=gold&to=USD"]


def test_valuation_story_003_s2_unsupported_currency_produces_explicit_error():
    # GIVEN I have a wallet containing 2 "bitcoin"
    # AND no rates to "CHF" exist for any stock type (the provider answers 404)
    repository = SaveRecordingWalletRepository(
        {"wallet-1": Wallet([Stock(2, "bitcoin")])}
    )
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {"https://rates.example.com/rates?from=bitcoin&to=CHF": (404, "{}")}
    )
    handler = _wire_valuation_endpoint(
        repository, HttpRateProvider(http_get, "https://rates.example.com")
    )
    event = {
        "pathParameters": {"walletId": "wallet-1"},
        "queryStringParameters": {"currency": "CHF"},
    }

    # WHEN I request the value of my wallet in CHF
    response = handler.handle(event)

    # THEN the response is an error indicating that valuation is unavailable
    assert response["statusCode"] == 503
    body = json.loads(response["body"])
    assert body["error"] == "valuation_unavailable"
    # AND the total is not computed in a different currency as a fallback
    assert "total" not in body
    assert http_get.urls == ["https://rates.example.com/rates?from=bitcoin&to=CHF"]
    assert "USD" not in json.dumps([u for u in http_get.urls])
