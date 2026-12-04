from django.db import models


class Stock(models.Model):
    """One company in the Nifty 50, loaded from the official niftyindices.com list."""

    symbol = models.CharField(max_length=32, unique=True)  # NSE symbol, e.g. RELIANCE
    name = models.CharField(max_length=200)
    sector = models.CharField(max_length=100)  # "Industry" column in the official CSV
    # First date we have a candle for. Not every stock has five years (section 5 of PLAN.md).
    history_start = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'stocks'
        ordering = ['symbol']

    def __str__(self):
        return self.symbol

    @property
    def yahoo_ticker(self):
        return f'{self.symbol}.NS'


class Candle(models.Model):
    """One trading day for one stock. Prices are split-corrected (not dividend-adjusted)."""

    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name='candles')
    date = models.DateField()
    open = models.DecimalField(max_digits=14, decimal_places=4)
    high = models.DecimalField(max_digits=14, decimal_places=4)
    low = models.DecimalField(max_digits=14, decimal_places=4)
    close = models.DecimalField(max_digits=14, decimal_places=4)
    volume = models.BigIntegerField()

    class Meta:
        db_table = 'candles'
        ordering = ['stock', 'date']
        constraints = [
            models.UniqueConstraint(fields=['stock', 'date'], name='candle_unique_stock_date'),
        ]

    def __str__(self):
        return f'{self.stock.symbol} {self.date}'
