"""Tests for WALLET-STORY-001, backend sub-story BE-001.2."""

import pytest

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
