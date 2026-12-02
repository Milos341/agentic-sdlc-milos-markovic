# WALLET Domain: Story Bundles

## WALLET-STORY-001: Add a stock to the wallet

**AS A** investor
**I WANT** to add a stock (stock type and quantity) to my wallet
**SO THAT** my holdings are recorded and can be valued later

**Priority:** Core (Pareto 20%)

**Architecture references:**
- Chapter 1, FR-1 (Manage wallet stocks)
- Chapter 5, section 5.2 (Wallet API Handler, Wallet Application Service, DynamoDB Wallet Repository)
- Chapter 8, section 8.3 (Validation) and section 8.5 (Persistence)

### WALLET-STORY-001-S1: Successful add

**GIVEN**
* I have a wallet
* The wallet does not contain any bitcoin

**WHEN**
* I add a stock of type "bitcoin" with quantity 2

**THEN**
* The wallet contains a stock of type "bitcoin" with quantity 2
* The response confirms the stored stock

### WALLET-STORY-001-S2: Invalid quantity is rejected

**GIVEN**
* I have a wallet

**WHEN**
* I add a stock with quantity -5

**THEN**
* The request is rejected with a clear validation error (HTTP 4xx)
* The wallet is unchanged

### WALLET-STORY-001-S3: Missing stock type is rejected

**GIVEN**
* I have a wallet

**WHEN**
* I add a stock without a stock type

**THEN**
* The request is rejected with a clear validation error (HTTP 4xx)
* The wallet is unchanged

> **Decision:** When a stock of an already present type is added, the quantities are summed. The architecture did not decide this; it is recorded and covered by WALLET-BE-001.2-S4.

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API.

---

### Backend sub-stories

#### WALLET-BE-001.1: HTTP endpoint to add a stock

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 5 (Wallet API Handler), Chapter 8.3 (API boundary validation), QS-7
**Note:** Route and request schema are defined in the API contract (TD-3).

##### WALLET-BE-001.1-S1: Valid request

**GIVEN**
* The Wallet API Handler receives a request with stock type "bitcoin" and quantity 2

**WHEN**
* The handler processes the request

**THEN**
* The use case "add stock" is called with the parsed values
* The handler returns a success response containing the stored stock

##### WALLET-BE-001.1-S2: Invalid request

**GIVEN**
* The Wallet API Handler receives a request with quantity -5

**WHEN**
* The handler processes the request

**THEN**
* The handler returns a 4xx error with a descriptive message
* The use case is not called
* The error response contains no stack trace or internal details

##### WALLET-BE-001.1-S3: Missing stock type is rejected

**GIVEN**
* The Wallet API Handler receives a request without a stock type

**WHEN**
* The handler processes the request

**THEN**
* The handler returns a 400 error with the code `missing_stock_type`
* The use case is not called
* The error response contains no stack trace or internal details

##### WALLET-BE-001.1-S4: Invalid JSON body is rejected

**GIVEN**
* The Wallet API Handler receives a request whose body is not valid JSON

**WHEN**
* The handler processes the request

**THEN**
* The handler returns a 400 error with the code `invalid_body`
* The "add stock" use case is not called
* The error response contains no stack trace or internal details

##### WALLET-BE-001.1-S5: Non-numeric quantity is rejected

**GIVEN**
* The Wallet API Handler receives a request with a non-numeric quantity

**WHEN**
* The handler processes the request

**THEN**
* The handler returns a 400 error with the code `invalid_quantity`
* The "add stock" use case is not called
* The error response contains no stack trace or internal details

#### WALLET-BE-001.2: Add-stock use case and domain rules

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 5 (Wallet Application Service), Chapter 8.1 (Quantity), Chapter 8.3 (domain invariants), ADR-002

##### WALLET-BE-001.2-S1: Stock is added to the wallet

**GIVEN**
* A fake WalletRepository holds an empty wallet

**WHEN**
* The use case adds a stock "bitcoin" with quantity 2

