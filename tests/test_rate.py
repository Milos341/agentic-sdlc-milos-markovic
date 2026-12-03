"""Tests for RATE stories: rates through the RateProvider port and adapter."""

import ast
from pathlib import Path

import pytest

from wallet.domain import Stock, Wallet
from wallet.valuation import ValuationService


class FakeRateProvider:
    """In-memory fake RateProvider: returns fixed rates, records lookups."""

    def __init__(self, rates):
        self._rates = rates
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        return self._rates[(stock_type, currency)]


class RateLookupError(Exception):
    """Test-local failure raised by the fake provider."""


class RaisingRateProvider:
    """Fake RateProvider that fails a rate lookup."""

    def rate(self, stock_type, currency):
        raise RateLookupError("rate unavailable")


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


def test_rate_be_001_1_s1_a_rate_is_requested_through_the_domain_port():
    # GIVEN the Valuation Domain Service is configured with a fake RateProvider
    # that returns 100 for bitcoin to USD
    # AND a wallet holds 2 stocks of type "bitcoin"
    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    service = ValuationService(rates)
    wallet = Wallet([Stock(2, "bitcoin")])

    # WHEN the domain service computes the wallet value in USD
    result = service.value(wallet, "USD")

    # THEN the fake RateProvider is asked for the bitcoin-to-USD rate
    assert rates.lookups == [("bitcoin", "USD")]
    # AND the returned total is 200 USD using that rate
    assert result.total == 200
    assert result.currency == "USD"


def test_rate_be_001_1_s2_domain_tests_need_no_provider_technology():
    # GIVEN the Valuation Domain Service is configured with an in-memory
    # fake RateProvider and no AWS services and no external HTTP provider
    # are available
    wallet = Wallet([Stock(2, "bitcoin")])
    service = ValuationService(FakeRateProvider({("bitcoin", "USD"): 100}))
    failing_service = ValuationService(RaisingRateProvider())
    wallet_source = Path(__file__).parent.parent / "src" / "wallet"

    # WHEN the valuation unit tests are run
    result = service.value(wallet, "USD")
    partial_result = None
    with pytest.raises(RateLookupError) as exc_info:
        partial_result = failing_service.value(wallet, "USD")

    # THEN the domain code executes through the RateProvider port alone,
    # with no provider-specific HTTP payload types
    assert result.total == 200
    assert result.currency == "USD"
    assert exc_info.value.args == ("rate unavailable",)
    assert partial_result is None
    imported_roots = set().union(
        _imported_module_roots(wallet_source / "valuation.py"),
        _imported_module_roots(wallet_source / "domain.py"),
    )
    assert imported_roots.isdisjoint(FORBIDDEN_DOMAIN_IMPORTS)


class FakeHttpGet:
    """Fake HTTP client: returns canned (status, body) per URL, records calls."""

    def __init__(self, responses):
        self._responses = responses
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        return self._responses[url]


def test_rate_be_001_2_s1_provider_response_is_normalized_into_a_domain_rate():
    # GIVEN the adapter is configured with a provider endpoint and its
    # HTTP client is mocked to answer the bitcoin-to-USD rate
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {"https://rates.example.com/rates?from=bitcoin&to=USD": (200, '{"rate": 100}')}
    )
    provider = HttpRateProvider(http_get, "https://rates.example.com")

    # WHEN the domain asks the adapter for the bitcoin-to-USD rate
    rate = provider.rate("bitcoin", "USD")

    # THEN the adapter sends an HTTPS/REST request to the configured
    # provider for that stock type/currency pair
    assert http_get.urls == ["https://rates.example.com/rates?from=bitcoin&to=USD"]
    # AND the provider response is normalized into a domain-friendly rate
    # AND the normalized rate is returned through the RateProvider port
    assert rate == 100.0
    assert isinstance(rate, float)


