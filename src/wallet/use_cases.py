"""Application use cases of the Wallet Valuation context."""

from dataclasses import dataclass

from wallet.domain import Stock, Wallet


@dataclass(frozen=True)
class WalletNotFound:
    wallet_id: str


class AddStockToWalletUseCase:
    def __init__(self, wallet_repository):
        self._wallet_repository = wallet_repository

    def add_stock(self, wallet_id, stock_type, quantity):
        wallet = self._wallet_repository.load(wallet_id)
        if wallet is None:
            wallet = Wallet([])
        wallet.add_stock(Stock(quantity, stock_type))
        self._wallet_repository.save(wallet_id, wallet)


class UpdateStockQuantityUseCase:
    def __init__(self, wallet_repository):
        self._wallet_repository = wallet_repository

    def update(self, wallet_id, stock_type, quantity):
        wallet = self._wallet_repository.load(wallet_id)
        if wallet is None:
            return WalletNotFound(wallet_id=wallet_id)
        wallet.set_stock_quantity(stock_type, quantity)
        self._wallet_repository.save(wallet_id, wallet)


class RemoveStockUseCase:
    def __init__(self, wallet_repository):
        self._wallet_repository = wallet_repository

    def remove(self, wallet_id, stock_type):
        wallet = self._wallet_repository.load(wallet_id)
        if wallet is None:
            return WalletNotFound(wallet_id=wallet_id)
        wallet.remove_stock(stock_type)
        self._wallet_repository.save(wallet_id, wallet)


class GetWalletUseCase:
    def __init__(self, wallet_repository):
        self._wallet_repository = wallet_repository

    def get(self, wallet_id):
        wallet = self._wallet_repository.load(wallet_id)
        if wallet is None:
            return WalletNotFound(wallet_id=wallet_id)
        return wallet


class CalculateWalletValueUseCase:
    def __init__(self, wallet_repository, valuation_service):
        self._wallet_repository = wallet_repository
        self._valuation_service = valuation_service

    def calculate(self, wallet_id, currency):
        wallet = self._wallet_repository.load(wallet_id)
        if wallet is None:
            return WalletNotFound(wallet_id=wallet_id)
        return self._valuation_service.value(wallet, currency)