**THEN**
* The wallet saved through the repository contains the stock "bitcoin" with quantity 2

##### WALLET-BE-001.2-S2: Domain rejects an invalid quantity

**GIVEN**
* A fake WalletRepository holds an empty wallet

**WHEN**
* The use case adds a stock with quantity -5

**THEN**
* An invalid-quantity error is raised
* Nothing is saved through the repository

##### WALLET-BE-001.2-S3: Adding to a non-existent wallet creates it first

**GIVEN**
* A fake WalletRepository holds no wallet with identifier "wallet-1"

**WHEN**
* The use case adds a stock "bitcoin" with quantity 2 for that identifier

**THEN**
* A wallet is saved for that identifier containing the stock "bitcoin" with quantity 2

##### WALLET-BE-001.2-S4: Adding an already present stock type sums the quantities

**GIVEN**
* A fake WalletRepository holds a wallet with the stock "bitcoin" and quantity 2

**WHEN**
* The use case adds a stock "bitcoin" with quantity 3

**THEN**
* The wallet saved through the repository contains a single "bitcoin" stock with quantity 5

#### WALLET-BE-001.3: DynamoDB wallet persistence

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 5 (DynamoDB Wallet Repository), Chapter 8.5, ADR-001, ADR-002, TD-2

##### WALLET-BE-001.3-S1: Saved wallet can be loaded again

**GIVEN**
* A wallet with the stock "bitcoin" and quantity 2 is saved through the DynamoDB Wallet Repository (AWS SDK mocked)

**WHEN**
* The wallet is loaded by its identifier

**THEN**
* The loaded wallet contains the stock "bitcoin" with quantity 2

##### WALLET-BE-001.3-S2: Loading an unknown wallet id returns None

**GIVEN**
* No wallet was ever saved for identifier "wallet-unknown"

**WHEN**
* The DynamoDB Wallet Repository loads that identifier

**THEN**
* None is returned, the contract the use cases rely on to treat the wallet as missing

---

### Infrastructure sub-stories

#### WALLET-INFRA-001.1: The Dockerfile builds successfully

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-001.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### WALLET-INFRA-001.2: The test suite runs inside the Docker container

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-001.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### WALLET-INFRA-001.3: Dependencies are installed correctly

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-001.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### WALLET-INFRA-001.4: The project structure supports pytest discovery

**Parent:** WALLET-STORY-001
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-001.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass


---

## WALLET-STORY-002: View my wallet

**AS A** investor
**I WANT** to see the stocks (stock type and quantity) currently in my wallet
**SO THAT** I know what I hold before requesting a valuation

**Priority:** Supporting

**Architecture references:**
- Chapter 1, FR-1 (Manage wallet stocks) and FR-4 (Expose API access)
- Chapter 3, section 3.2, I-1 (stored wallet representation as output)
- Chapter 5, section 5.2 (Wallet API Handler, Wallet Application Service, `WalletRepository` port, DynamoDB Wallet Repository)
- Chapter 8, section 8.5 (Persistence) and section 8.3 (Wallet not found mapping); Chapter 10, QS-7

### WALLET-STORY-002-S1: Wallet contents are returned

**GIVEN**
* I have a wallet containing 2 "bitcoin" and 3 "petroleum"

**WHEN**
* I request to view my wallet

**THEN**
* The response lists both stocks, each with its stock type and quantity

### WALLET-STORY-002-S2: Unknown wallet is reported as not found

**GIVEN**
* No wallet exists for the requested identifier

**WHEN**
* I request to view that wallet

**THEN**
* The response is a not-found error (HTTP 404 or the contract equivalent)
* No stock list is returned

### WALLET-STORY-002-S3: Saved wallet with no stocks returns an empty list

**GIVEN**
* A wallet that was saved with no stocks

**WHEN**
* I request to view that wallet

**THEN**
* The response is a 200 success
* The stock list is empty (no error is returned)

