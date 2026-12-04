# Wallet Valuation Kata

Wallet Valuation computes the total value of a wallet of stocks (a quantity and a stock type such as petroleum, euros or bitcoins) in a chosen currency, using exchange rates from an external provider behind an interface.

Built for the course *Agentic SDLC: Building a Software Factory*, entirely with AI agents (Git, architecture, requirements, CI/CD and TDD/BDD agents), using strict RED-GREEN-REFACTOR and one commit per GREEN scenario.

**Live documentation:** https://milos341.github.io/agentic-sdlc-milos-markovic/

## What the kata solves

- Manage a wallet: add a stock, view the wallet, change or remove a stock, reject invalid input
- Value the wallet in a chosen currency, e.g. 2 bitcoin at 100 USD and 3 petroleum at 2 USD give 206 USD
- Fail with a clear error instead of a partial or invented value when the rate provider fails or cannot convert
- Replace the rate provider without touching the domain, and optionally cache rates

## Tech stack and architecture

- Python 3.12, pytest, Docker (Podman compatible), GitHub Actions
- Documentation: arc42 (12 chapters, C4 and sequence diagrams in PlantUML), Sphinx, GitHub Pages
- Hexagonal design: the domain (`Wallet`, `ValuationService`) depends only on two ports, `WalletRepository` and `RateProvider`
- Adapters: API handlers (API Gateway proxy-style events), `DynamoDbWalletRepository` (table injected, no AWS SDK needed), `HttpRateProvider` (HTTP client injected), `CachingRateProvider`
- The documented target deployment is AWS serverless (Lambda, API Gateway, DynamoDB); the kata itself runs locally in Docker

## Build and run locally

```bash
docker build -t kata-tests .
docker run --rm kata-tests                          # runs the full test suite
docker run --rm kata-tests python -m wallet.demo    # demo: adds stocks and prints the valuation
```

The demo prints `{"total": 206.0, "currency": "USD"}`.

## Run the tests

Inside Docker (above), or locally:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

## Project structure

```
src/wallet/        domain, use cases, API handlers, adapters, demo
tests/             one test per scenario (names carry the scenario ID)
docs/architecture/ arc42 chapters and PlantUML diagrams
docs/user-stories/ story inventory and all story bundles
docs/              Sphinx configuration for the documentation site
.opencode/agents/  AI agents (git, architecture, requirements, CI/CD, TDD/BDD)
.github/workflows/ CI (tests in Docker) and documentation deployment
Dockerfile         test and demo image
```

## Course Progress

- [x] Module 1: Git — workflow agent
- [x] Module 2: Software Architecture — arc42 design agent
- [x] Module 3: Software Requirements — user story derivation agent
- [x] Module 4: CI/CD — deployment pipeline agent
- [x] Module 5: TDD/BDD — multi-agent test system
- [x] Module 6: Final Project — individual kata using all agents

## Author

Milos Markovic ([@Milos341](https://github.com/Milos341))

## License

MIT, see [LICENSE](LICENSE).
