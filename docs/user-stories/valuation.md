# VALUATION Domain: Story Bundles

## VALUATION-STORY-001: See the total wallet value in a chosen currency

**AS A** investor
**I WANT** to request the total value of my wallet in a currency I choose
**SO THAT** I can understand what my holdings are worth in that currency

**Priority:** Core (Pareto 20%)

**Architecture references:**
- Chapter 1, FR-2 (Value wallet in a chosen currency), FR-4 (Expose API access) and Quality Goal 1 (Correctness)
- Chapter 5, section 5.2 (Wallet Application Service, Valuation Domain Service, RateProvider port) and section 5.1 (Wallet HTTP API, Wallet Function)
- Chapter 6, section 6.1 (Calculate Wallet Value in a Chosen Currency; runtime steps 1-10) and `diagrams/sequence-wallet-valuation.puml`
- Chapter 8, section 8.1 (Quantity, Currency, Exchange rate, Valuation) and section 8.3 (validation at the API boundary)
- Chapter 10, QS-1 (accurate valuation calculation) and ADR-002 (domain isolation behind ports)

### VALUATION-STORY-001-S1: Correct total from quantities and exchange rates

**GIVEN**
* I have a wallet containing 2 stocks of type "bitcoin" and 3 stocks of type "petroleum"
* A fake rate provider supplies 100 USD per bitcoin and 2 USD per petroleum

**WHEN**
* I request the value of my wallet in USD

**THEN**
* The response contains a total value of 206 USD (2 × 100 + 3 × 2)
* The response states that the currency of the total is USD

### VALUATION-STORY-001-S2: The investor's chosen currency is used

**GIVEN**
* I have a wallet containing 2 stocks of type "bitcoin" and 3 stocks of type "petroleum"
* Rates are available for both USD and EUR

**WHEN**
* I request the value of the same wallet in EUR instead of USD

**THEN**
* The total is computed from the rates to EUR, not the rates to USD
* The response contains a total expressed in EUR and states that the currency is EUR

### VALUATION-STORY-001-S3: Kata demo prints the wallet value

**GIVEN**
* The demo wires the real handlers, use cases, an in-memory repository and `HttpRateProvider` with a built-in fake `http_get` supplying bitcoin 100 and petroleum 2 USD

**WHEN**
* The demo runs

**THEN**
* It adds 2 bitcoin and 3 petroleum through `AddStockApiHandler`
* It prints the valuation response with total 206 and currency USD

> **Open question:** What numeric type and rounding rule must be used for the total (for example decimal precision or per-currency rounding)? The architecture leaves this open (TD-6, QS-1).
>
> **Open question:** How is a stock type that equals the target currency (for example "dollars" valued in USD) treated — as an identity conversion or as a rate lookup? The architecture does not decide this (Chapter 8, sections 8.1 and 8.4).
>
> **Open question:** What is the result of valuing an empty wallet (a zero total or an error)? The architecture does not decide this.

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API; the investor requests a valuation over HTTPS/JSON (Chapter 3, section 3.2, I-1).

---

### Backend sub-stories

#### VALUATION-BE-001.1: HTTP endpoint to request a wallet valuation

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 5, section 5.2 (Wallet API Handler); Chapter 6, section 6.1 (runtime steps 1-3 and 10); Chapter 8, section 8.3 (validation, not-found mapping); QS-7
**Note:** Route and request/response schema are defined in the API contract (TD-3).

##### VALUATION-BE-001.1-S1: Valid valuation request

**GIVEN**
* The Wallet API Handler receives a valuation request with a wallet identifier and target currency "USD"

**WHEN**
* The handler processes the request

**THEN**
* The "calculate wallet value" use case is called with the wallet identifier and target currency "USD"
* The handler returns a success response containing the total value and the currency "USD"

##### VALUATION-BE-001.1-S2: Missing target currency is rejected

**GIVEN**
* The Wallet API Handler receives a valuation request without a target currency

**WHEN**
* The handler processes the request

**THEN**
* The handler returns a 4xx validation error with a descriptive message
* The "calculate wallet value" use case is not called
* The error response contains no stack trace or internal details

##### VALUATION-BE-001.1-S3: Unknown wallet is mapped to not found

**GIVEN**
* The "calculate wallet value" use case returns a not-found result for the requested wallet identifier

**WHEN**
* The handler maps the use case result to HTTP

**THEN**
* The client receives an HTTP 404 (or the equivalent contract error defined in TD-3)
* No total valuation value is returned