> **Decision:** The view-wallet operation is `GET /wallets/{walletId}`, handled by a new `GetWalletApiHandler` that calls `GetWalletUseCase(repository).get(wallet_id)`. A success response is 200 with `{"walletId": ..., "stocks": [{"stockType": ..., "quantity": ...}]}`; an unknown wallet returns 404 with `{"error": "wallet_not_found", "message": "Wallet not found"}`.
>
> **Decision:** A wallet that was saved with no stocks loads as an empty wallet and returns 200 with an empty `stocks` list. A wallet that was never saved loads as `None` and is treated as not found (404), the contract the use cases rely on.

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API; the investor reads the wallet over HTTPS/JSON (Chapter 3, section 3.2, I-1).

---

### Backend sub-stories

#### WALLET-BE-002.1: HTTP endpoint to view a wallet

**Parent:** WALLET-STORY-002
**Architecture references:** Chapter 5, section 5.2 (Wallet API Handler); Chapter 8, section 8.3 (Wallet not found -> HTTP 404); QS-7; TD-3; `src/wallet/api_handler.py` (`WalletNotFound` mapping pattern)

##### WALLET-BE-002.1-S1: Valid view request

**GIVEN**
* The Wallet API Handler receives a view request for a wallet identifier that exists with 2 "bitcoin" and 3 "petroleum"

**WHEN**
* The handler processes the request

**THEN**
* The "get wallet" use case is called with the wallet identifier
* The handler returns a success response listing both stocks with type and quantity

##### WALLET-BE-002.1-S2: Unknown wallet is mapped to not found

**GIVEN**
* The "get wallet" use case returns a `WalletNotFound` result

**WHEN**
* The handler maps the use case result to HTTP

**THEN**
* The client receives an HTTP 404 with the error code `wallet_not_found`
* The response contains no stock list and no stack trace

#### WALLET-BE-002.2: Get wallet use case and repository contract

**Parent:** WALLET-STORY-002
**Architecture references:** Chapter 5, section 5.2 (Wallet Application Service, DynamoDB Wallet Repository); Chapter 8, section 8.5; ADR-002; `src/wallet/persistence.py` (`load` returns `None` for a missing item), `src/wallet/use_cases.py` (`WalletNotFound`)

##### WALLET-BE-002.2-S1: Wallet is loaded through the repository

**GIVEN**
* A fake WalletRepository holds a wallet with 2 "bitcoin" and 3 "petroleum" for identifier "wallet-1"

**WHEN**
* The use case gets the wallet for "wallet-1"

**THEN**
* The repository is asked to load the wallet by its identifier
* The result contains the stocks "bitcoin" 2 and "petroleum" 3

##### WALLET-BE-002.2-S2: Missing wallet returns WalletNotFound

**GIVEN**
* A fake WalletRepository returns `None` for identifier "wallet-unknown"

**WHEN**
* The use case gets the wallet for "wallet-unknown"

**THEN**
* A `WalletNotFound` result is returned
* No stock list is constructed

---

### Infrastructure sub-stories

#### WALLET-INFRA-002.1: The Dockerfile builds successfully

**Parent:** WALLET-STORY-002
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-002.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### WALLET-INFRA-002.2: The test suite runs inside the Docker container

**Parent:** WALLET-STORY-002
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-002.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### WALLET-INFRA-002.3: Dependencies are installed correctly

**Parent:** WALLET-STORY-002
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-002.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### WALLET-INFRA-002.4: The project structure supports pytest discovery

**Parent:** WALLET-STORY-002
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-002.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass


---

## WALLET-STORY-004: Invalid input is rejected

**AS A** investor
**I WANT** invalid wallet and valuation requests rejected with clear errors
**SO THAT** I avoid corrupting my wallet or receiving a wrong valuation

**Priority:** Supporting

**Architecture references:**
- Chapter 8, section 8.3 (Validation at the API boundary and in the domain)
- Chapter 8, section 8.1 (Quantity: domain validation rejects invalid quantities)
- Chapter 10, QS-7 (invalid request rejected before side effects)
- Chapter 1, FR-4; TD-3 (API contract details)