def test_rate_be_001_2_s2_provider_specific_details_stay_at_the_adapter_boundary():
    # GIVEN the mocked provider response uses the provider's own field names
    # and format, with extra provider-specific fields around the rate
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {
            "https://rates.example.com/rates?from=bitcoin&to=USD": (
                200,
                '{"rate": 100, "provider": "RateCorp", "pair": "bitcoin/USD"}',
            )
        }
    )
    provider = HttpRateProvider(http_get, "https://rates.example.com")

    # WHEN the adapter translates the response
    rate = provider.rate("bitcoin", "USD")

    # THEN the rate delivered to the domain contains no provider-specific
    # field names or payload structures
    assert isinstance(rate, float)
    assert rate == 100.0
    # AND the RateProvider port contract is unchanged: a plain rate value
    # returned for (stock_type, currency)
    assert provider.rate("bitcoin", "USD") == 100.0
    assert http_get.urls == [
        "https://rates.example.com/rates?from=bitcoin&to=USD",
        "https://rates.example.com/rates?from=bitcoin&to=USD",
    ]


def test_rate_be_001_3_s1_malformed_provider_response_is_rejected():
    # GIVEN the mocked provider returns a response with a missing
    # or unparseable rate value
    from wallet.domain import RateProviderError
    from wallet.rate_provider import HttpRateProvider

    malformed_bodies = [
        "not json at all",
        '{"no_rate_field": 42}',
        '{"rate": "not-a-number"}',
    ]
    for body in malformed_bodies:
        http_get = FakeHttpGet(
            {"https://rates.example.com/rates?from=bitcoin&to=USD": (200, body)}
        )
        provider = HttpRateProvider(http_get, "https://rates.example.com")

        # WHEN the adapter processes the response
        # THEN an explicit rate-provider error is raised
        with pytest.raises(RateProviderError):
            provider.rate("bitcoin", "USD")

    # AND no default, estimated or invented rate is substituted
    # (the error propagates to the caller, no rate value escapes)


class ExplodingHttpGet:
    """Fake http_get that fails like a network error."""

    def __init__(self):
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        raise ConnectionError("provider unreachable")


def test_rate_be_001_3_s2_provider_error_signal_is_mapped_explicitly():
    # GIVEN the mocked provider returns an error response
    # for the requested stock type/currency pair
    from wallet.domain import RateProviderError
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {
            "https://rates.example.com/rates?from=bitcoin&to=USD": (
                500,
                '{"error": "rate unavailable"}',
            )
        }
    )
    provider = HttpRateProvider(http_get, "https://rates.example.com")

    # WHEN the adapter processes the response
    # THEN an application/domain-relevant rate-provider error is raised
    with pytest.raises(RateProviderError):
        provider.rate("bitcoin", "USD")

    # AND the same mapping applies when the provider call itself fails
    exploding = ExplodingHttpGet()
    failing_provider = HttpRateProvider(exploding, "https://rates.example.com")
    with pytest.raises(RateProviderError):
        failing_provider.rate("bitcoin", "USD")
    # AND no normalized exchange rate is returned to the domain
    # (the lookups happened, the errors propagated, nothing else)
    assert exploding.urls == ["https://rates.example.com/rates?from=bitcoin&to=USD"]


def test_rate_story_001_s1_valuation_uses_a_rate_from_the_external_provider():
    # GIVEN I have a wallet containing 2 stocks of type "bitcoin"
    # AND the configured external rate provider supplies a
    # bitcoin-to-USD rate of 100
    from wallet.rate_provider import HttpRateProvider
    from wallet.use_cases import CalculateWalletValueUseCase
    from wallet.valuation import ValuationService

    class Repository:
        def __init__(self, wallet):
            self._wallet = wallet

        def load(self, wallet_id):
            return self._wallet

    http_get = FakeHttpGet(
        {"https://rates.example.com/rates?from=bitcoin&to=USD": (200, '{"rate": 100}')}
    )
    rate_provider = HttpRateProvider(http_get, "https://rates.example.com")
    use_case = CalculateWalletValueUseCase(
        Repository(Wallet([Stock(2, "bitcoin")])), ValuationService(rate_provider)
    )

    # WHEN I request the value of my wallet in USD
    result = use_case.calculate("wallet-1", "USD")

    # THEN the system requests the bitcoin-to-USD rate from the external
    # provider over HTTPS/REST
    assert http_get.urls == ["https://rates.example.com/rates?from=bitcoin&to=USD"]
    # AND the response contains a total of 200 USD, computed with the
    # rate supplied by the provider
    assert result.total == 200
    assert result.currency == "USD"


