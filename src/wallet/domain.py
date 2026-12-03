"""Domain model of the Wallet Valuation context."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Stock:
    quantity: int
    stock_type: str


class InvalidQuantityError(ValueError):
    """Raised when a stock quantity is zero or negative."""


class RateProviderError(Exception):
    """Raised when the external rate provider fails or returns unusable data."""


class Wallet:
    def __init__(self, stocks):
        self.stocks = list(stocks)

    def add_stock(self, stock):
        if stock.quantity <= 0:
            raise InvalidQuantityError(
                f"Quantity must be greater than zero, got {stock.quantity}"
            )
        for index, existing in enumerate(self.stocks):
            if existing.stock_type == stock.stock_type:
                self.stocks[index] = Stock(
                    existing.quantity + stock.quantity, existing.stock_type
                )
                return
        self.stocks.append(stock)

    def set_stock_quantity(self, stock_type, quantity):
        if quantity <= 0:
            raise InvalidQuantityError(
                f"Quantity must be greater than zero, got {quantity}"
            )
        for index, existing in enumerate(self.stocks):
            if existing.stock_type == stock_type:
                self.stocks[index] = Stock(quantity, stock_type)
                return

    def remove_stock(self, stock_type):
        self.stocks = [stock for stock in self.stocks if stock.stock_type != stock_type]