### WALLET-STORY-004-S1: Invalid quantity is rejected

**GIVEN**
* I have a wallet

**WHEN**
* I add a stock with quantity -5

**THEN**
* The request is rejected with a 4xx validation error (code `invalid_quantity`)
* The wallet is unchanged and no valuation side effects occur

### WALLET-STORY-004-S2: Malformed request body is rejected

**GIVEN**
* I have a wallet

**WHEN**
* I send a request whose body is not valid JSON

**THEN**
* The request is rejected with a 400 error (code `invalid_body`)
* The "add stock" use case is not called

### WALLET-STORY-004-S3: Missing target currency is rejected

**GIVEN**
* I have a wallet

**WHEN**
* I request a valuation without a target currency

**THEN**
* The request is rejected with a 400 error (code `missing_currency`)
* The "calculate wallet value" use case is not called

> **Decision:** The validation rules of the current handler stand for this story: any non-empty string is accepted as a stock type, and only integer quantities greater than zero are accepted. The complete request schema (field lengths, allowed characters, accepted numeric formats) remains with the API contract (TD-3). The scenarios were already implemented by the existing handler and domain; they are covered by characterization tests.

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API; the investor observes validation errors through the HTTPS/JSON response.

---

### Backend sub-stories

#### WALLET-BE-004.1: API boundary validation rejects invalid requests

**Parent:** WALLET-STORY-004
**Architecture references:** Chapter 5, section 5.2 (Wallet API Handler); Chapter 8, section 8.3 (API boundary validation); QS-7; TD-3; `src/wallet/api_handler.py` (`invalid_body`, `missing_stock_type`, `invalid_quantity`, `missing_currency` error codes)

##### WALLET-BE-004.1-S1: Non-JSON body is rejected

**GIVEN**
* The AddStockApiHandler receives a request whose body is not valid JSON

**WHEN**
* The handler processes the request

**THEN**
* A 400 error with the code `invalid_body` is returned
* The "add stock" use case is not called
* The error response contains no stack trace or internal details

##### WALLET-BE-004.1-S2: Negative or non-integer quantity is rejected

**GIVEN**
* The AddStockApiHandler receives a request with quantity -5, a non-integer quantity, or a boolean quantity

**WHEN**
* The handler processes the request

**THEN**
* A 400 error with the code `invalid_quantity` is returned
* The "add stock" use case is not called

##### WALLET-BE-004.1-S3: Missing stock type is rejected

**GIVEN**
* The AddStockApiHandler receives a request without a stock type

**WHEN**
* The handler processes the request

**THEN**
* A 400 error with the code `missing_stock_type` is returned
* The "add stock" use case is not called

##### WALLET-BE-004.1-S4: Missing target currency is rejected

**GIVEN**
* The WalletApiHandler receives a valuation request without a target currency

**WHEN**
* The handler processes the request

**THEN**
* A 400 error with the code `missing_currency` is returned
* The "calculate wallet value" use case is not called

#### WALLET-BE-004.2: Domain rejects invalid quantities independently of the API

**Parent:** WALLET-STORY-004
**Architecture references:** Chapter 8, sections 8.1 (Quantity) and 8.3 (domain invariants, do not rely only on API-layer checks); QS-7; `src/wallet/domain.py` (`Wallet.add_stock`, `InvalidQuantityError`)

##### WALLET-BE-004.2-S1: The domain refuses zero or negative quantities

**GIVEN**
* A `Wallet` holding no stocks

**WHEN**
* `add_stock` is called with a stock whose quantity is 0 or negative

**THEN**
* `InvalidQuantityError` is raised
* The wallet's stocks are unchanged

---

### Infrastructure sub-stories

#### WALLET-INFRA-004.1: The Dockerfile builds successfully

**Parent:** WALLET-STORY-004
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-004.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### WALLET-INFRA-004.2: The test suite runs inside the Docker container