def test_rate_story_001_s2_valuation_logic_works_against_a_fake_rate_provider():
    # GIVEN the valuation logic is wired to a fake RateProvider that supplies
    # a bitcoin-to-USD rate of 100, and I have a wallet with 2 "bitcoin"
    from wallet.use_cases import CalculateWalletValueUseCase
    from wallet.valuation import ValuationService

    class Repository:
        def __init__(self, wallet):
            self._wallet = wallet

        def load(self, wallet_id):
            return self._wallet

    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    http_get = FakeHttpGet({})  # the external provider is never wired in
    use_case = CalculateWalletValueUseCase(
        Repository(Wallet([Stock(2, "bitcoin")])), ValuationService(rates)
    )

    # WHEN I request the value of my wallet in USD
    result = use_case.calculate("wallet-1", "USD")

    # THEN the total of 200 USD is computed from the fake provider's rate
    assert result.total == 200
    assert result.currency == "USD"
    # AND the fake provider was asked for the bitcoin-to-USD rate
    assert rates.lookups == [("bitcoin", "USD")]
    # AND no call is made to the external provider, because the domain
    # sees only the RateProvider port
    assert http_get.urls == []


class AnyPortRateProvider:
    """Minimal port implementation: only rate(stock_type, currency)."""

    def __init__(self, rates):
        self._rates = rates
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        return self._rates[(stock_type, currency)]


def test_rate_be_002_1_s1_the_domain_service_calls_only_the_port_interface():
    # GIVEN the Valuation Domain Service is configured with any object
    # exposing rate(stock_type, currency)
    rates = AnyPortRateProvider({("bitcoin", "USD"): 120})
    service = ValuationService(rates)
    wallet = Wallet([Stock(2, "bitcoin")])

    # WHEN the domain service values a wallet
    result = service.value(wallet, "USD")

    # THEN rates are obtained exclusively through that interface
    assert rates.lookups == [("bitcoin", "USD")]
    assert result.total == 240
    # AND no provider-specific HTTP types, field names or URLs appear
    # in the domain service
    domain_source = (
        Path(__file__).parent.parent / "src" / "wallet" / "valuation.py"
    ).read_text()
    for marker in ("http", "url", "boto3", "requests", "example.com", "payload"):
        assert marker not in domain_source.lower()


def test_rate_be_002_1_s2_adapter_dependencies_are_injected_not_embedded():
    # GIVEN HttpRateProvider receives its HTTP callable and base URL
    # through the constructor
    from wallet.rate_provider import HttpRateProvider

    first_get = FakeHttpGet(
        {"https://old.example.com/rates?from=bitcoin&to=USD": (200, '{"rate": 100}')}
    )
    second_get = FakeHttpGet(
        {"https://new.example.com/v2/rates?from=bitcoin&to=USD": (200, '{"rate": 90}')}
    )

    # WHEN the adapter is constructed with a different HTTP client
    # and endpoint
    first = HttpRateProvider(first_get, "https://old.example.com")
    second = HttpRateProvider(second_get, "https://new.example.com/v2")
    rates = [first.rate("bitcoin", "USD"), second.rate("bitcoin", "USD")]

    # THEN the adapter's behavior changes without any change to the
    # domain service
    assert rates == [100.0, 90.0]
    assert first_get.urls == ["https://old.example.com/rates?from=bitcoin&to=USD"]
    assert second_get.urls == ["https://new.example.com/v2/rates?from=bitcoin&to=USD"]
    # AND no provider URL or credential is hard-coded in domain logic
    domain_source = (
        Path(__file__).parent.parent / "src" / "wallet" / "valuation.py"
    ).read_text()
    for marker in ("http", "url", "example.com"):
        assert marker not in domain_source.lower()
    # AND the domain service still values a wallet with either adapter
    assert (
        ValuationService(first).value(Wallet([Stock(2, "bitcoin")]), "USD").total == 200
    )
    assert (
        ValuationService(second).value(Wallet([Stock(2, "bitcoin")]), "USD").total
        == 180
    )


