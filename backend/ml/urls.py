from django.urls import path

from ml import views

urlpatterns = [
    path('predictions', views.predictions, name='predictions'),
]
