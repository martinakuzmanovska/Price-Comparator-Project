from django.urls import path
from . import views
from .views import phone_details_view

urlpatterns = [
    path('api', views.api_endpoint, name='api_endpoint'),
    path('frontend', views.frontend_view, name='frontend'),
    path('phone-details.html', phone_details_view, name='phone-details'),
]