class RecordingRateProviderProxy:
    """Wraps any RateProvider and records every rate value it returns."""

    def __init__(self, provider):
        self._provider = provider
        self.returned_rates = []

    def rate(self, stock_type, currency):
        value = self._provider.rate(stock_type, currency)
        self.returned_rates.append(value)
        return value


def test_rate_be_002_2_s1_provider_payload_does_not_cross_the_port():
    # GIVEN the mocked provider returns a JSON payload with the
    # provider's own field names around the rate
    from wallet.rate_provider import HttpRateProvider

    http_get = FakeHttpGet(
        {
            "https://rates.example.com/rates?from=bitcoin&to=USD": (
                200,
                '{"rate": 100, "vendor": "RateCorp", "pair": "bitcoin/USD"}',
            )
        }
    )
    adapter = HttpRateProvider(http_get, "https://rates.example.com")
    recorded = RecordingRateProviderProxy(adapter)
    service = ValuationService(recorded)

    # WHEN the adapter is asked for a rate and the domain values a wallet
    result = service.value(Wallet([Stock(2, "bitcoin")]), "USD")

    # THEN the value delivered to the domain is a plain numeric rate
    assert recorded.returned_rates == [100.0]
    assert isinstance(recorded.returned_rates[0], float)
    assert result.total == 200
    # AND the domain receives no provider field names or payload structure
    assert not hasattr(result, "vendor")
    assert "pair" not in str(recorded.returned_rates[0])


class SecondProviderAdapter:
    """A replacement provider adapter behind the same port."""

    def __init__(self, rates):
        self._rates = rates
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        return self._rates[(stock_type, currency)]


def test_rate_be_002_2_s2_replacing_the_adapter_requires_no_domain_change():
    # GIVEN a second provider adapter implementing the same
    # rate(stock_type, currency) interface exists
    # AND the domain service is wired to the first (fake) provider
    first_adapter = FakeRateProvider({("bitcoin", "USD"): 100})
    first_service = ValuationService(first_adapter)
    # AND the wallet is the same in both cases
    wallet = Wallet([Stock(2, "bitcoin")])
    first_total = first_service.value(wallet, "USD").total

    # WHEN the application is rewired from the first adapter to the second
    second_adapter = SecondProviderAdapter({("bitcoin", "USD"): 120})
    second_service = ValuationService(second_adapter)
    second_result = second_service.value(wallet, "USD")

    # THEN the Valuation Domain Service is not modified: it is the same
    # unmodified class, and valuations return totals computed from
    # the new provider's rates
    assert first_total == 200
    assert second_result.total == 240
    assert second_result.currency == "USD"
    assert second_adapter.lookups == [("bitcoin", "USD")]
    # AND the domain module contains no reference to either provider
    domain_source = (
        Path(__file__).parent.parent / "src" / "wallet" / "valuation.py"
    ).read_text()
    for marker in ("http", "url", "FakeRateProvider", "SecondProviderAdapter"):
        assert marker not in domain_source


class NewExternalProviderAdapter:
    """The replacement provider, wired through the same port."""

    def __init__(self, rates):
        self._rates = rates
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        return self._rates[(stock_type, currency)]