#### VALUATION-BE-001.2: Calculate wallet value use case

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 5, section 5.2 (Wallet Application Service); Chapter 6, section 6.1 (runtime steps 3-7); Chapter 8, section 8.5 (wallet loaded through the repository); ADR-002

##### VALUATION-BE-001.2-S1: Wallet is loaded and valued in the requested currency

**GIVEN**
* A fake WalletRepository holds a wallet with 2 "bitcoin" and 3 "petroleum"
* A fake RateProvider returns 100 USD per bitcoin and 2 USD per petroleum

**WHEN**
* The use case calculates the wallet value in USD

**THEN**
* The repository is asked to load the wallet by its identifier
* The Valuation Domain Service is asked to value the loaded wallet in USD
* The use case result contains the total 206 and the currency USD

##### VALUATION-BE-001.2-S2: Target currency is passed through unchanged

**GIVEN**
* A fake WalletRepository holds a wallet with 2 "bitcoin" and 3 "petroleum"
* A fake RateProvider returns 90 EUR per bitcoin and 2 EUR per petroleum

**WHEN**
* The use case calculates the wallet value in EUR

**THEN**
* The Valuation Domain Service is called with target currency EUR
* The use case result contains the total 186 and the currency EUR

##### VALUATION-BE-001.2-S3: No valuation is attempted for a missing wallet

**GIVEN**
* A fake WalletRepository holds no wallet with the requested identifier

**WHEN**
* The use case calculates the wallet value in USD

**THEN**
* A not-found use case result is returned
* The Valuation Domain Service is not called

#### VALUATION-BE-001.3: Domain valuation rules with a fake rate provider

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 5, section 5.2 (Valuation Domain Service, RateProvider port); Chapter 6, section 6.1 (runtime steps 7-9); Chapter 8, section 8.1 (Valuation, Exchange rate); QS-1; QS-3; ADR-002

##### VALUATION-BE-001.3-S1: Each stock is converted and the results are summed

**GIVEN**
* A wallet holds 2 "bitcoin" and 3 "petroleum"
* A fake RateProvider returns 100 USD for bitcoin to USD and 2 USD for petroleum to USD

**WHEN**
* The Valuation Domain Service computes the total wallet value in USD

**THEN**
* The rate provider is asked for the bitcoin-to-USD and petroleum-to-USD rates
* The returned total is 206 with currency USD

##### VALUATION-BE-001.3-S2: Rates are requested per stock type, not per unit

**GIVEN**
* A wallet holds 2 "bitcoin" and 3 "petroleum"
* A fake RateProvider returns a rate for each requested stock type to USD

**WHEN**
* The Valuation Domain Service computes the total wallet value in USD

**THEN**
* Exactly two rate lookups are made: bitcoin to USD and petroleum to USD
* The total equals 2 × the bitcoin rate plus 3 × the petroleum rate

##### VALUATION-BE-001.3-S3: Valuation rules are unit-testable without infrastructure

**GIVEN**
* The Valuation Domain Service is configured with a fake RateProvider
* No AWS services and no external HTTP provider are available

**WHEN**
* The valuation unit tests are run

**THEN**
* The domain rules execute directly through the RateProvider port
* Normal and failure cases are covered without network or cloud dependencies

---

### Infrastructure sub-stories

#### VALUATION-INFRA-001.1: The Dockerfile builds successfully

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; ADR-003; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-001.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### VALUATION-INFRA-001.2: The test suite runs inside the Docker container

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-001.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### VALUATION-INFRA-001.3: Dependencies are installed correctly

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-001.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### VALUATION-INFRA-001.4: The project structure supports pytest discovery

**Parent:** VALUATION-STORY-001
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-001.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass


---

## VALUATION-STORY-002: Clear error instead of a partial value

**AS A** investor
**I WANT** to receive a clear error when the exchange rate provider fails
**SO THAT** I never act on a partial or incorrect valuation

**Priority:** Supporting

**Architecture references:**
- Chapter 1, FR-2 and Quality Goal 4 (Reliability under external dependency failure)
- Chapter 6, section 6.2 (Exchange Rate Provider Failure; runtime steps 5-8) and `diagrams/sequence-rate-provider-failure.puml`
- Chapter 8, section 8.3 (Error Handling: no partial valuation rule)
- Chapter 10, QS-2 and QS-7; ADR-004

### VALUATION-STORY-002-S1: Provider failure returns an explicit valuation-unavailable error

