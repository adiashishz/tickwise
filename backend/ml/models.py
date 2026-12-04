from django.db import models

from market.models import Stock


class Feature(models.Model):
    """Model inputs for one stock on one day, plus the answer we want to predict.

    Built from `candles` by `manage.py build_features`; see ml/features.py for
    exactly which days each column reads.
    """

    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name='features')
    date = models.DateField()

    # Inputs (known at this day's close)
    ret_1 = models.FloatField()
    ret_5 = models.FloatField()
    ret_20 = models.FloatField()
    vol_5 = models.FloatField()
    vol_20 = models.FloatField()
    volume_ratio = models.FloatField()
    range_ratio = models.FloatField()
    day_of_week = models.SmallIntegerField()

    # Yardsticks
    usual_move = models.FloatField()  # average |daily return| over the last 20 days
    today_big = models.BooleanField()  # was today's move bigger than the previous 20 days' usual?

    # Answer (looks at the next trading day). Null on the latest day.
    next_date = models.DateField(null=True)
    next_move = models.FloatField(null=True)  # |return| on next_date
    target = models.BooleanField(null=True)  # next_move > usual_move

    class Meta:
        db_table = 'features'
        ordering = ['stock', 'date']
        constraints = [
            models.UniqueConstraint(fields=['stock', 'date'], name='feature_unique_stock_date'),
        ]

    def __str__(self):
        return f'{self.stock.symbol} {self.date}'


class Prediction(models.Model):
    """What the model said about the trading day AFTER `date`, kept so it can be checked later."""

    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name='predictions')
    date = models.DateField()  # the day whose close the call was made at
    probability = models.FloatField()  # chance tomorrow's move beats the usual move
    level = models.SmallIntegerField()  # 0 quiet, 1 small chance, 2 possible, 3 likely
    model_version = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'predictions'
        ordering = ['stock', '-date']
        constraints = [
            models.UniqueConstraint(fields=['stock', 'date', 'model_version'],
                                    name='prediction_unique_stock_date_version'),
        ]

    def __str__(self):
        return f'{self.stock.symbol} {self.date} p={self.probability:.2f} ({self.model_version})'