def test_rate_story_002_s1_a_new_provider_is_wired_through_the_same_port():
    # GIVEN the valuation logic runs against a provider adapter that
    # implements rate(stock_type, currency)
    # AND a new external rate provider must be used instead
    from wallet.use_cases import CalculateWalletValueUseCase

    class Repository:
        def __init__(self, wallet):
            self._wallet = wallet

        def load(self, wallet_id):
            return self._wallet

    wallet = Wallet([Stock(2, "bitcoin")])
    repository = Repository(wallet)

    old_adapter = FakeRateProvider({("bitcoin", "USD"): 100})
    old_use_case = CalculateWalletValueUseCase(
        repository, ValuationService(old_adapter)
    )
    new_adapter = NewExternalProviderAdapter({("bitcoin", "USD"): 150})

    # WHEN the new provider's adapter is implemented and wired
    # through construction (no configuration framework)
    new_use_case = CalculateWalletValueUseCase(
        repository, ValuationService(new_adapter)
    )
    result = new_use_case.calculate("wallet-1", "USD")

    # THEN valuations return totals computed from the new provider's rates
    assert old_use_case.calculate("wallet-1", "USD").total == 200
    assert result.total == 300
    assert result.currency == "USD"
    assert new_adapter.lookups == [("bitcoin", "USD")]
    # AND no valuation rule or domain code is modified: the same
    # ValuationService class values both adapters
    assert type(old_use_case._valuation_service) is type(
        new_use_case._valuation_service
    )


def test_rate_story_002_s2_tests_run_against_a_fake_provider():
    # GIVEN the valuation tests are wired to a fake RateProvider
    from wallet.use_cases import CalculateWalletValueUseCase

    class Repository:
        def __init__(self, wallet):
            self._wallet = wallet

        def load(self, wallet_id):
            return self._wallet

    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    http_get = FakeHttpGet({})  # the external provider is never wired in
    use_case = CalculateWalletValueUseCase(
        Repository(Wallet([Stock(2, "bitcoin")])), ValuationService(rates)
    )

    # WHEN the test suite runs (this test executes the valuation logic)
    result = use_case.calculate("wallet-1", "USD")

    # THEN all valuation passes without any call to an external provider
    assert result.total == 200
    assert result.currency == "USD"
    assert rates.lookups == [("bitcoin", "USD")]
    assert http_get.urls == []
    # AND the domain sees only the RateProvider port in both cases
    domain_source = (
        Path(__file__).parent.parent / "src" / "wallet" / "valuation.py"
    ).read_text()
    for marker in ("http", "url", "requests", "boto3"):
        assert marker not in domain_source.lower()


class FakeClock:
    """In-memory clock: returns a controlled number of seconds."""

    def __init__(self, now=0):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_rate_be_003_1_s1_a_cache_hit_avoids_the_underlying_provider():
    # GIVEN a caching RateProvider wraps a fake underlying provider
    # AND a bitcoin-to-USD rate was already fetched
    from wallet.rate_provider import CachingRateProvider

    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    clock = FakeClock()
    caching_provider = CachingRateProvider(rates, ttl_seconds=30, clock=clock)
    first_rate = caching_provider.rate("bitcoin", "USD")

    # WHEN the same bitcoin-to-USD rate is requested again within the
    # cache lifetime
    clock.advance(10)
    second_rate = caching_provider.rate("bitcoin", "USD")

    # THEN the underlying provider is not called
    assert rates.lookups == [("bitcoin", "USD")]
    # AND the cached rate is returned through the RateProvider port
    assert first_rate == 100.0
    assert second_rate == 100.0


def test_rate_be_003_1_s2_cache_expiry_triggers_a_fresh_call():
    # GIVEN a bitcoin-to-USD rate was cached
    from wallet.rate_provider import CachingRateProvider

    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    clock = FakeClock()
    caching_provider = CachingRateProvider(rates, ttl_seconds=30, clock=clock)
    service = ValuationService(caching_provider)
    wallet = Wallet([Stock(2, "bitcoin")])
    first_result = service.value(wallet, "USD")

    # AND the entry is expired
    rates._rates[("bitcoin", "USD")] = 150
    clock.advance(31)

    # WHEN the rate is requested again
    second_result = service.value(wallet, "USD")

    # THEN the underlying provider is called once
    assert rates.lookups == [("bitcoin", "USD"), ("bitcoin", "USD")]
    # AND the newly returned rate is passed to the domain
    assert first_result.total == 200
    assert second_result.total == 300
    # AND the cache entry is refreshed
    third_result = service.value(wallet, "USD")
    assert third_result.total == 300
    assert rates.lookups == [("bitcoin", "USD"), ("bitcoin", "USD")]