**GIVEN**
* I have a wallet containing 2 stocks of type "bitcoin"
* The external rate provider is unavailable or returns an error

**WHEN**
* I request the value of my wallet in USD

**THEN**
* The response is an error indicating that valuation is unavailable
* The response contains no total valuation value

### VALUATION-STORY-002-S2: No partial total is computed or persisted

**GIVEN**
* I have a wallet containing 2 "bitcoin" and 3 "petroleum"
* The rate provider supplies the bitcoin rate but fails for petroleum

**WHEN**
* I request the value of the wallet in USD

**THEN**
* No valuation result is produced for the wallet
* The stored wallet is unchanged

> **Decision:** The valuation-unavailable response is HTTP 503 with the body `{"error": "valuation_unavailable", "message": "Valuation is currently unavailable"}`, produced through the existing `_error` helper of `WalletApiHandler`.
>
> **Decision:** `WalletApiHandler` is the only place that catches `RateProviderError` (the use case and the domain let it propagate). The handler logs the provider error with `logging.getLogger(__name__).warning` and returns the generic 503 response; provider diagnostic text never reaches the client (Chapter 8, section 8.7).

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API; the investor observes the error through the HTTPS/JSON response (Chapter 3, section 3.2, I-1).

---

### Backend sub-stories

#### VALUATION-BE-002.1: Handler maps a rate-provider failure to a valuation-unavailable response

**Parent:** VALUATION-STORY-002
**Architecture references:** Chapter 5, section 5.2 (Wallet API Handler); Chapter 6, section 6.2 (step 8); Chapter 8, section 8.3; QS-7; ADR-004; TD-3; `src/wallet/api_handler.py`, `src/wallet/domain.py` (`RateProviderError`)

##### VALUATION-BE-002.1-S1: RateProviderError becomes an error response without a total

**GIVEN**
* The "calculate wallet value" use case raises `RateProviderError`

**WHEN**
* The handler maps the failure to HTTP

**THEN**
* An HTTP 5xx error response with a valuation-unavailable error code is returned
* The response body contains no `total` field
* The response contains no stack trace, provider URL or provider payload

##### VALUATION-BE-002.1-S2: Provider details stay out of the client response

**GIVEN**
* The raised `RateProviderError` message contains provider-specific diagnostic text

**WHEN**
* The handler builds the error response

**THEN**
* The client response contains only a generic valuation-unavailable message
* Diagnostic context is logged, not returned (Chapter 8, section 8.7)

#### VALUATION-BE-002.2: Failure propagates without a partial total

**Parent:** VALUATION-STORY-002
**Architecture references:** Chapter 5, section 5.2 (Valuation Domain Service, Exchange Rate Provider Adapter); Chapter 6, section 6.2 (steps 5-7); QS-2; ADR-004; `src/wallet/valuation.py`, `src/wallet/rate_provider.py`

##### VALUATION-BE-002.2-S1: A failing rate aborts the whole valuation

**GIVEN**
* A wallet holds 2 "bitcoin" and 3 "petroleum"
* A fake RateProvider succeeds for bitcoin and raises `RateProviderError` for petroleum

**WHEN**
* The Valuation Domain Service computes the wallet value in USD

**THEN**
* `RateProviderError` propagates to the caller
* No `ValuationResult` is created or returned

##### VALUATION-BE-002.2-S2: The wallet is not modified by a failed valuation

**GIVEN**
* A fake WalletRepository holds a wallet with 2 "bitcoin" and 3 "petroleum"
* A fake RateProvider raises `RateProviderError`

**WHEN**
* The "calculate wallet value" use case runs

**THEN**
* The repository is not asked to save anything
* The wallet in the repository is unchanged

---

### Infrastructure sub-stories

#### VALUATION-INFRA-002.1: The Dockerfile builds successfully

**Parent:** VALUATION-STORY-002
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-002.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### VALUATION-INFRA-002.2: The test suite runs inside the Docker container

**Parent:** VALUATION-STORY-002
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-002.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### VALUATION-INFRA-002.3: Dependencies are installed correctly

**Parent:** VALUATION-STORY-002
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-002.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### VALUATION-INFRA-002.4: The project structure supports pytest discovery

**Parent:** VALUATION-STORY-002
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-002.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass


---

## VALUATION-STORY-003: Unsupported currency or stock type

**AS A** investor
**I WANT** a clear error when my wallet contains a stock type or requests a target currency that cannot be converted
**SO THAT** I know the valuation is impossible instead of receiving a wrong total