**Parent:** WALLET-STORY-004
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-004.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### WALLET-INFRA-004.3: Dependencies are installed correctly

**Parent:** WALLET-STORY-004
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-004.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### WALLET-INFRA-004.4: The project structure supports pytest discovery

**Parent:** WALLET-STORY-004
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-004.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass


---

## WALLET-STORY-003: Change or remove a stock

**AS A** investor
**I WANT** to change the quantity of a stock type in my wallet or remove a stock
**SO THAT** my wallet reflects my actual holdings

**Priority:** Supporting

**Architecture references:**
- Chapter 1, FR-1 (Manage wallet stocks)
- Chapter 5, section 5.2 (Wallet API Handler, Wallet Application Service, update wallet use case) and section 5.1 (Wallet HTTP API)
- Chapter 8, section 8.5 (Persistence, idempotency of write operations) and section 8.3 (Validation)

### WALLET-STORY-003-S1: Change the quantity of a stock

**GIVEN**
* I have a wallet containing "bitcoin" with quantity 5

**WHEN**
* I change the "bitcoin" quantity to 3

**THEN**
* The wallet contains a single "bitcoin" stock with quantity 3
* The response confirms the updated stock

### WALLET-STORY-003-S2: Remove a stock

**GIVEN**
* I have a wallet containing 2 "bitcoin" and 3 "petroleum"

**WHEN**
* I remove the "bitcoin" stock

**THEN**
* The wallet contains only "petroleum" with quantity 3

### WALLET-STORY-003-S3: Unknown wallet is rejected

**GIVEN**
* No wallet exists for the requested identifier

**WHEN**
* I change or remove a stock in that wallet

**THEN**
* The response is a 404 with the error code `wallet_not_found`
* No wallet is created

> **Decision:** The update operation is `PUT /wallets/{walletId}/stocks/{stockType}` with body `{"quantity": n}`, and the removal operation is `DELETE /wallets/{walletId}/stocks/{stockType}`. Both are handled by one `StockApiHandler(update_use_case, remove_use_case)` that dispatches on `event["httpMethod"]`. A successful update returns 200 with `{"walletId", "stockType", "quantity"}`; a successful removal returns 200 with `{"walletId", "stockType", "removed": true}`; an unknown wallet returns 404 with `wallet_not_found` through the existing `_error` helper.
>
> **Decision:** Setting a quantity to zero cannot be used to remove a stock: `Wallet.set_stock_quantity(stock_type, quantity)` replaces the entry and raises `InvalidQuantityError` for `quantity <= 0`, and removal is the separate operation `Wallet.remove_stock(stock_type)`, driven by `RemoveStockUseCase`.
>
> **Open question:** Idempotency semantics of both operations (for example, updating or removing a stock type that is not present in the wallet) is a later contract decision (Chapter 8, section 8.5). The case of a stock type that is not in the wallet is not implemented.

---

### Frontend sub-stories

Not applicable. The user interface is out of scope (Chapter 1, scope notes; Chapter 3, business scope). The system is an HTTP API; the investor changes the wallet over HTTPS/JSON (Chapter 3, section 3.2, I-1).

---

### Backend sub-stories

#### WALLET-BE-003.1: HTTP endpoint to change or remove a stock

**Parent:** WALLET-STORY-003
**Architecture references:** Chapter 5, section 5.2 (Wallet API Handler); Chapter 8, section 8.3 (validation, not-found mapping); QS-7; TD-3; `src/wallet/api_handler.py` (request parsing and `WalletNotFound` mapping pattern)

##### WALLET-BE-003.1-S1: Valid update or remove request

**GIVEN**
* The handler receives a request for an existing wallet with a stock type and a valid new quantity (update) or a stock type (remove)

**WHEN**
* The handler processes the request

**THEN**
* The corresponding use case is called with the wallet identifier and parsed values
* A success response confirming the resulting stock or removal is returned