def test_rate_be_003_1_s3_a_failing_fetch_is_not_masked_by_the_cache():
    # GIVEN no cached rate exists for the requested pair
    # AND the underlying provider raises RateProviderError
    from wallet.domain import RateProviderError
    from wallet.rate_provider import CachingRateProvider

    class FlakyRateProvider:
        def __init__(self):
            self.fail = True
            self.lookups = []

        def rate(self, stock_type, currency):
            self.lookups.append((stock_type, currency))
            if self.fail:
                raise RateProviderError("rate provider unavailable")
            return 100.0

    flaky = FlakyRateProvider()
    clock = FakeClock()
    caching_provider = CachingRateProvider(flaky, ttl_seconds=30, clock=clock)

    # WHEN the caching provider is asked for the rate
    with pytest.raises(RateProviderError):
        caching_provider.rate("bitcoin", "USD")

    # THEN RateProviderError propagates to the caller
    assert flaky.lookups == [("bitcoin", "USD")]
    # AND no rate from a previous, expired entry is served as a fresh rate
    flaky.fail = False
    assert caching_provider.rate("bitcoin", "USD") == 100.0
    clock.advance(31)
    flaky.fail = True
    with pytest.raises(RateProviderError):
        caching_provider.rate("bitcoin", "USD")
    with pytest.raises(RateProviderError):
        caching_provider.rate("bitcoin", "USD")
    assert flaky.lookups == [("bitcoin", "USD")] * 4


def test_rate_story_003_s1_repeated_valuations_reuse_cached_rates():
    # GIVEN I request the value of a wallet containing 2 "bitcoin" and
    # 3 "petroleum" in USD, and the provider supplies both rates
    from wallet.rate_provider import CachingRateProvider
    from wallet.use_cases import CalculateWalletValueUseCase

    class Repository:
        def __init__(self, wallet):
            self._wallet = wallet

        def load(self, wallet_id):
            return self._wallet

    rates = FakeRateProvider({("bitcoin", "USD"): 100, ("petroleum", "USD"): 10})
    clock = FakeClock()
    caching_provider = CachingRateProvider(rates, ttl_seconds=30, clock=clock)
    use_case = CalculateWalletValueUseCase(
        Repository(Wallet([Stock(2, "bitcoin"), Stock(3, "petroleum")])),
        ValuationService(caching_provider),
    )
    first_result = use_case.calculate("wallet-1", "USD")
    lookups_after_first_request = list(rates.lookups)

    # WHEN I request the same valuation again within the cache lifetime
    clock.advance(10)
    second_result = use_case.calculate("wallet-1", "USD")

    # THEN the provider is not called again for either stock type
    assert lookups_after_first_request == [
        ("bitcoin", "USD"),
        ("petroleum", "USD"),
    ]
    assert rates.lookups == lookups_after_first_request
    # AND the total equals the previous total
    assert first_result.total == 230
    assert second_result.total == first_result.total


def test_rate_story_003_s2_cached_rates_expire():
    # GIVEN a bitcoin-to-USD rate was cached
    from wallet.rate_provider import CachingRateProvider
    from wallet.use_cases import CalculateWalletValueUseCase

    class Repository:
        def __init__(self, wallet):
            self._wallet = wallet

        def load(self, wallet_id):
            return self._wallet

    rates = FakeRateProvider({("bitcoin", "USD"): 100})
    clock = FakeClock()
    caching_provider = CachingRateProvider(rates, ttl_seconds=30, clock=clock)
    use_case = CalculateWalletValueUseCase(
        Repository(Wallet([Stock(2, "bitcoin")])),
        ValuationService(caching_provider),
    )
    first_result = use_case.calculate("wallet-1", "USD")

    # AND the cache lifetime has elapsed
    rates._rates[("bitcoin", "USD")] = 150
    clock.advance(30)

    # WHEN the rate is requested again
    second_result = use_case.calculate("wallet-1", "USD")

    # THEN the provider is called again
    assert rates.lookups == [("bitcoin", "USD"), ("bitcoin", "USD")]
    # AND the fresh rate is used
    assert first_result.total == 200
    assert second_result.total == 300
