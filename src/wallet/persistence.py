"""DynamoDB adapter for the WalletRepository port."""

from wallet.domain import Stock, Wallet


class DynamoDbWalletRepository:
    """Persists wallets in a DynamoDB table with items keyed by WALLET#<id>."""

    def __init__(self, table):
        self._table = table

    @staticmethod
    def _pk(wallet_id):
        return f"WALLET#{wallet_id}"

    def save(self, wallet_id, wallet):
        self._table.put_item(
            Item={
                "pk": self._pk(wallet_id),
                "stocks": [
                    {"stockType": stock.stock_type, "quantity": stock.quantity}
                    for stock in wallet.stocks
                ],
            }
        )

    def load(self, wallet_id):
        response = self._table.get_item(Key={"pk": self._pk(wallet_id)})
        item = response.get("Item")
        if item is None:
            return None
        return Wallet(
            [
                Stock(int(stock["quantity"]), stock["stockType"])
                for stock in item["stocks"]
            ]
        )