**Priority:** Supporting

**Architecture references:**
- Chapter 8, section 8.1 (Stock type and Currency: supported types/conversion rules must be defined consistently) and section 8.3 (validation, no partial valuation)
- Chapter 8, section 8.4 (adapter validates/normalizes external data)
- Chapter 10, QS-8 (adding stock types/currencies with localized change); R-2

### VALUATION-STORY-003-S1: Unsupported stock type produces an explicit error

**GIVEN**
* I have a wallet containing a stock of type "gold"
* No exchange rate exists for "gold" to USD

**WHEN**
* I request the value of my wallet in USD

**THEN**
* The response is an error indicating that valuation is unavailable
* No rate is invented or substituted and no total value is returned

### VALUATION-STORY-003-S2: Unsupported target currency produces an explicit error

**GIVEN**
* I have a wallet containing 2 "bitcoin"
* No rates to "CHF" exist for any stock type

**WHEN**
* I request the value of my wallet in CHF

**THEN**
* The response is an error indicating that valuation is unavailable
* The total is not computed in a different currency as a fallback

> **Decision:** No list of supported stock types or currencies exists in the domain or adapter: what the external provider cannot convert is unsupported. `ValuationService` forwards every stock type to the provider, and the provider's answer decides.
>
> **Decision:** "Unsupported pair" and "provider failure" are not distinguished: both surface as `RateProviderError` in the domain and as the single 503 response `{"error": "valuation_unavailable", "message": "Valuation is currently unavailable"}` at the API boundary.

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API; the investor observes the error through the HTTPS/JSON response.

---

### Backend sub-stories

#### VALUATION-BE-003.1: Adapter maps a missing rate for an unsupported pair to an explicit error

**Parent:** VALUATION-STORY-003
**Architecture references:** Chapter 5, section 5.2 (Exchange Rate Provider Adapter); Chapter 8, sections 8.3 and 8.4; R-2; `src/wallet/rate_provider.py` (`HttpRateProvider`)

##### VALUATION-BE-003.1-S1: Non-200 provider response for a pair raises RateProviderError

**GIVEN**
* The mocked provider returns a non-200 status for the requested stock type/currency pair

**WHEN**
* The adapter is asked for that rate

**THEN**
* `RateProviderError` is raised
* No rate value is returned and no default rate is invented

##### VALUATION-BE-003.1-S2: Response without a usable rate raises RateProviderError

**GIVEN**
* The mocked provider returns 200 with a body that has no `rate` field or a non-numeric rate

**WHEN**
* The adapter processes the response

**THEN**
* `RateProviderError` is raised
* No rate value is returned to the domain

#### VALUATION-BE-003.2: Domain performs no fallback conversion

**Parent:** VALUATION-STORY-003
**Architecture references:** Chapter 5, section 5.2 (Valuation Domain Service, `RateProvider` port); Chapter 8, section 8.1 (Valuation must not be partial or estimated); QS-2; `src/wallet/valuation.py`

##### VALUATION-BE-003.2-S1: An unconvertible stock type aborts the valuation

**GIVEN**
* A wallet holds 2 "bitcoin" and 1 "gold"
* A fake RateProvider returns a bitcoin-to-USD rate and raises `RateProviderError` for gold

**WHEN**
* The Valuation Domain Service computes the wallet value in USD

**THEN**
* `RateProviderError` propagates to the caller
* No partial total (bitcoin only) is produced or returned

##### VALUATION-BE-003.2-S2: No alternative currency is tried

**GIVEN**
* A wallet holds 2 "bitcoin"
* A fake RateProvider raises `RateProviderError` for every bitcoin-to-CHF request

**WHEN**
* The wallet value is computed in CHF

**THEN**
* The valuation fails with `RateProviderError`
* The service does not request any rate for a different target currency and returns no `ValuationResult`

---

### Infrastructure sub-stories

#### VALUATION-INFRA-003.1: The Dockerfile builds successfully

**Parent:** VALUATION-STORY-003
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-003.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### VALUATION-INFRA-003.2: The test suite runs inside the Docker container

**Parent:** VALUATION-STORY-003
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-003.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### VALUATION-INFRA-003.3: Dependencies are installed correctly

**Parent:** VALUATION-STORY-003
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-003.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### VALUATION-INFRA-003.4: The project structure supports pytest discovery

**Parent:** VALUATION-STORY-003
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### VALUATION-INFRA-003.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass
