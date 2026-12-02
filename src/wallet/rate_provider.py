"""Exchange Rate Provider Adapter: drives the external rate provider."""

import json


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
        status_code, body = self._http_get(url)
        payload = json.loads(body)
        return float(payload["rate"])
