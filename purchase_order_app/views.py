from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.core.paginator import Paginator
from rest_framework import status

from inventory.models import RawMaterialCoilApproval
from .models import POItemList, PurchaseOrder
from rest_framework.decorators import api_view, permission_classes

class FetchPurchaseOrdersView(APIView):
    permission_classes = (IsAuthenticated,)
    
    def get(self, request):
        try:
            page_number = request.GET.get('page', 1)
            
            # Evaluate inner query first by converting to list
            approved_po_ids = list(RawMaterialCoilApproval.objects.using('default').filter(
                is_approved=True,
                approval_type='check_in'
            ).values_list('po_id', flat=True).distinct())
            
            # Use evaluated list for filtering POs
            purchase_orders = (
                PurchaseOrder.objects
                .using('nopa_db')
                .filter(pk__in=approved_po_ids)
                .order_by('-created_at')
            )

            
            if not purchase_orders.exists():
                return Response({
                    "success": False,
                    "status": 404,
                    "message": "No purchase orders found with approved check-ins"
                }, status=status.HTTP_404_NOT_FOUND)

            paginator = Paginator(purchase_orders, 30)
            
            try:
                current_page = paginator.get_page(page_number)
            except:
                return Response({
                    "success": False,
                    "status": 200,
                    "message": "Invalid page number"
                }, status=status.HTTP_200_OK)
            
            data = []
            for po in current_page:
                po_data = {
                    "id": po.id,
                    "po_no": po.po_no,
                    "purchaser": po.purchaser.name if po.purchaser else None,
                    "supplier": po.supplier.name if po.supplier else None,
                    "total_amount": str(po.total_amount),
                    "status": dict(PurchaseOrder.STATUS_CHOICES)[po.status],
                    "is_approved": po.is_approved,
                    "created_at": po.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "portal_source": po.portal_source
                }
                data.append(po_data)
                
            return Response({
                "success": True,
                "status": 200,
                "message": "Purchase orders with approved check-ins fetched successfully",
                "data": data,
                "total_pages": paginator.num_pages,
                "current_page": int(page_number),
                "total_items": paginator.count
            }, status=status.HTTP_200_OK)

        except Exception as e:
            print(e)
            return Response({
                "success": False,
                "status": 500,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class CheckedInItemsByPOView(APIView):
    def get(self, request):
        po_id = request.GET.get('po_id')
        try:
            # First get and evaluate POItemList ids
            po_item_lists = list(POItemList.objects.using('nopa_db').filter(po_id=po_id).values_list('id', flat=True))

            # Then use the evaluated list for filtering approvals
            approved_checkins = RawMaterialCoilApproval.objects.filter(
                po_item_list__in=po_item_lists,
                is_approved=True,
                is_active=False,
                approval_type='check_in'
            ).select_related('raw_material', 'coil')

            response_data = []
            for approval in approved_checkins:
                item_data = {
                    'approval_id': approval.id,
                    'quantity_approved': approval.quantity_approved,
                    'invoice_number': approval.invoice_number,
                    'remarks': approval.remarks,
                    'created_at': approval.created_at
                }

                if approval.raw_material:
                    item_data.update({
                        'item_type': 'raw_material',
                        'item_id': approval.raw_material.id,
                        'item_name': approval.raw_material.item.name,
                        'item_description': approval.raw_material.item.description,
                        'price': approval.raw_material.price
                    })
                elif approval.coil:
                    item_data.update({
                        'item_type': 'coil',
                        'item_id': approval.coil.id,
                        'weight': approval.coil.weight,
                        'item_name': approval.coil.item.name,
                        'item_description': approval.coil.item.description,
                        'slit_size': approval.coil.slit_size
                    })

                response_data.append(item_data)

            if not response_data:
                return Response({
                    "success": False,
                    "message": f"No checked-in items found for PO {po_id}"
                }, status=status.HTTP_404_NOT_FOUND)

            return Response({
                "success": True,
                "data": response_data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
@api_view(['GET'])  # Specify that this is a GET request
@permission_classes([IsAuthenticated])  # Require authentication
def test_write_operation(request):
    try:
        # Attempt to create a new PurchaseOrder instance
        po = PurchaseOrder(po_no='TEST-PO-001', payment_terms='Net 30', total_amount=100.00)
        po.save()  # This should raise an exception

        return HttpResponse("Write operation succeeded (this should not happen!)")

    except Exception as e:
        # Catch any exception that occurs during the write operation
        return HttpResponse(f"Write operation failed: {type(e).__name__} - {str(e)}")