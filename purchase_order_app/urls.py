from django.urls import path

from purchase_order_app import views
from .views import CheckedInItemsByPOView, FetchPurchaseOrdersView

urlpatterns = [
    path('fetch-all-purchase-orders/', FetchPurchaseOrdersView.as_view(), name='fetch-purchase-orders'),
    path('test-write/', views.test_write_operation, name='test_write'),
    path('checkins/', CheckedInItemsByPOView.as_view(), name='po-checkins'),
]
