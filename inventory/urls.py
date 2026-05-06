from django.urls import path
from inventory import views
from inventory.views import DashboardInventoryActivityView, FetchApprovalDetails, ApproveRawMaterialCoilView, PostPOApprovals, ItemStockHistoryView, POBasedRawMaterialsView, SimpleStockOutView

urlpatterns = [
    path('fetch-po-raw-materials/', POBasedRawMaterialsView.as_view(), name='po-raw-materials'),
    path('bulk-raw-material-coil-approval/', PostPOApprovals.as_view(), name='bulk-raw-material-coil-approval'),
    path('search/<str:model_type>/', views.search_inventory, name='search-inventory'),
    path('fetch-approvals/<str:approval_type>/', views.pending_approval_pos, name='pending-approvals'),
    path('approval-details/po/', FetchApprovalDetails.as_view(), name='get_approval_items_by_po'),
    path('approve-raw-material-coil/', ApproveRawMaterialCoilView.as_view(), name='approve-raw-material-coil'),
    path('simple-stock-out/', SimpleStockOutView.as_view(), name='approve-raw-material-coil'),
    path('stock-history/<str:model_type>/', ItemStockHistoryView.as_view(), name='get-stock-history'),
    path('dashboard/', DashboardInventoryActivityView.as_view(), name='admin-dashboard'),
    path('create-product/', views.ProductCreateView.as_view(), name='create-product'), 
    path('stock-in-script/', views.BulkImportView.as_view(), name='stock-in-script'),
    path('first-stock-in-fix/', views.RawMaterialSheetHistoryFixView.as_view(), name='stock-out-script'),
    path('update-sheet-product-weights-script/', views.UpdateSheetWeightsView.as_view(), name='update-sheet-product-weights-script'),
    path('update-stats/', views.UpdateInventoryStatsView.as_view(), name='update_inventory_stats'),
    path('resources/<str:resource_type>/', views.CategoryProjectResourceView.as_view(), name='resource-list'),
    path('product/checkout/', views.ProductCheckoutView.as_view(), name='product-checkout'),
]
