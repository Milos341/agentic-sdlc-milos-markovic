"""Tests for RATE-STORY-001: rates through the RateProvider port and adapter."""


class FakeRateProvider:
    """In-memory fake RateProvider: returns fixed rates, records lookups."""

    def __init__(self, rates):
        self._rates = rates
        self.lookups = []

    def rate(self, stock_type, currency):
        self.lookups.append((stock_type, currency))
        return self._rates[(stock_type, currency)]


def test_rate_be_001_1_s1_a_rate_is_requested_through_the_domain_port():
    # GIVEN the Valuation Domain Service is configured with a fake RateProvider
    # that returns 100 for bitcoin to USD
    # AND a wallet holds 2 stocks of type "bitcoin"
    from wallet.domain import Stock, Wallet
    from wallet.valuation import ValuationService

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
