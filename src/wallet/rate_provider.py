"""Exchange Rate Provider Adapter: drives the external rate provider."""

import json

from wallet.domain import RateProviderError


class HttpRateProvider:
    """RateProvider port implementation over the external HTTPS/REST provider.

    http_get is an injected callable http_get(url) -> (status_code, body_text),
    so this adapter imports no HTTP library itself.
    """

    def __init__(self, http_get, base_url):
        self._http_get = http_get
        self._base_url = base_url

    def rate(self, stock_type, currency):
        url = f"{self._base_url}/rates?from={stock_type}&to={currency}"
        status_code, body = self._call_provider(url)
        if status_code != 200:
            raise RateProviderError(f"Rate provider returned status {status_code}")
        payload = self._parse_body(body)
        return self._extract_rate(payload)

    def _call_provider(self, url):
        try:
            return self._http_get(url)
        except RateProviderError:
            raise
        except Exception as error:
            raise RateProviderError("Rate provider call failed") from error

    @staticmethod
    def _parse_body(body):
        try:
            payload = json.loads(body)
        except (TypeError, json.JSONDecodeError) as error:
            raise RateProviderError("Rate provider returned invalid JSON") from error
        if not isinstance(payload, dict):
            raise RateProviderError("Rate provider returned invalid JSON")
        return payload

    @staticmethod
    def _extract_rate(payload):
        if "rate" not in payload:
            raise RateProviderError("Rate provider response is missing a rate")
        try:
            return float(payload["rate"])
        except (TypeError, ValueError) as error:
            raise RateProviderError("Rate provider rate is not a number") from error


class CachingRateProvider:
    """RateProvider port decorator that caches rates per stock type/currency."""

    def __init__(self, provider, ttl_seconds, clock):
        self._provider = provider
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries = {}

    def rate(self, stock_type, currency):
        key = (stock_type, currency)
        cached = self._entries.get(key)
        if cached is not None:
            fetched_at, value = cached
            if self._clock() - fetched_at < self._ttl_seconds:
                return value
        value = self._provider.rate(stock_type, currency)
        self._entries[key] = (self._clock(), value)
        return value
