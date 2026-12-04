from django.urls import path

from market import views

urlpatterns = [
    path('stocks', views.stocks, name='stocks'),
    path('candles', views.candles, name='candles'),
]