##### WALLET-BE-003.1-S2: Unknown wallet is mapped to not found

**GIVEN**
* The update/remove use case returns a `WalletNotFound` result

**WHEN**
* The handler maps the use case result to HTTP

**THEN**
* The client receives an HTTP 404 with the error code `wallet_not_found`
* No wallet is created and the response contains no stack trace

#### WALLET-BE-003.2: Update and remove use case with repository

**Parent:** WALLET-STORY-003
**Architecture references:** Chapter 5, section 5.2 (Wallet Application Service, `WalletRepository` port, DynamoDB Wallet Repository); Chapter 8, section 8.5; ADR-002; `src/wallet/use_cases.py` (`AddStockToWalletUseCase` load-then-save pattern, `WalletNotFound`), `src/wallet/persistence.py` (save serializes `wallet.stocks`)

##### WALLET-BE-003.2-S1: Updating a quantity replaces the existing entry

**GIVEN**
* A fake WalletRepository holds a wallet with "bitcoin" 5

**WHEN**
* The use case sets the "bitcoin" quantity to 3

**THEN**
* The wallet saved through the repository contains a single "bitcoin" stock with quantity 3

##### WALLET-BE-003.2-S2: Removing a stock deletes the entry

**GIVEN**
* A fake WalletRepository holds a wallet with 2 "bitcoin" and 3 "petroleum"

**WHEN**
* The use case removes "bitcoin"

**THEN**
* The wallet saved through the repository contains only "petroleum" with quantity 3

##### WALLET-BE-003.2-S3: No save happens for a missing wallet

**GIVEN**
* A fake WalletRepository returns `None` for the requested identifier

**WHEN**
* The use case updates or removes a stock in that wallet

**THEN**
* A `WalletNotFound` result is returned
* The repository is not asked to save anything

---

### Infrastructure sub-stories

#### WALLET-INFRA-003.1: The Dockerfile builds successfully

**Parent:** WALLET-STORY-003
**Architecture references:** Chapter 7, sections 7.2 and 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-003.1-S1: Docker image builds

**GIVEN**
* The repository contains a `Dockerfile` based on `python:3.12-slim` and a valid `requirements.txt`

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The command exits with code 0
* A Docker image tagged `kata-tests` is produced

#### WALLET-INFRA-003.2: The test suite runs inside the Docker container

**Parent:** WALLET-STORY-003
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `.github/workflows/ci.yml`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-003.2-S1: Pytest executes in the container

**GIVEN**
* The `kata-tests` Docker image has been built successfully

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* The command exits with code 0
* Pytest runs the tests under `tests/` and reports all tests passed

#### WALLET-INFRA-003.3: Dependencies are installed correctly

**Parent:** WALLET-STORY-003
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `requirements.txt`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-003.3-S1: Requirements are installed during image build

**GIVEN**
* `requirements.txt` declares the project test dependencies (including `pytest>=8.0`)

**WHEN**
* A developer runs `docker build -t kata-tests .`

**THEN**
* The build step `pip install --no-cache-dir -r requirements.txt` completes with exit code 0
* The resulting image contains the installed dependencies required to run `pytest`

#### WALLET-INFRA-003.4: The project structure supports pytest discovery

**Parent:** WALLET-STORY-003
**Architecture references:** Chapter 7, section 7.3; ADR-001; TC-4; `Dockerfile`; `tests/`. The AWS serverless deployment (Chapter 7, ADR-001) remains the documented target architecture, but it is out of scope for the INFRA stories of this exercise.

##### WALLET-INFRA-003.4-S1: Pytest discovers tests from the tests directory

**GIVEN**
* The source code is copied to `/app/src` and the tests are copied to `/app/tests` in the Docker image
* The container default command is `pytest tests/ -v --tb=short`

**WHEN**
* A developer runs `docker run --rm kata-tests`

**THEN**
* Pytest collects tests from the `tests/` directory without import or discovery errors
* The command exits with code 0 when all discovered tests pass
