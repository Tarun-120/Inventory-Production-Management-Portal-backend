from datetime import timedelta
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q, F, Value, CharField, Sum
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone


from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from accounts.models import User
from inventory.models import Coil, CoilStockHistory, Product, ProductStockHistory, RawMaterial, ProductCategory, Project, ProductCategoryProject, RawMaterialCoilApproval, RawMaterialStockHistory
from inventory.utils import convert_units
from master.models import Unit
from process.models import ProcessSequence, ProcessStep
from purchase_order_app.models import POItemList, PurchaseOrder
import math



# Add this helper function at the top
def clean_float_value(value):
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return 0.0
    return value
#search and fetch api for all coil products and raw materials and the combined data
@csrf_exempt
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def search_inventory(request, model_type):
    try:
        search_query = request.GET.get('q', '')
        page = request.GET.get('page', '1')
        is_dropdown = request.GET.get('is_dropdown', 'false') == 'true'
        per_page = 30
        target_weight_unit = Unit.objects.filter(Q(symbol__icontains='kg')).first()
        try:
            page = int(page)
            if page < 1:
                raise ValueError
        except ValueError:
            return Response({
                "success": False,
                "status": 400,
                "message": "Invalid page number"
            }, status=status.HTTP_400_BAD_REQUEST)

        valid_types = ['inventory', 'coils', 'products', 'raw_materials', 'scrap']
        if model_type not in valid_types:
            return Response({
                "success": False,
                "status": 400,
                "message": f"Invalid model type. Must be one of: {', '.join(valid_types)}"
            }, status=status.HTTP_400_BAD_REQUEST)

        if model_type == 'inventory':
            coils = Coil.objects.filter(
                Q(coil_name__icontains=search_query) |
                Q(coil_description__icontains=search_query) |
                Q(slit_size__icontains=search_query) |
                Q(thickness__icontains=search_query)
            )
            
            coil_data = []
            for coil in coils:
                converted_total_weight,success,message =convert_units(coil.total_weight,coil.weight_unit.id,target_weight_unit.id)
                converted_used_weight,success,message =convert_units(coil.used_weight,coil.weight_unit.id,target_weight_unit.id)
                converted_scrap_weight, success, message = convert_units(coil.total_scrap_weight, coil.weight_unit.id, target_weight_unit.id)
                coil_dict = {
                    'id': coil.id,
                    'total_weight': str(round(clean_float_value(converted_total_weight),3))+" "+target_weight_unit.symbol,
                    'used_weiround(ght': str(round(clean_float_value(converted_used_weight),3))+" "+target_weight_unit.symbol,
                    'slit_size': clean_float_value(coil.slit_size),
                    'thickness': clean_float_value(coil.thickness),
                    'created_at': coil.created_at,
                    'item_name': coil.coil_name,
                    'item_description': coil.coil_description,
                    'total_quantity': clean_float_value(coil.total_count),
                    'used_quantity': clean_float_value(coil.used_count),
                    'total_scrap_quantity': clean_float_value(coil.total_scrap_quantity),
                    'total_scrap_weight': str(round(clean_float_value(converted_scrap_weight), 3)) + " " + target_weight_unit.symbol,
                    'model_type': 'coil'
                }
                coil_data.append(coil_dict)

            products = Product.objects.filter(
                Q(product_name__icontains=search_query) |
                Q(product_description__icontains=search_query) |
                Q(blank_size__icontains=search_query) |
                Q(thickness__icontains=search_query) |
                Q(slit_size__icontains=search_query)
            )

            product_data = []
            for product in products:
                converted_total_weight,success,message =convert_units(product.total_weight,product.weight_unit.id,target_weight_unit.id)
                converted_used_weight,success,message =convert_units(product.used_weight,product.weight_unit.id,target_weight_unit.id)
                product_dict = {
                    'id': product.id,
                    'item_name': product.product_name,
                    'item_description': product.product_description,
                    'thickness': clean_float_value(product.thickness),
                    'slit_size': clean_float_value(product.slit_size),
                    'blank_size': clean_float_value(product.blank_size),
                    'created_at': product.created_at,
                    'total_quantity': clean_float_value(product.total_quantity),
                    'out_quantity': clean_float_value(product.out_quantity),
                    'total_weight': str(round(clean_float_value(converted_total_weight),3))+ ' ' + target_weight_unit.symbol,
                    'used_weight': str(round(clean_float_value(converted_used_weight),3))+ ' ' + target_weight_unit.symbol,
                    'model_type': 'product'
                }
                product_data.append(product_dict)

            raw_materials = RawMaterial.objects.filter(
                Q(raw_material_name__icontains=search_query) |
                Q(raw_material_description__icontains=search_query) |
                Q(thickness__icontains=search_query) |
                Q(slit_size__icontains=search_query) |
                Q(blank_size__icontains=search_query)
            )
            
            raw_material_data = []
            for raw_material in raw_materials:
                converted_total_weight,success,message =convert_units(raw_material.total_weight,raw_material.weight_unit.id,target_weight_unit.id)
                converted_used_weight,success,message =convert_units(raw_material.used_weight,raw_material.weight_unit.id,target_weight_unit.id)
                converted_scrap_weight, success, message = convert_units(raw_material.total_scrap_weight, raw_material.weight_unit.id, target_weight_unit.id)
                raw_material_dict = {
                    'id': raw_material.id,
                    'item_name': raw_material.raw_material_name,
                    'item_description': raw_material.raw_material_description,
                    'thickness': clean_float_value(raw_material.coil.thickness if raw_material.coil else raw_material.thickness),
                    'slit_size': clean_float_value(raw_material.coil.slit_size if raw_material.coil else raw_material.slit_size),
                    'blank_size': clean_float_value(raw_material.blank_size),
                    'coil_id': raw_material.coil_id,
                    'created_at': raw_material.created_at,
                    'total_quantity': clean_float_value(raw_material.total_quantity),
                    'used_quantity': clean_float_value(raw_material.used_quantity),
                    'total_weight': str(round(clean_float_value(converted_total_weight),3))+" "+target_weight_unit.symbol,
                    'used_weight': str(round(clean_float_value(converted_used_weight),3))+" "+target_weight_unit.symbol,
                    'coil_name': raw_material.coil.coil_name if raw_material.coil else None,
                    'total_scrap_quantity': clean_float_value(raw_material.total_scrap_quantity),
                    'total_scrap_weight': str(round(clean_float_value(converted_scrap_weight), 3)) + " " + target_weight_unit.symbol,
                    'model_type': 'raw_material'
                }
                raw_material_data.append(raw_material_dict)

            combined_data = coil_data + product_data + raw_material_data
            paginator = Paginator(combined_data, per_page)

            if page > paginator.num_pages:
                return Response({
                    "success": False,
                    "status": 404,
                    "message": f"Page {page} does not exist. Total pages: {paginator.num_pages}"
                }, status=status.HTTP_404_NOT_FOUND)

            page_data = paginator.get_page(page)

            return Response({
                "success": True,
                "status": 200,
                "message": "Data fetched successfully",
                "data": {
                    'total_count': len(combined_data),
                    'total_pages': paginator.num_pages,
                    'current_page': page,
                    'results': list(page_data)
                }
            }, status=status.HTTP_200_OK)

        if model_type == 'scrap':
            # Get coils with scrap quantities
            coils = Coil.objects.filter(
                Q(total_scrap_quantity__gt=0) | Q(total_scrap_weight__gt=0)
            )
            
            if search_query:
                coils = coils.filter(
                    Q(coil_name__icontains=search_query) |
                    Q(coil_description__icontains=search_query) |
                    Q(slit_size__icontains=search_query) |
                    Q(thickness__icontains=search_query)
                )
            
            coil_data = []
            for coil in coils:
                converted_total_weight, success, message = convert_units(coil.total_weight, coil.weight_unit.id, target_weight_unit.id)
                converted_scrap_weight, success, message = convert_units(coil.total_scrap_weight, coil.weight_unit.id, target_weight_unit.id)
                
                coil_dict = {
                    'id': coil.id,
                    'item_name': coil.coil_name,
                    'item_description': coil.coil_description,
                    'slit_size': clean_float_value(coil.slit_size),
                    'thickness': clean_float_value(coil.thickness),
                    'created_at': coil.created_at,
                    'total_quantity': clean_float_value(coil.total_count),
                    'total_weight': str(round(clean_float_value(converted_total_weight), 3)) + " " + target_weight_unit.symbol,
                    'total_scrap_quantity': clean_float_value(coil.total_scrap_quantity),
                    'total_scrap_weight': str(round(clean_float_value(converted_scrap_weight), 3)) + " " + target_weight_unit.symbol,
                    'model_type': 'coil'
                }
                coil_data.append(coil_dict)

            # Get raw materials with scrap quantities
            raw_materials = RawMaterial.objects.filter(
                Q(total_scrap_quantity__gt=0) | Q(total_scrap_weight__gt=0)
            )
            
            if search_query:
                raw_materials = raw_materials.filter(
                    Q(raw_material_name__icontains=search_query) |
                    Q(raw_material_description__icontains=search_query) |
                    Q(thickness__icontains=search_query) |
                    Q(slit_size__icontains=search_query) |
                    Q(blank_size__icontains=search_query)
                )
            
            raw_material_data = []
            for raw_material in raw_materials:
                converted_total_weight, success, message = convert_units(raw_material.total_weight, raw_material.weight_unit.id, target_weight_unit.id)
                converted_scrap_weight, success, message = convert_units(raw_material.total_scrap_weight, raw_material.weight_unit.id, target_weight_unit.id)
                
                raw_material_dict = {
                    'id': raw_material.id,
                    'item_name': raw_material.raw_material_name,
                    'item_description': raw_material.raw_material_description,
                    'thickness': clean_float_value(raw_material.coil.thickness if raw_material.coil else raw_material.thickness),
                    'slit_size': clean_float_value(raw_material.coil.slit_size if raw_material.coil else raw_material.slit_size),
                    'blank_size': clean_float_value(raw_material.blank_size),
                    'coil_id': raw_material.coil_id,
                    'created_at': raw_material.created_at,
                    'total_quantity': clean_float_value(raw_material.total_quantity),
                    'total_weight': str(round(clean_float_value(converted_total_weight), 3)) + " " + target_weight_unit.symbol,
                    'total_scrap_quantity': clean_float_value(raw_material.total_scrap_quantity),
                    'total_scrap_weight': str(round(clean_float_value(converted_scrap_weight), 3)) + " " + target_weight_unit.symbol,
                    'coil_name': raw_material.coil.coil_name if raw_material.coil else None,
                    'model_type': 'raw_material'
                }
                raw_material_data.append(raw_material_dict)

            # Combine scrap data from both sources
            combined_scrap_data = coil_data + raw_material_data
            
            if is_dropdown:
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Scrap data fetched successfully",
                    "data": combined_scrap_data
                }, status=status.HTTP_200_OK)
            else:
                paginator = Paginator(combined_scrap_data, per_page)
                if page > paginator.num_pages and paginator.num_pages > 0:
                    return Response({
                        "success": False,
                        "status": 404,
                        "message": f"Page {page} does not exist. Total pages: {paginator.num_pages}"
                    }, status=status.HTTP_404_NOT_FOUND)
                
                page_data = paginator.get_page(page)
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Scrap data fetched successfully",
                    "data": {
                        'total_count': len(combined_scrap_data),
                        'total_pages': paginator.num_pages,
                        'current_page': page,
                        'results': list(page_data)
                    }
                }, status=status.HTTP_200_OK)

        elif model_type == 'coils':
            coils = Coil.objects.filter(
                Q(coil_name__icontains=search_query) |
                Q(coil_description__icontains=search_query) |
                Q(slit_size__icontains=search_query) |
                Q(thickness__icontains=search_query)
            )
            
            coil_data = []
            for coil in coils:
                converted_total_weight, success, message = convert_units(coil.total_weight, coil.weight_unit.id, target_weight_unit.id)
                converted_used_weight, success, message = convert_units(coil.used_weight, coil.weight_unit.id, target_weight_unit.id)
                converted_scrap_weight, success, message = convert_units(coil.total_scrap_weight, coil.weight_unit.id, target_weight_unit.id)
                coil_dict = {
                    'id': coil.id,
                    'item_name': coil.coil_name,
                    'item_description': coil.coil_description,
                    'total_weight': str(round(clean_float_value(converted_total_weight), 3)) + " " + target_weight_unit.symbol,
                    'used_weight': str(round(clean_float_value(converted_used_weight), 3)) + " " + target_weight_unit.symbol,
                    'slit_size': clean_float_value(coil.slit_size),
                    'thickness': clean_float_value(coil.thickness),
                    'created_at': coil.created_at,
                    'total_quantity': clean_float_value(coil.total_count),
                    'used_quantity': clean_float_value(coil.used_count),
                    'total_scrap_quantity': clean_float_value(coil.total_scrap_quantity),
                    'total_scrap_weight': str(round(clean_float_value(converted_scrap_weight), 3)) + " " + target_weight_unit.symbol,
                    'model_type': 'coil'
                }
                coil_data.append(coil_dict)
            if is_dropdown:
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Coils data fetched successfully",
                    "data": coil_data
                }, status=status.HTTP_200_OK)
                
            else:
                paginator = Paginator(coil_data, per_page)
                if page > paginator.num_pages:
                    return Response({
                        "success": False,
                        "status": 404,
                        "message": f"Page {page} does not exist. Total pages: {paginator.num_pages}"
                    }, status=status.HTTP_404_NOT_FOUND)
                else:
                    page_data = paginator.get_page(page)

                    return Response({
                        "success": True,
                        "status": 200,
                        "message": "Data fetched successfully",
                        "data": {
                            'total_count': len(coil_data),
                            'total_pages': paginator.num_pages,
                            'current_page': page,
                            'results': list(page_data)
                        }
                    }, status=status.HTTP_200_OK)

        elif model_type == 'products':
            base_query = Q(product_name__icontains=search_query) | \
                        Q(product_description__icontains=search_query) | \
                        Q(blank_size__icontains=search_query) | \
                        Q(thickness__icontains=search_query) | \
                        Q(slit_size__icontains=search_query)
            
            raw_material_id = request.GET.get('raw_material_id')
            coil_id = request.GET.get('coil_id')
            product_category_id = request.GET.get('product_category_id')
            project_id = request.GET.get('project_id')
            product_category_project_id = request.GET.get('product_category_project_id')
            
            if raw_material_id:
                # Updated query to use StepInput model
                base_query = Q(process_sequences__steps__inputs__input_type='raw_material', 
                            process_sequences__steps__inputs__raw_material_id=raw_material_id)

            if coil_id:
                # Updated query to use StepInput model
                base_query = Q(process_sequences__steps__inputs__input_type='coil',
                            process_sequences__steps__inputs__coil_id=coil_id)
                                         
            if product_category_id:
                base_query &= Q(product_category_project__product_category_id=product_category_id)
                
            if project_id:
                base_query &= Q(product_category_project__project_id=project_id)
                
            if product_category_project_id:

                base_query &= Q(product_category_project_id=product_category_project_id)

            products = Product.objects.filter(base_query).distinct()

            product_data = []
            for product in products:
                converted_total_weight, success, message = convert_units(product.total_weight, product.weight_unit.id, target_weight_unit.id)
                converted_used_weight, success, message = convert_units(product.used_weight, product.weight_unit.id, target_weight_unit.id)
                
                # Create the product dictionary with basic info
                product_dict = {
                    'id': product.id,
                    'item_name': product.product_name,
                    'item_description': product.product_description,
                    'thickness': clean_float_value(product.thickness),
                    'slit_size': clean_float_value(product.slit_size),
                    'blank_size': clean_float_value(product.blank_size),
                    'created_at': product.created_at,
                    'total_quantity': clean_float_value(product.total_quantity),
                    'out_quantity': clean_float_value(product.out_quantity),
                    'total_weight': str(round(clean_float_value(converted_total_weight), 3)) + ' ' + target_weight_unit.symbol,
                    'used_weight': str(round(clean_float_value(converted_used_weight), 3)) + ' ' + target_weight_unit.symbol,
                    'model_type': 'product'
                }
                
                # Add category and project information if available
                if product.product_category_project:
                    product_dict['product_category'] = product.product_category_project.product_category.name
                    product_dict['project'] = product.product_category_project.project.name
                else:
                    product_dict['product_category'] = None
                    product_dict['project'] = None
                    
                product_data.append(product_dict)
            
            if is_dropdown:
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Products data fetched successfully",
                    "data": product_data
                }, status=status.HTTP_200_OK)
                
            else:
                paginator = Paginator(product_data, per_page)
                if page > paginator.num_pages:
                    return Response({
                        "success": False,
                        "status": 404,
                        "message": f"Page {page} does not exist. Total pages: {paginator.num_pages}"
                    }, status=status.HTTP_404_NOT_FOUND)
                else:
                    page_data = paginator.get_page(page)

                    return Response({
                        "success": True,
                        "status": 200,
                        "message": "Data fetched successfully",
                        "data": {
                            'total_count': len(product_data),
                            'total_pages': paginator.num_pages,
                            'current_page': page,
                            'results': list(page_data)
                        }
                    }, status=status.HTTP_200_OK)
        elif model_type == 'raw_materials':
            raw_materials = RawMaterial.objects.filter(
                Q(raw_material_name__icontains=search_query) |
                Q(raw_material_description__icontains=search_query) |
                Q(thickness__icontains=search_query) |
                Q(slit_size__icontains=search_query) |
                Q(blank_size__icontains=search_query)
            )
            
            raw_material_data = []
            for raw_material in raw_materials:
                converted_total_weight, success, message = convert_units(raw_material.total_weight, raw_material.weight_unit.id, target_weight_unit.id)
                converted_used_weight, success, message = convert_units(raw_material.used_weight, raw_material.weight_unit.id, target_weight_unit.id)
                converted_scrap_weight, success, message = convert_units(raw_material.total_scrap_weight, raw_material.weight_unit.id, target_weight_unit.id)
                raw_material_dict = {
                    'id': raw_material.id,
                    'item_name': raw_material.raw_material_name,
                    'item_description': raw_material.raw_material_description,
                    'thickness': clean_float_value(raw_material.coil.thickness if raw_material.coil else raw_material.thickness),
                    'slit_size': clean_float_value(raw_material.coil.slit_size if raw_material.coil else raw_material.slit_size),
                    'blank_size': clean_float_value(raw_material.blank_size),
                    'coil_id': raw_material.coil_id,
                    'created_at': raw_material.created_at,
                    'total_quantity': clean_float_value(raw_material.total_quantity),
                    'used_quantity': clean_float_value(raw_material.used_quantity),
                    'total_weight': str(round(clean_float_value(converted_total_weight), 3)) + " " + target_weight_unit.symbol,
                    'used_weight': str(round(clean_float_value(converted_used_weight), 3)) + " " + target_weight_unit.symbol,
                    'total_scrap_quantity': clean_float_value(raw_material.total_scrap_quantity),
                    'total_scrap_weight': str(round(clean_float_value(converted_scrap_weight), 3)) + " " + target_weight_unit.symbol,
                    'coil_name': raw_material.coil.coil_name if raw_material.coil else None,
                    'model_type': 'raw_material'
                }
                raw_material_data.append(raw_material_dict)
            if is_dropdown:        
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Raw Materials data fetched successfully",
                    "data": raw_material_data
                }, status=status.HTTP_200_OK)
            else:
                paginator = Paginator(raw_material_data, per_page)
                if page > paginator.num_pages:
                    return Response({
                        "success": False,
                        "status": 404,
                        "message": f"Page {page} does not exist. Total pages: {paginator.num_pages}"
                    }, status=status.HTTP_404_NOT_FOUND)
                else:
                    page_data = paginator.get_page(page)

                    return Response({
                        "success": True,
                        "status": 200,
                        "message": "Data fetched successfully",
                        "data": {
                            'total_count': len(raw_material_data),
                            'total_pages': paginator.num_pages,
                            'current_page': page,
                            'results': list(page_data)
                        }
                    }, status=status.HTTP_200_OK)

    except RawMaterial.DoesNotExist as e:
        print(f"An error occurred: {str(e)}")
        return Response({
            "success": False,
            "status": 500,
            "message": f"An error occurred: {str(e)}",
            "error_type": type(e).__name__
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#api to fetch all the pending approval po numbers in cards in name of a person
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def pending_approval_pos(request, approval_type):
    try:
        if approval_type not in ['check_in', 'check_out']:
            return Response({
                "success": False,
                "status": 400,
                "message": "Invalid approval type. Must be either 'check_in' or 'check_out'"
            }, status=status.HTTP_400_BAD_REQUEST)

        pending_approvals = RawMaterialCoilApproval.objects.filter(
            requested_to=request.user,
            is_approved=False,
            is_active=True,
            approval_type=approval_type
        ).select_related('created_by')

        # Group by po_id and requester combination
        grouped_approvals = {}
        for approval in pending_approvals:
            po_id = approval.po_id
            first_name = approval.created_by.first_name
            last_name = approval.created_by.last_name
            requested_by = f"{first_name} {last_name}".strip()
            requester_id = approval.created_by.id

            key = (po_id, requester_id)
            if key not in grouped_approvals:
                grouped_approvals[key] = {
                    'po_id': po_id,
                    'requested_by': requested_by,
                    'requester_id': requester_id
                }

        formatted_data = []
        for (po_id, _), data in grouped_approvals.items():
            if po_id is None:
                po_number = None
            else:
                try:
                    po = PurchaseOrder.objects.using('nopa_db').get(id=po_id)
                    po_number = po.po_no if po else None
                except PurchaseOrder.DoesNotExist:
                    po_number = None

            formatted_data.append({
                'po_id': po_id,
                'po_number': po_number,
                'requested_by': data['requested_by'],
                'requester_id': data['requester_id']
            })

        return Response({
            "success": True,
            "status": 200,
            "message": f"Pending {approval_type} PO numbers fetched successfully",
            "data": formatted_data
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({
            "success": False,
            "status": 500,
            "message": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
#api to fetch all the remaining coils and raw materials in a PO 
class POBasedRawMaterialsView(APIView):
    permission_classes = (IsAuthenticated,)
    def get(self, request):
        po_number = request.query_params.get('po_number').strip()
        
        if not po_number:
            return Response({
                "success": False,
                "status": 400,
                "message": "PO number is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            po = PurchaseOrder.objects.using('nopa_db').get(po_no=po_number)
            po_items = POItemList.objects.using('nopa_db').filter(
                po=po
            ).select_related('item')
            
            items_data = []
            for item in po_items:
                # Get approved quantities
                approved_qty = RawMaterialCoilApproval.objects.filter(
                    po_item_list=item.id,
                    is_approved=True,
                ).aggregate(total_approved=Sum('quantity_approved'))['total_approved'] or 0
                
                # Check for pending approvals
                pending_qty = RawMaterialCoilApproval.objects.filter(
                    po_item_list=item.id,
                    is_approved=False,
                    is_active=True,
                ).aggregate(total_requested=Sum('quantity_requested'))['total_requested'] or 0
                # print(item.quantity, approved_qty)
                # Only include item if it has remaining quantity AND no pending approvals
                remaining_qty = float(item.quantity) - float(approved_qty) -  float(pending_qty)
                # Inside the for loop after calculating remaining_qty
                if remaining_qty > 0:
                    # Get first existing approval to determine type
                    existing_approval = RawMaterialCoilApproval.objects.filter(
                        po_item_list=item.id
                    ).first()

                    approval_type = ''
                    item_id = ''
                    item_name = ''
                    if existing_approval:
                        if existing_approval.raw_material:
                            approval_type = 'raw_material'
                            item_id = int(existing_approval.raw_material.id)
                            item_name = existing_approval.raw_material.item.name
                        elif existing_approval.coil:
                            approval_type = 'coil'
                            item_id = int(existing_approval.coil.id)
                            item_name = existing_approval.coil.item.name

                    items_data.append({
                        'po_item_list_id': item.id,
                        'name': item.item.name,
                        'description': item.item.description,
                        'hsn_code': item.item.hsn_code,
                        'po_quantity': round(float(item.quantity),2),
                        'remaining_quantity': round(remaining_qty,2),
                        'unit_price': round(float(item.unit_price),2),
                        'tax_percent': round(float(item.tax_percent), 2),
                        'expected_delivery_date': item.expected_delivery_date,
                        'po_id': item.po.id,
                        'existing_material_type': approval_type,
                        'existing_material_id': item_id,
                        'existing_material_name': item_name
                    })
    
            if items_data:
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Raw materials fetched successfully",
                    "data": {
                        'po_number': po_number,
                        'po_status': po.status,
                        'items': items_data
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "success": False,
                    "status": 404,
                    "message": "All raw Materials for this PO Has been checked in or waiting for check-in Approval"
                }, status=status.HTTP_404_NOT_FOUND)
            
        except PurchaseOrder.DoesNotExist:
            return Response({
                "success": False,
                "status": 404,
                "message": "Purchase order not found"
            }, status=status.HTTP_404_NOT_FOUND)
            
        except Exception as e:
            return Response({
                "success": False,
                "status": 500,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#API to request Approvals to a person
class PostPOApprovals(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        requesting_user = request.user
        raw_materials_data = request.data.get('raw_materials', [])
        coils_data = request.data.get('coils', [])
        approval_type = request.data.get('approval_type')
        requested_to_id = request.data.get('requested_to')
        po_id = ''

        try:
            po_number = request.data.get('po_number')
            if not po_number:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": "PO number is required"
                }, status=status.HTTP_400_BAD_REQUEST)
            
            po_id = PurchaseOrder.objects.using('nopa_db').get(po_no=po_number).id

        except PurchaseOrder.DoesNotExist:
            return Response({
                "success": False,
                "status": 404,
                "message": "PO number not found"
            }, status=status.HTTP_404_NOT_FOUND)

        invoice_number = request.data.get('invoice_number')
        remarks = request.data.get('remarks')

        if(requesting_user.id == requested_to_id):
            return Response({
                "success": False,
                "status": 400,
                "message": "You cannot request approval for yourself"
            }, status=status.HTTP_400_BAD_REQUEST)

        errors = []
        created_approvals = []
        raw_materials_to_create = []
        coils_to_create = []

        try:
            requested_to = User.objects.get(id=requested_to_id)
            created_by = request.user

            for raw_material_data in raw_materials_data:
                try:
                    po_item_list_id = raw_material_data.get('po_item_list_id')
                    raw_material_name = raw_material_data.get('item_name')
                    raw_material_description = raw_material_data.get('description')
                    existing_raw_material_id = raw_material_data.get('id')
                    raw_material_price = raw_material_data.get('price')
                    quantity_requested = raw_material_data.get('quantity_requested')
                    weight_requested = raw_material_data.get('weight_requested')
                    existing_coil_id = raw_material_data.get('coil_id')
                    
                    # New fields for units
                    thickness_unit_id = raw_material_data.get('thickness_unit_id') if existing_coil_id is None or existing_coil_id == '' else None
                    slit_size_unit_id = raw_material_data.get('slit_size_unit_id') if existing_coil_id is None or existing_coil_id == '' else None
                    blank_size_unit_id = raw_material_data.get('blank_size_unit_id')
                    
                    # Existing measurements
                    raw_material_thickness = raw_material_data.get('thickness') if existing_coil_id is None or existing_coil_id == '' else None
                    raw_material_slit_size = raw_material_data.get('slit_size') if existing_coil_id is None or existing_coil_id == '' else None
                    blank_size = raw_material_data.get('blank_size')
                    # Add these in raw_material_data collection
                    quantity_unit_id = raw_material_data.get('quantity_requested_unit_id')
                    weight_unit_id = raw_material_data.get('weight_requested_unit_id')
                    quantity_requested_unit_id = raw_material_data.get('quantity_requested_unit_id')
                    weight_requested_unit_id = raw_material_data.get('weight_requested_unit_id')
                    raw_materials_to_create.append({
                        # Existing fields
                        'raw_material_name': raw_material_name,
                        'raw_material_description': raw_material_description,
                        'po_item_list_id': po_item_list_id,
                        'price': raw_material_price,
                        'id': existing_raw_material_id,
                        'quantity_requested': quantity_requested,
                        'coil_id': existing_coil_id,
                        'created_by': created_by,
                        "blank_size": blank_size,
                        "thickness": raw_material_thickness,
                        "slit_size": raw_material_slit_size,
                        "weight_requested": weight_requested,
                        # New unit fields
                        "thickness_unit_id": thickness_unit_id,
                        "slit_size_unit_id": slit_size_unit_id,
                        "blank_size_unit_id": blank_size_unit_id,
                        "quantity_unit_id": quantity_unit_id,
                        "weight_unit_id": weight_unit_id,
                        "quantity_requested_unit_id": quantity_requested_unit_id, 
                        "weight_requested_unit_id": weight_requested_unit_id
                    })

                except Exception as e:
                    errors.append(str(e))

            for coil_data in coils_data:
                try:
                    # Existing fields remain the same
                    po_item_list_id = coil_data.get('po_item_list_id')
                    coil_name = coil_data.get('item_name')
                    coil_description = coil_data.get('description')
                    existing_coil_id = coil_data.get('id')
                    coil_price = coil_data.get('price')
                    quantity_requested = coil_data.get('quantity_requested')
                    coil_slit_size = coil_data.get('slit_size')
                    coil_thickness = coil_data.get('thickness')
                    weight_requested = coil_data.get('weight_requested')
                    quantity_unit_id = coil_data.get('quantity_unit_id')
                    weight_unit_id = coil_data.get('weight_unit_id')
                    quantity_requested_unit_id = coil_data.get('quantity_requested_unit_id')
                    weight_requested_unit_id = coil_data.get('weight_requested_unit_id')
                    
                    # New unit fields
                    thickness_unit_id = coil_data.get('thickness_unit_id')
                    slit_size_unit_id = coil_data.get('slit_size_unit_id')

                    coils_to_create.append({
                        # Existing fields
                        'coil_name': coil_name,
                        'coil_description': coil_description,
                        'po_item_list_id': po_item_list_id,
                        'price': coil_price,
                        'id': existing_coil_id,
                        'quantity_requested': quantity_requested,
                        "slit_size": coil_slit_size,
                        "thickness": coil_thickness,
                        'created_by': created_by,
                        "weight_requested": weight_requested,
                        # New unit fields
                        "thickness_unit_id": thickness_unit_id,
                        "slit_size_unit_id": slit_size_unit_id,
                        "quantity_unit_id": quantity_unit_id,
                        "weight_unit_id": weight_unit_id,
                        "quantity_requested_unit_id": quantity_requested_unit_id,
                        "weight_requested_unit_id": weight_requested_unit_id
                    })

                except Exception as e:
                    errors.append(str(e))
            print(coils_to_create)
            if errors:
                return Response({
                    "success": False,
                    "status": status.HTTP_400_BAD_REQUEST,
                    "message": "Validation errors occurred",
                    "errors": errors
                }, status=status.HTTP_400_BAD_REQUEST)

            with transaction.atomic():
                # Create or get raw materials
                for raw_material_data in raw_materials_to_create:
                    if raw_material_data['id']:
                        raw_material = RawMaterial.objects.get(id=raw_material_data['id'])
                    else:
                        coil = None
                        if raw_material_data['coil_id']:
                            coil = Coil.objects.get(id=raw_material_data['coil_id'])
                        
                        # Get unit instances
                        thickness_unit = Unit.objects.get(id=raw_material_data['thickness_unit_id'])
                        slit_size_unit = Unit.objects.get(id=raw_material_data['slit_size_unit_id'])
                        blank_size_unit = Unit.objects.get(id=raw_material_data['blank_size_unit_id'])
                        quantity_unit = Unit.objects.get(id=raw_material_data['quantity_unit_id'])
                        weight_unit = Unit.objects.get(symbol='T')
                        
                        # For Raw Materials
                        raw_material, created = RawMaterial.objects.get_or_create(
                            raw_material_name=raw_material_data['raw_material_name'],
                            slit_size=raw_material_data['slit_size'],
                            thickness=raw_material_data['thickness'],
                            blank_size=raw_material_data['blank_size'],
                            defaults={
                                'raw_material_description': raw_material_data['raw_material_description'],
                                'coil': coil,
                                'created_by': raw_material_data['created_by'],
                                'thickness_unit': thickness_unit,
                                'slit_size_unit': slit_size_unit,
                                'blank_size_unit': blank_size_unit,
                                'quantity_unit': quantity_unit,
                                'weight_unit': weight_unit
                            }
                        )

                    approval = RawMaterialCoilApproval(
                        raw_material=raw_material,
                        approval_type=approval_type,
                        quantity_requested=raw_material_data['quantity_requested'],
                        requested_to=requested_to,
                        po_item_list=raw_material_data['po_item_list_id'],
                        invoice_number=invoice_number,
                        price=raw_material_data['price'],
                        remarks=remarks,
                        coil=None,
                        created_by=created_by,
                        po_id=po_id,
                        weight_requested=raw_material_data['weight_requested'],
                        quantity_requested_unit_id=raw_material_data['quantity_requested_unit_id'],
                        weight_requested_unit_id=raw_material_data['weight_requested_unit_id']
                    )
                    created_approvals.append(approval)
                    print(approval.raw_material.id)

                # Create or get coils
                for coil_data in coils_to_create:
                    if coil_data['id']:
                        coil = Coil.objects.get(id=coil_data['id'])
                    else:
                        # Get unit instances
                        thickness_unit = Unit.objects.get(id=coil_data['thickness_unit_id'])
                        slit_size_unit = Unit.objects.get(id=coil_data['slit_size_unit_id'])
                        print(coil_data)
                        quantity_unit = Unit.objects.get(id=coil_data['quantity_unit_id'])
                        weight_unit = Unit.objects.get(symbol='T')
                        # For Coils
                        coil, created = Coil.objects.get_or_create(
                            coil_name=coil_data['coil_name'],
                            slit_size=coil_data['slit_size'],
                            thickness=coil_data['thickness'],
                            defaults={
                                'coil_description': coil_data['coil_description'],
                                'created_by': coil_data['created_by'],
                                'thickness_unit': thickness_unit,
                                'slit_size_unit': slit_size_unit,
                                'quantity_unit': quantity_unit,
                                'weight_unit': weight_unit
                            }
                        )

                    approval = RawMaterialCoilApproval(
                        coil=coil,
                        approval_type=approval_type,
                        price=coil_data['price'],
                        quantity_requested=coil_data['quantity_requested'],
                        requested_to=requested_to,
                        po_item_list=coil_data['po_item_list_id'],
                        invoice_number=invoice_number,
                        remarks=remarks,
                        raw_material=None,
                        created_by=created_by,
                        po_id=po_id,
                        weight_requested=coil_data['weight_requested'],
                        quantity_requested_unit_id=coil_data['quantity_unit_id'],
                        weight_requested_unit_id=coil_data['weight_unit_id']
                    )
                    created_approvals.append(approval)

                # Handle approvals
                for approval in created_approvals:
                    try:
                        query = Q(requested_to=approval.requested_to)
                        if approval.po_item_list:
                            query &= Q(po_item_list=approval.po_item_list)
                        if approval.po_id:
                            query &= Q(po_id=approval.po_id)
                        if approval.raw_material:
                            query &= Q(raw_material=approval.raw_material)
                        else:
                            query &= Q(coil=approval.coil)

                        existing = RawMaterialCoilApproval.objects.filter(query).exclude(pk=approval.pk).first()

                        if not existing:
                            approval.save()
                        elif existing is not None:
                            # First try with PO item list if it exists
                            if approval.po_item_list:
                                #this block of code increases the quantity of the existing approval if after checking the remaining quantity inside the poItemList
                                try:
                                    po_item_list = POItemList.objects.using('nopa_db').get(id=approval.po_item_list)
                                    po_quantity = round(float(po_item_list.quantity), 2)
                                    
                                    existing_approvals = RawMaterialCoilApproval.objects.filter(
                                        po_item_list=approval.po_item_list.id
                                    ).filter(
                                        Q(is_active=True) | Q(is_active=False, is_approved=True)
                                    )
                                    total_quantity = round(sum(
                                        float(ea.quantity_approved if ea.is_approved else ea.quantity_requested)
                                        for ea in existing_approvals
                                    ), 2)
                                    
                                    remaining_quantity = round(po_quantity - total_quantity, 2)
                                    requested_quantity = round(float(approval.quantity_requested), 2)
                                    
                                    if remaining_quantity >= requested_quantity:
                                        similar_approval = RawMaterialCoilApproval.objects.filter(
                                            requested_to=approval.requested_to,
                                            created_by=approval.created_by,
                                            po_item_list=approval.po_item_list,
                                            is_active=True
                                        ).filter(
                                            Q(raw_material=approval.raw_material) if approval.raw_material
                                            else Q(coil=approval.coil)
                                        ).first()
                                        
                                        if similar_approval:
                                            # Convert weight to target unit
                                            weight_approved_unit = approval.weight_requested_unit
                                            target_unit = similar_approval.weight_requested_unit
                                            
                                            if target_unit and weight_approved_unit.id != target_unit.id:
                                                if weight_approved_unit.base_unit:
                                                    if weight_approved_unit.is_base_unit_smaller:
                                                        base_weight = approval.weight_requested * weight_approved_unit.base_conversion_factor
                                                    else:
                                                        base_weight = approval.weight_requested / weight_approved_unit.base_conversion_factor
                                                    converted_weight = base_weight
                                                elif target_unit.base_unit:
                                                    base_weight = approval.weight_requested
                                                    if target_unit.is_base_unit_smaller:
                                                        converted_weight = base_weight / target_unit.base_conversion_factor
                                                    else:
                                                        converted_weight = base_weight * target_unit.base_conversion_factor
                                            else:
                                                converted_weight = approval.weight_requested

                                            similar_approval.quantity_requested += approval.quantity_requested
                                            similar_approval.weight_requested += converted_weight
                                            similar_approval.save()
                                        else:
                                            approval.save()
                                        continue
                                        
                                    po = PurchaseOrder.objects.using('nopa_db').get(id=po_item_list.po_id)
                                    po_number = po.po_no if po else "PO Not Found"
                                    
                                    raise ValidationError(
                                        f"Requested quantity {requested_quantity} exceeds remaining quantity {remaining_quantity} "
                                        f"for PO number {po_number}. Total approved/requested: {total_quantity}, PO quantity: {po_quantity}"
                                    )
                                    
                                except (AttributeError, POItemList.DoesNotExist, PurchaseOrder.DoesNotExist) as e:
                                    # If PO checks fail, fall back to simple approval matching
                                    #this block of code increases the quantity of the similar approval which does'nt come from the poItemList but just with a po_number
                                    similar_approval = RawMaterialCoilApproval.objects.filter(
                                        requested_to=approval.requested_to,
                                        created_by=approval.created_by,
                                        po_id = approval.po_id,
                                        is_active=True
                                    ).filter(
                                        Q(raw_material=approval.raw_material) if approval.raw_material
                                        else Q(coil=approval.coil)
                                    ).first()
                                    
                                    if similar_approval:
                                        # Convert weight to target unit
                                        weight_approved_unit = approval.weight_requested_unit
                                        target_unit = similar_approval.weight_requested_unit
                                        
                                        if target_unit and weight_approved_unit.id != target_unit.id:
                                            if weight_approved_unit.base_unit:
                                                if weight_approved_unit.is_base_unit_smaller:
                                                    base_weight = approval.weight_requested * weight_approved_unit.base_conversion_factor
                                                else:
                                                    base_weight = approval.weight_requested / weight_approved_unit.base_conversion_factor
                                                converted_weight = base_weight
                                            elif target_unit.base_unit:
                                                base_weight = approval.weight_requested
                                                if target_unit.is_base_unit_smaller:
                                                    converted_weight = base_weight / target_unit.base_conversion_factor
                                                else:
                                                    converted_weight = base_weight * target_unit.base_conversion_factor
                                        else:
                                            converted_weight = approval.weight_requested

                                        similar_approval.quantity_requested += approval.quantity_requested
                                        similar_approval.weight_requested += converted_weight
                                        similar_approval.save()
                                    else:
                                        approval.save()
                                    continue

                    except IntegrityError as e:
                        try:
                            po_item_list = approval.po_item_list
                            po_item_list = POItemList.objects.using('nopa_db').get(id=po_item_list)
                            po = PurchaseOrder.objects.using('nopa_db').get(id=po_item_list.po_id)
                            po_number = po.po_no if po else "PO Not Found"
                        except (AttributeError, POItemList.DoesNotExist, PurchaseOrder.DoesNotExist) as e:
                            po_number = "PO Not Found"

                        raise ValidationError(
                            f"Cannot create duplicate approval request for PO number {po_number} to {approval.requested_to.get_full_name()}. Details: {str(e)}"
                        )
            return Response({
                "success": True,
                "status": status.HTTP_201_CREATED,
                "message": "Requests created successfully",
                "data": {'approvals': [{'id': approval.id, 'raw_material': approval.raw_material_id, 'coil': approval.coil_id, 'approval_type': approval.approval_type, 'quantity_requested': approval.quantity_requested, 'requested_to': approval.requested_to_id, 'invoice_number': approval.invoice_number, 'remarks': approval.remarks} for approval in created_approvals]}
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            import traceback
            print("Error occurred in BulkRawMaterialCoilApprovalView:")
            print("Error type:", type(e).__name__)
            print("Error message:", str(e))
            print("Traceback:")
            traceback.print_exc()
            
            return Response({
                "success": False,
                "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": f"An error occurred: {str(e)}",
                "error_type": type(e).__name__,
                "traceback": traceback.format_exc()
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#api to give the Details of an approval card      
class FetchApprovalDetails(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        po_id = request.GET.get('po_id')
        requester_id = request.GET.get('requester_id')

        if not po_id or not requester_id:
            return Response({
                "success": False,
                "status": status.HTTP_400_BAD_REQUEST,
                "message": "PO id and Requester Id is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            filtered_approvals = RawMaterialCoilApproval.objects.filter(po_id=po_id,is_active=True,is_approved=False,created_by_id=requester_id)
            # filtered_approvals = []
            
            # for approval in approvals:
            #     try:
            #         po_item_list = POItemList.objects.using('nopa_db').get(id=approval.po_item_list)
            #         if po_item_list.po_id == int(po_id) and approval.is_active and not approval.is_approved and approval.created_by.id == int(requester_id):
            #             filtered_approvals.append(approval)
            #     except POItemList.DoesNotExist:
            #         continue

            po = PurchaseOrder.objects.using('nopa_db').get(id=po_id)
            results = []

            if not filtered_approvals:
                return Response({
                    "success": False,
                    "status": status.HTTP_404_NOT_FOUND,
                    "message": "No pending items for the requested PO"
                }, status=status.HTTP_404_NOT_FOUND)

            for approval in filtered_approvals:
                item_data = {
                    'approval_id': approval.id,
                    'approval_type': approval.approval_type,
                    'quantity_requested': approval.quantity_requested,
                    'quantity_approved': approval.quantity_approved,
                    'weight_requested': approval.weight_requested,
                    'weight_approved': approval.weight_approved,
                    'requested_to': approval.requested_to.id,
                    'is_approved': approval.is_approved,
                    'is_active': approval.is_active,
                    'po_number': po.po_no,
                    'po_id': approval.po_id,
                    'po_item_list': approval.po_item_list,
                    'invoice_number': approval.invoice_number,
                    'created_at': approval.created_at,
                    'created_by': approval.created_by.id,
                    'price': approval.price,
                    'remarks': approval.remarks
                }

                # Add unit information
                if approval.quantity_requested_unit:
                    item_data['quantity_requested_unit'] = {
                        'id': approval.quantity_requested_unit.id,
                        'name': approval.quantity_requested_unit.name,
                        'symbol': approval.quantity_requested_unit.symbol,
                        'type': approval.quantity_requested_unit.type
                    }

                if approval.weight_requested_unit:
                    item_data['weight_requested_unit'] = {
                        'id': approval.weight_requested_unit.id,
                        'name': approval.weight_requested_unit.name,
                        'symbol': approval.weight_requested_unit.symbol,
                        'type': approval.weight_requested_unit.type
                    }

                if approval.raw_material:
                    raw_material = approval.raw_material
                    coil = raw_material.coil

                    item_data.update({
                        'item_type': 'raw_material',
                        'item_name': raw_material.raw_material_name,
                        'item_description': raw_material.raw_material_description,
                        'raw_material_price': approval.price,
                        'raw_material_total_quantity': raw_material.total_quantity,
                        'raw_material_used_quantity': raw_material.used_quantity,
                        'blank_size': raw_material.blank_size,
                        'coil_id': coil.id if coil else None,
                        'thickness': coil.thickness if coil else raw_material.thickness,
                        'slit_size': coil.slit_size if coil else raw_material.slit_size
                    })

                    # Add units for raw material
                    if coil:
                        item_data.update({
                            'thickness_unit': {
                                'id': coil.thickness_unit.id,
                                'name': coil.thickness_unit.name,
                                'symbol': coil.thickness_unit.symbol,
                                'type': coil.thickness_unit.type
                            } if coil.thickness_unit else None,
                            'slit_size_unit': {
                                'id': coil.slit_size_unit.id,
                                'name': coil.slit_size_unit.name,
                                'symbol': coil.slit_size_unit.symbol,
                                'type': coil.slit_size_unit.type
                            } if coil.slit_size_unit else None
                        })
                    else:
                        item_data.update({
                            'thickness_unit': {
                                'id': raw_material.thickness_unit.id,
                                'name': raw_material.thickness_unit.name,
                                'symbol': raw_material.thickness_unit.symbol,
                                'type': raw_material.thickness_unit.type
                            } if raw_material.thickness_unit else None,
                            'slit_size_unit': {
                                'id': raw_material.slit_size_unit.id,
                                'name': raw_material.slit_size_unit.name,
                                'symbol': raw_material.slit_size_unit.symbol,
                                'type': raw_material.slit_size_unit.type
                            } if raw_material.slit_size_unit else None
                        })

                    item_data['blank_size_unit'] = {
                        'id': raw_material.blank_size_unit.id,
                        'name': raw_material.blank_size_unit.name,
                        'symbol': raw_material.blank_size_unit.symbol,
                        'type': raw_material.blank_size_unit.type
                    } if raw_material.blank_size_unit else None

                elif approval.coil:
                    coil = approval.coil
                    item_data.update({
                        'item_type': 'coil',
                        'item_name': coil.coil_name,
                        'item_description': coil.coil_description,
                        'coil_price': approval.price,
                        'coil_total_count': coil.total_count,
                        'coil_used_count': coil.used_count,
                        'thickness': coil.thickness,
                        'slit_size': coil.slit_size,
                        'thickness_unit': {
                            'id': coil.thickness_unit.id,
                            'name': coil.thickness_unit.name,
                            'symbol': coil.thickness_unit.symbol,
                            'type': coil.thickness_unit.type
                        } if coil.thickness_unit else None,
                        'slit_size_unit': {
                            'id': coil.slit_size_unit.id,
                            'name': coil.slit_size_unit.name,
                            'symbol': coil.slit_size_unit.symbol,
                            'type': coil.slit_size_unit.type
                        } if coil.slit_size_unit else None
                    })

                results.append(item_data)

            return Response({
                "success": True,
                "status": status.HTTP_200_OK,
                "message": "Approval items fetched successfully",
                "data": {
                    "items": results,
                    "remarks": approval.remarks
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            print("error:", e)
            return Response({
                "success": False,
                "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#api to approve raw materials or reject them
class ApproveRawMaterialCoilView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        approvals_data = request.data.get('approved_entries', [])
        remarks = request.data.get('remarks', '')
        if not isinstance(approvals_data, list):
            return Response({
                "success": False,
                "message": "Expected an array of approval objects"
            }, status=status.HTTP_400_BAD_REQUEST)
            
        processed_approvals = []
        for approval_item in approvals_data:
            approval_id = approval_item.get('approval_id')
            quantity_approved = approval_item.get('quantity_approved')
            weight_approved = float(approval_item.get('weight_approved', 0))
            weight_approved_unit_id = approval_item.get('weight_approved_unit_id')
                
            #if item rejected
            if approval_item.get('is_rejected'): 
                approval = RawMaterialCoilApproval.objects.get(id=approval_id)
                if not approval.is_active and not approval.is_approved:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "Already Rejected",
                    })
                else:
                    approval.is_active = False
                    approval.remarks = approval_item.get('rejection_remarks', '')
                    approval.save()
                    processed_approvals.append({
                        "success": True,
                        "approval_id": approval_id,
                        "status": "Successfully Rejected",
                    })
                continue
            
            try:
                approval = RawMaterialCoilApproval.objects.get(id=approval_id)
                
                # Check if user is authorized to approve this approval
                if not approval.is_active:
                    processed_approvals.append({
                        'success': False,
                        'approval_id': approval_id,
                        'status': 'Approval Not Active'
                    })
                    continue
                    
                if request.user.id != approval.requested_to.id:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "failed",
                        "message": "You are not authorized to approve this approval."
                    })
                    continue
                    
                if approval.is_approved:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "failed",
                        "message": "This approval has already been approved."
                    })
                    continue

                # Convert weight to target unit (raw material or coil's weight unit)
                target_unit = None
                if approval.raw_material:
                    target_unit = approval.raw_material.weight_unit
                elif approval.coil:
                    target_unit = approval.coil.weight_unit
                
                # Use convert_units utility function
                converted_weight, success, error_message = convert_units(
                    weight_approved, 
                    weight_approved_unit_id, 
                    target_unit.id
                )

                if not success:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "failed",
                        "message": error_message or "Cannot convert between incompatible units"
                    })
                    continue

                # Convert requested weight to same unit for comparison
                requested_weight = approval.weight_requested
                requested_unit = approval.weight_requested_unit
                comparable_requested_weight, success, error_message = convert_units(
                    requested_weight,
                    requested_unit.id,
                    target_unit.id
                )
                
                if not success:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "failed",
                        "message": error_message or "Cannot compare weights with incompatible units"
                    })
                    continue

                # Now compare weights in same unit
                if converted_weight > comparable_requested_weight:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "failed",
                        "message": f"Weight approved exceeds requested weight"
                    })
                    continue

                
                # Check available quantity for checkouts
                if approval.approval_type == 'check_out':
                    if approval.raw_material:
                        available_quantity = approval.raw_material.total_quantity - approval.raw_material.used_quantity
                        if float(quantity_approved) > available_quantity:
                            processed_approvals.append({
                                "success": False,
                                "approval_id": approval_id,
                                "status": "failed",
                                "message": f"Insufficient quantity. Available: {available_quantity}, Requested: {quantity_approved}"
                            })
                            continue
                    elif approval.coil:
                        available_count = approval.coil.total_count - approval.coil.used_count
                        if int(quantity_approved) > available_count:
                            processed_approvals.append({
                                "success": False,
                                "approval_id": approval_id,
                                "status": "failed",
                                "message": f"Insufficient quantity. Available: {available_count}, Requested: {quantity_approved}"
                            })
                            continue
                
                # Check if quantity approved exceeds requested quantity
                if approval.quantity_requested < quantity_approved:
                    processed_approvals.append({
                        "success": False,
                        "approval_id": approval_id,
                        "status": "failed",
                        "message": f"Quantity approved exceeds requested quantity"
                    })
                    continue
                
                # request remarks
                checkin_request_remarks = approval.remarks
                
                # Update approval
                approval.is_approved = True
                approval.is_active = False
                approval.quantity_approved = quantity_approved
                approval.weight_approved = converted_weight
                approval.weight_approved_unit = target_unit
                approval.remarks = remarks
                approval.save()
                
                # Create history entry based on type
                if approval.raw_material:
                    RawMaterialStockHistory.objects.create(
                        raw_material=approval.raw_material,
                        history_type=approval.approval_type,
                        quantity=quantity_approved,
                        weight=converted_weight,
                        change_remarks=checkin_request_remarks,
                        created_by=approval.created_by
                    )
                    
                    approval.raw_material.save()
                    
                elif approval.coil:
                    history = CoilStockHistory.objects.create(
                        coil=approval.coil,
                        history_type=approval.approval_type,
                        quantity=quantity_approved,
                        weight=converted_weight,
                        change_remarks=approval.remarks,
                        created_by=request.user
                    )
                    approval.coil.save()
                
                processed_approvals.append({
                    "success": True,
                    "approval_id": approval_id,
                    "status": "Approved successfully"
                })
                
            except RawMaterialCoilApproval.DoesNotExist:
                processed_approvals.append({
                    "success": False,
                    "approval_id": approval_id,
                    "status": "failed",
                    "message": "Approval not found"
                })
                
            except User.DoesNotExist:
                processed_approvals.append({
                    "success": False,
                    "approval_id": approval_id,
                    "status": "failed", 
                    "message": "Requested user not found"
                })
                
            except Exception as e:
                processed_approvals.append({
                    "success": False,
                    "approval_id": approval_id,
                    "status": "failed",
                    "message": str(e)
                })
        
        return Response({
            "success": True,
            "message": "Approvals processed",
            "results": processed_approvals
        }, status=status.HTTP_200_OK)

#api to see all the history of a particular item
class ItemStockHistoryView(APIView):
    def get(self, request, model_type):
        item_id = request.GET.get('id')
        target_unit = Unit.objects.filter(Q(symbol__icontains='kg')).first()
        if not item_id:
            return Response({
                "success": False,
                "message": "id is required parameter"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            if model_type.lower() == 'rawmaterial':
                history = RawMaterialStockHistory.objects.filter(
                    raw_material_id=item_id
                ).select_related('raw_material', 'created_by').order_by('-history_date')
                
                data = []
                
                for h in history:
                    output_info = ''
                    if h.process_step:
                        # Try to get the first output associated with this process step
                        step_outputs = h.process_step.outputs.all()
                        if step_outputs.exists():
                            first_output = step_outputs.first()
                            if first_output.output_type == 'product' and first_output.product:
                                output_info = first_output.product.product_name
                            elif first_output.output_type == 'raw_material' and first_output.raw_material:
                                output_info = first_output.raw_material.raw_material_name
                            elif first_output.output_type == 'coil' and first_output.coil:
                                output_info = first_output.coil.coil_name
                    history_data = {
                        'history_type': h.history_type,
                        'created_by': f"{h.created_by.first_name} {h.created_by.last_name}",
                        'history_date': h.history_date,
                        'remarks': h.change_remarks,
                        'for_sequence': h.process_step.sequence.name if h.process_step else '',
                        'for_process_step': h.process_step.name if h.process_step else '',
                        'for_output': output_info,
                    }
                    
                    #getting the output history
                    if h.process_step is not None and h.history_type == 'check_out':
                        output = h.process_step.outputs.first()
                        if output.output_type == 'product':
                            output_history = ProductStockHistory.objects.get(linked_raw_material_checkout = h)
                            output_converted_weight,_,_ = convert_units(output_history.weight, output_history.product.weight_unit.id, target_unit.id)
                            output_converted_weight = round(output_converted_weight, 3)
                            # print(output_history.checkin_scrap_weight, output_history.product.weight_unit.id, target_unit.id)
                            output_converted_scrap_weight,success,message = convert_units(output_history.checkin_scrap_weight, output_history.product.weight_unit.id, target_unit.id)
                            print(output_history.id,output_history.checkin_scrap_weight, output_history.product.weight_unit.symbol, target_unit.symbol)
                            output_converted_scrap_weight = round(output_converted_scrap_weight, 3)
                            history_data.update({
                                'output_quantity': output_history.quantity,
                                'output_weight': str(output_converted_weight)+' '+target_unit.symbol,
                                'output_scrap_quantity': output_history.checkin_scrap_quantity,
                                'output_scrap_weight': str(output_converted_scrap_weight)+' '+target_unit.symbol,
                            })
                            

                    if h.history_type in ['check_in', 'check_out']:
                        converted_weight,success,message = convert_units(h.weight, h.raw_material.weight_unit.id, target_unit.id)
                        converted_weight = round(converted_weight, 3)
                            
                        history_data.update({
                            'quantity': h.quantity,
                            'weight': str(converted_weight)+' '+target_unit.symbol,
                            'quantity_unit': {
                                'id': h.raw_material.quantity_unit.id,
                                'name': h.raw_material.quantity_unit.name,
                                'symbol': h.raw_material.quantity_unit.symbol,
                                'type': h.raw_material.quantity_unit.type
                            } if h.raw_material.quantity_unit else None,
                            'weight_unit': {
                                'id': h.raw_material.weight_unit.id,
                                'name': h.raw_material.weight_unit.name,
                                'symbol': h.raw_material.weight_unit.symbol,
                                'type': h.raw_material.weight_unit.type
                            } if h.raw_material.weight_unit else None
                        })
                    
                    if h.history_type == 'details_update':
                        if h.old_raw_material_name != h.new_raw_material_name:
                            history_data['old_raw_material_name'] = h.old_raw_material_name
                            history_data['new_raw_material_name'] = h.new_raw_material_name
                        if h.old_coil != h.new_coil:
                            history_data['old_coil'] = h.old_coil.id if h.old_coil else None
                            history_data['new_coil'] = h.new_coil.id if h.new_coil else None
                    
                    data.append(history_data)
                    
            elif model_type.lower() == 'coil':
                history = CoilStockHistory.objects.filter(
                    coil_id=item_id
                ).select_related('coil', 'created_by').order_by('-history_date')
                
                data = []
                for h in history:
                    output_info = ''
                    if h.process_step:
                        # Try to get the first output associated with this process step
                        step_outputs = h.process_step.outputs.all()
                        if step_outputs.exists():
                            first_output = step_outputs.first()
                            if first_output.output_type == 'product' and first_output.product:
                                output_info = first_output.product.product_name
                            elif first_output.output_type == 'raw_material' and first_output.raw_material:
                                output_info = first_output.raw_material.raw_material_name
                            elif first_output.output_type == 'coil' and first_output.coil:
                                output_info = first_output.coil.coil_name
                                
                    history_data = {
                        'history_type': h.history_type,
                        'created_by': f"{h.created_by.first_name} {h.created_by.last_name}",
                        'history_date': h.history_date,
                        'remarks': h.change_remarks,
                        'for_sequence': h.process_step.sequence.name if h.process_step else '',
                        'for_process_step': h.process_step.name if h.process_step else '',
                        'for_output': output_info,
                    }
                    #getting the output history
                    if h.process_step is not None and h.history_type == 'check_out':
                        output = h.process_step.outputs.first()
                        if output.output_type == 'product':
                            output_history = ProductStockHistory.objects.get(linked_coil_checkout = h)
                            output_converted_weight,_,_ = convert_units(output_history.weight, output_history.product.weight_unit.id, target_unit.id)
                            output_converted_weight = round(output_converted_weight, 3)
                            # print(output_history.checkin_scrap_weight, output_history.product.weight_unit.id, target_unit.id)
                            output_converted_scrap_weight,success,message = convert_units(output_history.checkin_scrap_weight, output_history.product.weight_unit.id, target_unit.id)
                            print(output_history.id,output_history.checkin_scrap_weight, output_history.product.weight_unit.symbol, target_unit.symbol)
                            output_converted_scrap_weight = round(output_converted_scrap_weight, 3)
                            history_data.update({
                                'output_quantity': output_history.quantity,
                                'output_weight': str(output_converted_weight)+' '+target_unit.symbol,
                                'output_scrap_quantity': output_history.checkin_scrap_quantity,
                                'output_scrap_weight': str(output_converted_scrap_weight)+' '+target_unit.symbol,
                            })
                    if h.history_type in ['check_in', 'check_out']:
                        converted_weight,success,message = convert_units(h.weight, h.coil.weight_unit.id, target_unit.id)
                        converted_weight = round(converted_weight, 3)
                        history_data.update({
                            'quantity': h.quantity,
                            'weight': str(converted_weight)+' '+target_unit.symbol,
                            'quantity_unit': {
                                'id': h.coil.quantity_unit.id,
                                'name': h.coil.quantity_unit.name,
                                'symbol': h.coil.quantity_unit.symbol,
                                'type': h.coil.quantity_unit.type
                            } if h.coil.quantity_unit else None,
                            'weight_unit': {
                                'id': h.coil.weight_unit.id,
                                'name': h.coil.weight_unit.name,
                                'symbol': h.coil.weight_unit.symbol,
                                'type': h.coil.weight_unit.type
                            } if h.coil.weight_unit else None
                        })
                    
                    if h.history_type == 'details_update':
                        if h.old_coil_name != h.new_coil_name:
                            history_data['old_coil_name'] = h.old_coil_name
                            history_data['new_coil_name'] = h.new_coil_name
                        if h.old_slit_size != h.new_slit_size:
                            history_data['old_slit_size'] = h.old_slit_size
                            history_data['new_slit_size'] = h.new_slit_size
                    
                    data.append(history_data)

            elif model_type.lower() == 'product':
                history = ProductStockHistory.objects.filter(
                    product_id=item_id
                ).select_related('product', 'created_by', 'linked_coil_checkout', 'linked_raw_material_checkout').order_by('-history_date')
                
                data = []
                
                for h in history:
                    input_info = ''
                    if h.process_step:
                        # Try to get the first input associated with this process step
                        step_inputs = h.process_step.inputs.all()
                        if step_inputs.exists():
                            first_input = step_inputs.first()
                            if first_input.input_type == 'coil' and first_input.coil:
                                input_info = first_input.coil.coil_name  # Using coil_name instead of coil_number
                            elif first_input.input_type == 'raw_material' and first_input.raw_material:
                                input_info = first_input.raw_material.raw_material_name
                            elif first_input.input_type == 'product' and first_input.product:
                                input_info = first_input.product.product_name
                    history_data = {
                        'history_type': h.history_type,
                        'created_by': f"{h.created_by.first_name} {h.created_by.last_name}",
                        'history_date': h.history_date,
                        'remarks': h.change_remarks,
                        'from_sequence': h.process_step.sequence.name if h.process_step else '',
                        'from_process_step': h.process_step.name if h.process_step else '',
                        'from_input': input_info
                    }
                    
                    # Getting the input history (linked checkout)
                    if h.history_type == 'check_in':
                        if h.linked_raw_material_checkout:
                            input_history = h.linked_raw_material_checkout
                            input_type = 'raw_material'
                        elif h.linked_coil_checkout:
                            input_history = h.linked_coil_checkout
                            input_type = 'coil'
                        else:
                            input_history = None
                            input_type = None
                    

                    if h.history_type in ['check_in', 'check_out']:
                        converted_weight, _, _ = convert_units(h.weight, h.product.weight_unit.id, target_unit.id)
                        converted_weight = round(converted_weight, 3)
                        converted_scrap_weight, _, _ = convert_units(h.checkin_scrap_weight, h.product.weight_unit.id, target_unit.id)
                        
                        # Add input history data for check-ins
                        if h.history_type == 'check_in' and input_history:
                            if input_type == 'raw_material':
                                input_converted_weight, _, _ = convert_units(
                                    input_history.weight, 
                                    input_history.raw_material.weight_unit.id, 
                                    target_unit.id
                                )
                                input_converted_weight = round(input_converted_weight, 3)
                                
                                history_data.update({
                                    'input_type': 'raw_material',
                                    'input_id': input_history.raw_material.id,
                                    'input_name': input_history.raw_material.raw_material_name,
                                    'input_quantity': input_history.quantity,
                                    'input_weight': str(input_converted_weight) + ' ' + target_unit.symbol,
                                    'total_scrap_quantity': h.checkin_scrap_quantity,
                                    'total_scrap_weight': str(converted_scrap_weight) + ' ' + target_unit.symbol,
                                })
                            elif input_type == 'coil':
                                input_converted_weight, _, _ = convert_units(
                                    input_history.weight, 
                                    input_history.coil.weight_unit.id, 
                                    target_unit.id
                                )
                                input_converted_weight = round(input_converted_weight, 3)
                                
                                history_data.update({
                                    'input_type': 'coil',
                                    'input_id': input_history.coil.id,
                                    'input_name': input_history.coil.coil_name,
                                    'input_quantity': input_history.quantity,
                                    'input_weight': str(input_converted_weight) + ' ' + target_unit.symbol,
                                    'total_scrap_quantity': h.checkin_scrap_quantity,
                                    'total_scrap_weight': str(converted_scrap_weight) + ' ' + target_unit.symbol,
                                })
                        

                        # Add basic history data
                        history_data.update({
                            'quantity': h.quantity,
                            'weight': str(converted_weight) + ' ' + target_unit.symbol,
                            'quantity_unit': {
                                'id': h.product.quantity_unit.id,
                                'name': h.product.quantity_unit.name,
                                'symbol': h.product.quantity_unit.symbol,
                                'type': h.product.quantity_unit.type
                            } if h.product.quantity_unit else None,
                            'weight_unit': {
                                'id': h.product.weight_unit.id,
                                'name': h.product.weight_unit.name,
                                'symbol': h.product.weight_unit.symbol,
                                'type': h.product.weight_unit.type
                            } if h.product.weight_unit else None
                        })
                        
                        # Add scrap information for check-ins
                        if h.history_type == 'check_in' and hasattr(h, 'checkin_scrap_quantity') and h.checkin_scrap_quantity:
                            scrap_converted_weight, _, _ = convert_units(
                                h.checkin_scrap_weight, 
                                h.product.weight_unit.id, 
                                target_unit.id
                            )
                            scrap_converted_weight = round(scrap_converted_weight, 3)
                            
                            history_data.update({
                                'scrap_quantity': h.checkin_scrap_quantity,
                                'scrap_weight': str(scrap_converted_weight) + ' ' + target_unit.symbol,
                            })
                    
                    if h.history_type == 'details_update':
                        if h.old_product_name != h.new_product_name:
                            history_data['old_product_name'] = h.old_product_name
                            history_data['new_product_name'] = h.new_product_name
                        if h.old_thickness != h.new_thickness:
                            history_data['old_thickness'] = h.old_thickness
                            history_data['new_thickness'] = h.new_thickness
                        if h.old_blank_size != h.new_blank_size:
                            history_data['old_blank_size'] = h.old_blank_size
                            history_data['new_blank_size'] = h.new_blank_size
                        if h.old_slit_size != h.new_slit_size:
                            history_data['old_slit_size'] = h.old_slit_size
                            history_data['new_slit_size'] = h.new_slit_size
                    
                    data.append(history_data)

            else:
                return Response({
                    "success": False,
                    "message": "Invalid model_type. Must be 'coil' or 'product' or 'rawmaterial'"
                }, status=status.HTTP_400_BAD_REQUEST)

            if not data:
                return Response({
                    "success": False,
                    "message": f"No history found for {model_type} with id {item_id}"
                }, status=status.HTTP_404_NOT_FOUND)

            return Response({
                "success": True,
                "data": data
            }, status=status.HTTP_200_OK)

        except CoilStockHistory.DoesNotExist as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#API to create a product
class ProductCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            data = request.data.get('product_data')
            
            # Required fields validation
            required_fields = ['product_name', 'thickness', 'thickness_unit_id', 
                             'slit_size', 'slit_size_unit_id', 
                             'blank_size', 'blank_size_unit_id',
                             'weight_unit_id', 'quantity_unit_id']
            
            missing_fields = [field for field in required_fields if not data.get(field)]
            if missing_fields:
                return Response({
                    "success": False,
                    "message": f"Missing required fields: {', '.join(missing_fields)}"
                }, status=status.HTTP_400_BAD_REQUEST)

            product = Product.objects.create(
                product_name=data['product_name'],
                product_description=data.get('product_description', ''),
                thickness=data['thickness'],
                thickness_unit_id=data['thickness_unit_id'],
                slit_size=data['slit_size'],
                slit_size_unit_id=data['slit_size_unit_id'],
                blank_size=data['blank_size'],
                blank_size_unit_id=data['blank_size_unit_id'],
                weight_unit_id=data['weight_unit_id'],
                quantity_unit_id=data['quantity_unit_id'],
                created_by=request.user
            )

            # Create initial history entry
            ProductStockHistory.objects.create(
                product=product,
                history_type='details_update',
                new_product_name=product.product_name,
                new_thickness=product.thickness,
                new_slit_size=product.slit_size,
                new_blank_size=product.blank_size,
                change_remarks="Initial product creation",
                created_by=request.user
            )

            return Response({
                "success": True,
                "message": "Product created successfully",
                "data": {
                    'id': product.id,
                    'product_name': product.product_name,
                    'product_description': product.product_description,
                    'thickness': product.thickness,
                    'slit_size': product.slit_size,
                    'blank_size': product.blank_size,
                    'created_at': product.created_at
                }
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#API allowing to create a product with a simple stockout where a raw material is proccessed through a step and formed into a product say the step is bending
class SimpleStockOutView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            data = request.data.get('stock_out_data')
            model_type = data.get('model_type')
            
            # Determine if this is a simple checkout (no product creation)
            is_simple_checkout = model_type.lower() == 'coil' and not data.get('product_id')
            
            # Define required fields based on operation type
            required_fields = {
                'model_type': data.get('model_type'),
                'item_id': data.get('item_id'),
                'quantity': data.get('quantity'),
                'weight': data.get('weight'),
                'quantity_unit_id': data.get('quantity_unit_id'),
                'weight_unit_id': data.get('weight_unit_id'),
                'checkout_date': data.get('checkout_date'),
            }
            
            # Only require process_step_id if not a simple checkout
            if not is_simple_checkout:
                required_fields['process_step_id'] = data.get('process_step_id')
            
            # Only require product-related fields if not a simple checkout
            if not is_simple_checkout:
                required_fields.update({
                    'product_id': data.get('product_id'),
                    'product_quantity': data.get('product_quantity'),
                    'product_quantity_unit_id': data.get('product_quantity_unit_id'),
                    'product_weight': data.get('product_weight'),
                    'product_weight_unit_id': data.get('product_weight_unit_id'),
                    'checkin_date': data.get('checkin_date'),
                    'checkin_scrap_weight': data.get('checkin_scrap_weight'),
                    'checkin_scrap_weight_unit_id': data.get('checkin_scrap_weight_unit_id'),
                })
                
                # Raw materials require quantity if scrap
                if model_type.lower() == 'raw_material':
                    required_fields.update({
                        'checkin_scrap_quantity': data.get('checkin_scrap_quantity'),
                        'checkin_scrap_quantity_unit_id': data.get('checkin_scrap_quantity_unit_id'),
                    })
                    
            missing_fields = [field for field, value in required_fields.items() if value is None]
            
            if missing_fields:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": "Missing required fields",
                    "missing_fields": missing_fields
                }, status=status.HTTP_400_BAD_REQUEST)
                
            with transaction.atomic():
                # Source material details
                model_type = data.get('model_type')
                item_id = data.get('item_id')
                process_step_id = data.get('process_step_id')
                quantity = float(data.get('quantity', 0))
                quantity_unit_id = data.get('quantity_unit_id')
                weight = float(data.get('weight', 0))
                weight_unit_id = data.get('weight_unit_id')
                checkout_remarks = data.get('checkout_remarks', '')
                checkout_date = data.get('checkout_date')
                
                # Get source item
                if model_type.lower() == 'raw_material':
                    source_item = RawMaterial.objects.get(id=item_id)
                elif model_type.lower() == 'coil':
                    source_item = Coil.objects.get(id=item_id)
                else:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": "Invalid model type. Must be 'coil' or 'raw_material'"
                    }, status=status.HTTP_400_BAD_REQUEST)

                # Convert source material quantities
                converted_weight, success, error = convert_units(
                    weight,
                    weight_unit_id,
                    source_item.weight_unit.id
                )
                if not success:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": f"Weight conversion error: {error}"
                    }, status=status.HTTP_400_BAD_REQUEST)

                converted_quantity, success, error = convert_units(
                    quantity,
                    quantity_unit_id,
                    source_item.quantity_unit.id
                )
                if not success:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": f"Quantity conversion error: {error}"
                    }, status=status.HTTP_400_BAD_REQUEST)

                # For simple coil checkout, we don't need product validation
                if is_simple_checkout:
                    # Check available quantity for coil
                    available_count = source_item.total_count - source_item.used_count
                    if converted_quantity > available_count:
                        return Response({
                            "success": False,
                            "status": 400,
                            "message": f"Insufficient Coil quantity. Available: {available_count}, Requested: {converted_quantity}"
                        }, status=status.HTTP_400_BAD_REQUEST)

                    # Create coil stock-out history
                    checkout_history = CoilStockHistory.objects.create(
                        coil=source_item,
                        history_type='check_out',
                        quantity=converted_quantity,
                        weight=converted_weight,
                        process_step_id=process_step_id,  # This can be None for simple checkout
                        change_remarks=checkout_remarks,
                        history_date=checkout_date,
                        created_by=request.user
                    )
                    
                    return Response({
                        "success": True,
                        "status": 200,
                        "message": f"Successfully processed coil checkout",
                        "data": {
                            "source_item_id": item_id,
                            "source_quantity": converted_quantity,
                            "source_weight": converted_weight,
                            "checkout_history_id": checkout_history.id
                        }
                    }, status=status.HTTP_200_OK)
                
                # If we're here, it's not a simple checkout, so continue with product processing
                product_id = data.get('product_id')
                product_quantity = float(data.get('product_quantity', 0))
                product_quantity_unit_id = data.get('product_quantity_unit_id')
                product_weight = float(data.get('product_weight', 0))
                product_weight_unit_id = data.get('product_weight_unit_id')
                checkin_remarks = data.get('checkin_remarks', '')
                checkin_date = data.get('checkin_date')
                checkin_scrap_weight = data.get('checkin_scrap_weight', 0)
                checkin_scrap_weight_unit_id = data.get('checkin_scrap_weight_unit_id')
                checkin_scrap_quantity = data.get('checkin_scrap_quantity', 0)
                checkin_scrap_quantity_unit_id = data.get('checkin_scrap_quantity_unit_id')
                
                product = Product.objects.get(id=product_id)

                # Convert product quantities
                converted_product_quantity, success, error = convert_units(
                    product_quantity,
                    product_quantity_unit_id,
                    product.quantity_unit.id
                )
                if not success:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": f"Product quantity conversion error: {error}"
                    }, status=status.HTTP_400_BAD_REQUEST)

                converted_product_weight, success, error = convert_units(
                    product_weight,
                    product_weight_unit_id,
                    product.weight_unit.id
                )
                if not success:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": f"Product weight conversion error: {error}"
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                converted_scrap_quantity = None
                if model_type.lower() == 'raw_material':
                    # Convert scrap quantities
                    converted_scrap_quantity, success, error = convert_units(
                        checkin_scrap_quantity,
                        checkin_scrap_quantity_unit_id,
                        product.quantity_unit.id
                    )
                    if not success:
                        return Response({
                            "success": False,
                            "status": 400,
                            "message": f"Scrap quantity conversion error: {error}"
                        }, status=status.HTTP_400_BAD_REQUEST)

                converted_scrap_weight, success, error = convert_units(
                    checkin_scrap_weight,
                    checkin_scrap_weight_unit_id,
                    product.weight_unit.id
                )
                if not success:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": f"Scrap weight conversion error: {error}"
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Validate that total weight and quantities match
                if abs(converted_weight - (converted_product_weight + converted_scrap_weight)) > 0.000001:
                    return Response({
                        "success": False,
                        "status": 400,
                        "message": f"Weight mismatch. Checkout weight ({converted_weight}) must equal product weight ({converted_product_weight}) + scrap weight ({converted_scrap_weight})"
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                if model_type.lower() == 'raw_material':
                    if abs(converted_quantity - (converted_product_quantity + converted_scrap_quantity)) > 0.000001:
                        return Response({
                            "success": False,
                            "status": 400,
                            "message": f"Quantity mismatch. Checkout quantity ({converted_quantity}) must equal product quantity ({converted_product_quantity}) + scrap quantity ({converted_scrap_quantity})"
                        }, status=status.HTTP_400_BAD_REQUEST)

                # Check available quantity
                if model_type.lower() == 'raw_material':
                    available_quantity = source_item.total_quantity - source_item.used_quantity
                    if converted_quantity > available_quantity:
                        return Response({
                            "success": False,
                            "status": 400,
                            "message": f"Insufficient Raw Material quantity. Available: {available_quantity}, Requested: {converted_quantity}"
                        }, status=status.HTTP_400_BAD_REQUEST)

                    # Create raw material stock-out history
                    checkout_history = RawMaterialStockHistory.objects.create(
                        raw_material=source_item,
                        history_type='check_out',
                        quantity=converted_quantity,
                        weight=converted_weight,
                        process_step_id=process_step_id,
                        change_remarks=checkout_remarks,
                        history_date=checkout_date,
                        created_by=request.user
                    )

                else:  # Coil
                    available_count = source_item.total_count - source_item.used_count
                    if converted_quantity > available_count:
                        return Response({
                            "success": False,
                            "status": 400,
                            "message": f"Insufficient Coil quantity. Available: {available_count}, Requested: {converted_quantity}"
                        }, status=status.HTTP_400_BAD_REQUEST)

                    # Create coil stock-out history
                    checkout_history = CoilStockHistory.objects.create(
                        coil=source_item,
                        history_type='check_out',
                        quantity=converted_quantity,
                        weight=converted_weight,
                        process_step_id=process_step_id,
                        change_remarks=checkout_remarks,
                        history_date=checkout_date,
                        created_by=request.user
                    )

                # Create linked product stock-in history
                product_history = ProductStockHistory.objects.create(
                    product=product,
                    history_type='check_in',
                    quantity=converted_product_quantity,
                    weight=converted_product_weight,
                    process_step_id=process_step_id,
                    change_remarks=checkin_remarks,
                    history_date=checkin_date,
                    checkin_scrap_quantity=converted_scrap_quantity,
                    checkin_scrap_weight=converted_scrap_weight,
                    linked_coil_checkout=checkout_history if model_type.lower() == 'coil' else None,
                    linked_raw_material_checkout=checkout_history if model_type.lower() == 'raw_material' else None,
                    created_by=request.user
                )

                return Response({
                    "success": True,
                    "status": 200,
                    "message": f"Successfully processed stock movement",
                    "data": {
                        "source_item_id": item_id,
                        "product_id": product_id,
                        "source_quantity": converted_quantity,
                        "source_weight": converted_weight,
                        "product_quantity": converted_product_quantity,
                        "product_weight": converted_product_weight,
                        "process_step_id": process_step_id
                    }
                }, status=status.HTTP_200_OK)

        except RawMaterial.DoesNotExist:
            return Response({
                "success": False,
                "status": 404,
                "message": "Raw Material not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Coil.DoesNotExist:
            return Response({
                "success": False,
                "status": 404,
                "message": "Coil not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Product.DoesNotExist:
            return Response({
                "success": False,
                "status": 404,
                "message": "Product not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                "success": False,
                "status": 500,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#API to give all the info in the admin dashboard
class DashboardInventoryActivityView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            # Get query parameters
            limit = int(request.query_params.get('limit', 10))  # Default to 10 records per type
            activity_type = request.query_params.get('activity_type', 'all')  # 'all', 'check_in', 'check_out'
            item_type = request.query_params.get('item_type', 'all')  # 'all', 'product', 'coil', 'raw_material'
             # Get standard weight unit (kg)
            target_unit = Unit.objects.filter(Q(symbol__icontains='kg')).first()
            # Prepare filter for activity type
            activity_filter = Q()
            if activity_type != 'all':
                activity_filter = Q(history_type=activity_type)
            else:
                # If 'all' is specified, limit to just check_in and check_out (exclude details_update)
                activity_filter = Q(history_type='check_in') | Q(history_type='check_out')
            
            # Initialize response data
            response_data = {
                'products': {
                    'check_in':[],
                    'check_out': []
                    },
                'coils': {
                    'check_in':[],
                    'check_out': []
                    },
                'raw_materials': {
                    'check_in':[],
                    'check_out': []
                    },
                'metadata': {
                    'limit_per_type': limit,
                    'total_records': 0
                }
            }
            
            # Get Product stock history
            if item_type in ['all', 'product']:
                product_history = ProductStockHistory.objects.filter(
                    Q(history_type='check_in')
                ).select_related(
                    'product', 
                    'process_step', 
                    'linked_raw_material_checkout',
                    'linked_coil_checkout',
                    'created_by'
                ).order_by('-history_date')[:limit]
                
                # Fetch check_out history and combine with check_in history
                product_checkout_history = ProductStockHistory.objects.filter(
                    Q(history_type='check_out')
                ).select_related(
                    'product', 
                    'process_step', 
                    'linked_raw_material_checkout',
                    'linked_coil_checkout',
                    'created_by'
                ).order_by('-history_date')[:limit]
                
                # Combine both querysets
                product_history = list(product_history) + list(product_checkout_history)

                
                for entry in product_history:
                    # Convert weights to target unit (kg)
                    converted_weight, _, _ = convert_units(
                        entry.weight, 
                        entry.product.weight_unit.id, 
                        target_unit.id
                    )
                    converted_weight = round(converted_weight, 3)
                    
                    # Convert scrap weight if it exists
                    converted_scrap_weight = None
                    if entry.checkin_scrap_weight:
                        converted_scrap_weight, _, _ = convert_units(
                            entry.checkin_scrap_weight,
                            entry.product.weight_unit.id,
                            target_unit.id
                        )
                        converted_scrap_weight = round(converted_scrap_weight, 3)
                    product_data = {
                        'id': entry.id,
                        'history_type': entry.history_type,
                        'history_date': entry.history_date if entry.history_date else None,
                        'created_at': entry.created_at.strftime('%Y-%m-%d %H:%M:%S') if entry.created_at else None,
                        'quantity': entry.quantity,
                        'weight': str(converted_weight) + ' ' + target_unit.symbol,
                        'done_by':entry.created_by.first_name + ' ' + entry.created_by.last_name if entry.created_by else None,
                        'product': {
                            'id': entry.product.id,
                            'name': entry.product.product_name,
                            'description': entry.product.product_description,
                            'thickness': entry.product.thickness,
                            'blank_size': entry.product.blank_size,
                            'slit_size': entry.product.slit_size
                        } if entry.product else None,
                        'process_step': {
                            'id': entry.process_step.id,
                            'name': entry.process_step.name if hasattr(entry.process_step, 'name') else f'Process Step {entry.process_step.id}'
                        } if entry.process_step else None,
                        'scrap': {
                            'quantity': entry.checkin_scrap_quantity,
                            'weight': str(converted_scrap_weight) + ' ' + target_unit.symbol if converted_scrap_weight else None
                        } if entry.checkin_scrap_quantity or entry.checkin_scrap_weight else None,
                        'remarks': entry.change_remarks
                    }
                    
                    # Add input material details if this is a check-in
                    if entry.history_type == 'check_in':
                        if entry.linked_raw_material_checkout:
                            raw_checkout = entry.linked_raw_material_checkout
                            # Convert input material weight
                            input_converted_weight, _, _ = convert_units(
                                raw_checkout.weight,
                                raw_checkout.raw_material.weight_unit.id,
                                target_unit.id
                            )
                            input_converted_weight = round(input_converted_weight, 3)
                            
                            product_data['input_material'] = {
                                'type': 'raw_material',
                                'id': raw_checkout.id,
                                'raw_material_id': raw_checkout.raw_material.id if raw_checkout.raw_material else None,
                                'name': raw_checkout.raw_material.raw_material_name if raw_checkout.raw_material else None,
                                'quantity': raw_checkout.quantity,
                                'weight': str(input_converted_weight) + ' ' + target_unit.symbol,
                                # 'wastage_quantity': raw_checkout.wastage_quantity,
                                # 'wastage_percentage': raw_checkout.wastage_percentage
                            }
                        elif entry.linked_coil_checkout:
                            coil_checkout = entry.linked_coil_checkout
                            
                            # Convert input material weight
                            input_converted_weight, _, _ = convert_units(
                                coil_checkout.weight,
                                coil_checkout.coil.weight_unit.id,
                                target_unit.id
                            )
                            input_converted_weight = round(input_converted_weight, 3)
                            
                            product_data['input_material'] = {
                                'type': 'coil',
                                'id': coil_checkout.id,
                                'coil_id': coil_checkout.coil.id if coil_checkout.coil else None,
                                'name': coil_checkout.coil.coil_name if coil_checkout.coil else None,
                                'quantity': coil_checkout.quantity,
                                'weight': str(input_converted_weight) + ' ' + target_unit.symbol,
                                # 'wastage_quantity': coil_checkout.wastage_quantity,
                                # 'wastage_percentage': coil_checkout.wastage_percentage
                            }
                    
                    # Then when appending product data:
                    response_data['products']['check_in' if entry.history_type == 'check_in' else 'check_out'].append(product_data)
            
            # Get Coil stock history
            if item_type in ['all', 'coil']:
                # Get Coil check-in history
                coil_checkin_history = CoilStockHistory.objects.filter(
                    Q(history_type='check_in')
                ).select_related(
                    'coil', 
                    'process_step',
                    'created_by'
                ).order_by('-history_date')[:limit]
                
                # Get Coil check-out history
                coil_checkout_history = CoilStockHistory.objects.filter(
                    Q(history_type='check_out')
                ).select_related(
                    'coil', 
                    'process_step',
                    'created_by'
                ).order_by('-history_date')[:limit]
                
                # Combine both querysets
                coil_history = list(coil_checkin_history) + list(coil_checkout_history)
                
                for entry in coil_history:
                    # Convert weights to target unit (kg)
                    converted_weight, _, _ = convert_units(
                        entry.weight,
                        entry.coil.weight_unit.id,
                        target_unit.id
                    )
                    converted_weight = round(converted_weight, 3)
                    
                    coil_data = {
                        'id': entry.id,
                        'history_type': entry.history_type,
                        'history_date': entry.history_date if entry.history_date else None,
                        'created_at': entry.created_at.strftime('%Y-%m-%d %H:%M:%S') if entry.created_at else None,
                        'quantity': entry.quantity,
                        'weight': str(converted_weight) + ' ' + target_unit.symbol,
                        'done_by':entry.created_by.first_name + ' ' + entry.created_by.last_name if entry.created_by else None,
                        'coil': {
                            'id': entry.coil.id,
                            'name': entry.coil.coil_name,
                            'description': entry.coil.coil_description,
                            'thickness': entry.coil.thickness,
                            'slit_size': entry.coil.slit_size
                        } if entry.coil else None,
                        'process_step': {
                            'id': entry.process_step.id,
                            'name': entry.process_step.name if hasattr(entry.process_step, 'name') else f'Process Step {entry.process_step.id}'
                        } if entry.process_step else None,
                        'remarks': entry.change_remarks
                    }
                    
                    # For checkouts, check if there are resulting products
                    if entry.history_type == 'check_out':
                        resulting_products = entry.resulting_product_entries.all()
                        if resulting_products.exists():
                            coil_data['output_products'] = []
                            for product_entry in resulting_products:
                                # Convert output product weights
                                output_converted_weight, _, _ = convert_units(
                                    product_entry.weight,
                                    product_entry.product.weight_unit.id,
                                    target_unit.id
                                )
                                output_converted_weight = round(output_converted_weight, 3)
                                
                                # Convert output scrap weight if it exists
                                output_scrap_weight = None
                                if product_entry.checkin_scrap_weight:
                                    output_scrap_weight, _, _ = convert_units(
                                        product_entry.checkin_scrap_weight,
                                        product_entry.product.weight_unit.id,
                                        target_unit.id
                                    )
                                    output_scrap_weight = round(output_scrap_weight, 3)
                                
                                coil_data['output_products'].append({
                                    'id': product_entry.id,
                                    'product_id': product_entry.product.id if product_entry.product else None,
                                    'product_name': product_entry.product.product_name if product_entry.product else None,
                                    'quantity': product_entry.quantity,
                                    'weight': str(output_converted_weight) + ' ' + target_unit.symbol,
                                    'scrap_quantity': product_entry.checkin_scrap_quantity,
                                    'scrap_weight': str(output_scrap_weight) + ' ' + target_unit.symbol if output_scrap_weight else None
                                })
                    
                    # Similarly for coils:
                    response_data['coils']['check_in' if entry.history_type == 'check_in' else 'check_out'].append(coil_data)
            
            # Get Raw Material stock history
            if item_type in ['all', 'raw_material']:
                # Get Raw Material check-in history
                raw_material_checkin_history = RawMaterialStockHistory.objects.filter(
                    Q(history_type='check_in')
                ).select_related(
                    'raw_material',
                    'process_step',
                    'old_coil',
                    'new_coil',
                    'created_by'
                ).order_by('-history_date')[:limit]
                
                # Get Raw Material check-out history
                raw_material_checkout_history = RawMaterialStockHistory.objects.filter(
                    Q(history_type='check_out')
                ).select_related(
                    'raw_material',
                    'process_step',
                    'old_coil',
                    'new_coil',
                    'created_by'
                ).order_by('-history_date')[:limit]
                
                # Combine both querysets
                raw_material_history = list(raw_material_checkin_history) + list(raw_material_checkout_history)
                
                for entry in raw_material_history:
                    # Convert weights to target unit (kg)
                    converted_weight, _, _ = convert_units(
                        entry.weight,
                        entry.raw_material.weight_unit.id,
                        target_unit.id
                    )
                    converted_weight = round(converted_weight, 3)
                    
                    raw_material_data = {
                        'id': entry.id,
                        'history_type': entry.history_type,
                        'history_date': entry.history_date if entry.history_date else None,
                        'created_at': entry.created_at.strftime('%Y-%m-%d %H:%M:%S') if entry.created_at else None,
                        'quantity': entry.quantity,
                        'weight': str(converted_weight) + ' ' + target_unit.symbol,
                        'done_by':entry.created_by.first_name + ' ' + entry.created_by.last_name if entry.created_by else None,
                        'raw_material': {
                            'id': entry.raw_material.id,
                            'name': entry.raw_material.raw_material_name,
                            # 'type': entry.raw_material.raw_material_type,
                            'description': entry.raw_material.raw_material_description,
                            'thickness': entry.raw_material.thickness,
                            'slit_size': entry.raw_material.slit_size,
                            'blank_size': entry.raw_material.blank_size,
                            'coil_id': entry.raw_material.coil.id if entry.raw_material.coil else None
                        } if entry.raw_material else None,
                        'process_step': {
                            'id': entry.process_step.id,
                            'name': entry.process_step.name if hasattr(entry.process_step, 'name') else f'Process Step {entry.process_step.id}'
                        } if entry.process_step else None,
                        'remarks': entry.change_remarks
                    }
                    
                    # For details update, include old and new values
                    if entry.history_type == 'details_update':
                        raw_material_data['details_update'] = {
                            'old_name': entry.old_raw_material_name,
                            'new_name': entry.new_raw_material_name,
                            'old_coil': {
                                'id': entry.old_coil.id,
                                'name': entry.old_coil.coil_name
                            } if entry.old_coil else None,
                            'new_coil': {
                                'id': entry.new_coil.id,
                                'name': entry.new_coil.coil_name
                            } if entry.new_coil else None
                        }
                    
                    # For checkouts, check if there are resulting products
                    if entry.history_type == 'check_out':
                        resulting_products = entry.resulting_product_entries.all()
                        if resulting_products.exists():
                            raw_material_data['output_products'] = []
                            for product_entry in resulting_products:
                                # Convert output product weights
                                output_converted_weight, _, _ = convert_units(
                                    product_entry.weight,
                                    product_entry.product.weight_unit.id,
                                    target_unit.id
                                )
                                output_converted_weight = round(output_converted_weight, 3)
                                # Convert output scrap weight if it exists
                                output_scrap_weight = None
                                if product_entry.checkin_scrap_weight:
                                    output_scrap_weight, _, _ = convert_units(
                                        product_entry.checkin_scrap_weight,
                                        product_entry.product.weight_unit.id,
                                        target_unit.id
                                    )
                                    output_scrap_weight = round(output_scrap_weight, 3)
                                raw_material_data['output_products'].append({
                                    'id': product_entry.id,
                                    'product_id': product_entry.product.id if product_entry.product else None,
                                    'product_name': product_entry.product.product_name if product_entry.product else None,
                                    'quantity': product_entry.quantity,
                                    'weight': str(output_converted_weight) + ' ' + target_unit.symbol,
                                    'scrap_quantity': product_entry.checkin_scrap_quantity,
                                    'scrap_weight': str(output_scrap_weight) + ' ' + target_unit.symbol if output_scrap_weight else None
                                })
                    
                    # And for raw materials:
                    response_data['raw_materials']['check_in' if entry.history_type == 'check_in' else 'check_out'].append(raw_material_data)
            
            # Calculate total records
            total_records = (
                len(response_data['products']['check_in']) + len(response_data['products']['check_out']) + 
                len(response_data['coils']['check_in']) + len(response_data['coils']['check_out']) + 
                len(response_data['raw_materials']['check_in']) + len(response_data['raw_materials']['check_out'])
            )
            response_data['metadata']['total_records'] = total_records
            
            return Response({
                "success": True,
                "data": {**response_data},
                "message":'Dashboard Data fetched Successfully'
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                "success":False,
                "message": "Some Problem Occurred in server",
                'error': str(e)
                }, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

#get all resource of a project say category or anything
class CategoryProjectResourceView(APIView):
    def get(self, request, resource_type):
        """
        Get resources based on the specified type:
        - categories: All product categories
        - projects: All projects
        - category-projects: All product category-project combinations
        - all: All of the above in a single response
        """
        try:
            # Get query parameters for filtering
            name_filter = request.query_params.get('name', None)
            
            if resource_type == 'product-categories' or resource_type == 'all':
                # Get all active product categories
                product_categories = ProductCategory.objects.filter(is_active=True)
                if name_filter:
                    product_categories = product_categories.filter(name__icontains=name_filter)
                
                # Convert to list of dictionaries
                product_categories_data = []
                for category in product_categories:
                    product_categories_data.append({
                        'id': category.id,
                        'name': category.name,
                        'description': category.description,
                        'is_active': category.is_active
                    })
                
                if resource_type == 'product-categories':
                    return Response({
                        "success": True,
                        "data": product_categories_data,
                        "message": "Product categories fetched successfully"
                    }, status=status.HTTP_200_OK)
            
            if resource_type == 'projects' or resource_type == 'all':
                # Get all active projects
                projects = Project.objects.filter(is_active=True)
                if name_filter:
                    projects = projects.filter(name__icontains=name_filter)
                
                # Convert to list of dictionaries
                projects_data = []
                for project in projects:
                    projects_data.append({
                        'id': project.id,
                        'name': project.name,
                        'description': project.description,
                        'is_active': project.is_active
                    })
                
                if resource_type == 'projects':
                    return Response({
                        "success": True,
                        "data": projects_data,
                        "message": "Projects fetched successfully"
                    }, status=status.HTTP_200_OK)
            
            if resource_type == 'product-category-projects' or resource_type == 'all':
                # Get all active product category-project combinations
                product_category_projects = ProductCategoryProject.objects.filter(is_active=True)
                category_filter = request.query_params.get('category', None)
                project_filter = request.query_params.get('project', None)
                
                if category_filter:
                    product_category_projects = product_category_projects.filter(product_category__name__icontains=category_filter)
                if project_filter:
                    product_category_projects = product_category_projects.filter(project__name__icontains=project_filter)
                
                # Convert to list of dictionaries with related data
                product_category_projects_data = []
                for cp in product_category_projects:
                    product_category_projects_data.append({
                        'id': cp.id,
                        'product_category_project': cp.product_category.name+'-'+cp.project.name,
                    })
                
                if resource_type == 'product-category-projects':
                    return Response({
                        "success": True,
                        "data": product_category_projects_data,
                        "message": "Product category-project combinations fetched successfully"
                    }, status=status.HTTP_200_OK)
            
            # If resource_type is 'all', return all data
            if resource_type == 'all':
                return Response({
                    "success": True,
                    "data": {
                        "product_categories": product_categories_data,
                        "projects": projects_data,
                        "product_category_projects": product_category_projects_data
                    },
                    "message": "All resources fetched successfully"
                }, status=status.HTTP_200_OK)
            
            # If resource_type is not valid
            if resource_type not in ['product-categories', 'projects', 'product-category-projects', 'all']:
                return Response({
                    "success": False,
                    "message": "Invalid resource type. Use 'product-categories', 'projects', 'product-category-projects', or 'all'."
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({
                "success": False,
                "message": "Some problem occurred in server",
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
#API to stockout a product from the inventory
class ProductCheckoutView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            data = request.data.get('product_checkout_data')
            
            # Required fields validation
            required_fields = [
                'product_id', 'quantity', 'weight', 
                'quantity_unit_id', 'weight_unit_id', 
                'checkout_remarks',
                'checkout_date']
            
            missing_fields = [field for field in required_fields if field not in data]
            if missing_fields:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": "Missing required fields",
                    "missing_fields": missing_fields
                }, status=status.HTTP_400_BAD_REQUEST)
                
            # Extract data
            product_id = data.get('product_id')
            quantity = float(data.get('quantity', 0))
            weight = float(data.get('weight', 0))
            quantity_unit_id = data.get('quantity_unit_id')
            weight_unit_id = data.get('weight_unit_id')
            checkout_remarks = data.get('checkout_remarks', '')
            checkout_date = data.get('checkout_date')
            
            # Get the product
            try:
                product = Product.objects.get(id=product_id)
            except Product.DoesNotExist:
                return Response({
                    "success": False,
                    "status": 404,
                    "message": "Product not found"
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Convert quantities to product's units
            converted_quantity, success, error = convert_units(
                quantity,
                quantity_unit_id,
                product.quantity_unit.id
            )
            if not success:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": f"Quantity conversion error: {error}"
                }, status=status.HTTP_400_BAD_REQUEST)
                
            converted_weight, success, error = convert_units(
                weight,
                weight_unit_id,
                product.weight_unit.id
            )
            if not success:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": f"Weight conversion error: {error}"
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Check available quantity
            available_quantity = product.total_quantity - product.out_quantity
            if converted_quantity > available_quantity:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": f"Insufficient product quantity. Available: {available_quantity}, Requested: {converted_quantity}"
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Create product checkout history
            with transaction.atomic():
                product_history = ProductStockHistory.objects.create(
                    product=product,
                    history_type='check_out',
                    quantity=converted_quantity,
                    weight=converted_weight,
                    change_remarks=checkout_remarks,
                    history_date=checkout_date or timezone.now(),
                    created_by=request.user
                )
                
                # Get target unit for display (kg)
                target_unit = Unit.objects.filter(Q(symbol__icontains='kg')).first()
                display_weight, _, _ = convert_units(
                    converted_weight,
                    product.weight_unit.id,
                    target_unit.id
                )
                
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Product checked out successfully",
                    "data": {
                        "history_id": product_history.id,
                        "product_id": product.id,
                        "product_name": product.product_name,
                        "quantity": converted_quantity,
                        "weight": converted_weight,
                        "display_weight": f"{round(display_weight, 3)} {target_unit.symbol}",
                        "checkout_date": product_history.history_date
                    }
                }, status=status.HTTP_200_OK)
                
        except Exception as e:
            return Response({
                "success": False,
                "status": 500,
                "message": f"An error occurred: {str(e)}",
                "error_type": type(e).__name__
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

import pandas as pd
import re
import time

# script to checkin all the sheets into the inventory
class BulkImportView(APIView):
    def post(self, request):
        try:
            excel_file = request.FILES.get('file')
            if not excel_file:
                return Response({
                    "success": False,
                    "message": "No file provided"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get the unit objects
            mm_unit = Unit.objects.get(id=2)  # mm unit
            tonne_unit = Unit.objects.get(id=4)  # tonnes unit
            
            df = pd.read_excel(excel_file, sheet_name='Sheet1')
            processed_items = []
            
            with transaction.atomic():
                for _, row in df.iterrows():
                    try:
                        product_type = row['Product Type'].lower()
                        item_name = row['Item Name']
                        
                        if product_type == 'sheet':
                            match = re.match(r'Sheet\s*-\s*(\d+\.?\d*)\s*x\s*(\d+\.?\d*)\s*x\s*(\d+\.?\d*)', item_name)
                            if not match:
                                raise ValueError(f"Invalid sheet format: {item_name}")
                            
                            print(row['PO Number'].strip())
                            blank_size, slit_size, thickness = map(float, match.groups())
                            purchase_order = PurchaseOrder.objects.using('nopa_db').get(po_no=row['PO Number'].strip())
                            approved_by = User.objects.get(id=2)
                            raw_material = RawMaterial.objects.create(
                                raw_material_name=item_name,
                                raw_material_description=row['Item Description'],
                                thickness=thickness,
                                thickness_unit=mm_unit,
                                slit_size=slit_size,
                                slit_size_unit=mm_unit,
                                blank_size=blank_size,
                                blank_size_unit=mm_unit,
                                weight_unit=tonne_unit,
                                created_by=request.user
                            )
                            
                            approval = RawMaterialCoilApproval.objects.create(
                                raw_material=raw_material,
                                approval_type='check_in',
                                quantity_requested=row['Quantity Requested'],
                                quantity_approved=row['Quantity Requested'],
                                weight_requested=row['Weight'],
                                weight_requested_unit=tonne_unit,
                                weight_approved=row['Weight'],
                                weight_approved_unit=tonne_unit,
                                requested_to=approved_by,
                                is_approved=True,
                                is_active=False,
                                invoice_number=row['Invoice Number'],
                                remarks=row['Remarks'],
                                price=row['Price'],
                                created_by=request.user,
                                po_id = purchase_order.id
                            )
                            
                            RawMaterialStockHistory.objects.create(
                                raw_material=raw_material,
                                history_type='check_in',
                                quantity=row['Quantity Requested'],
                                weight=row['Weight'],
                                change_remarks=row['Remarks'],
                                created_by=request.user
                            )
                            
                        elif product_type == 'coil':
                            match = re.search(r'(\d+\.?\d*)\s*[xX]\s*(\d+\.?\d*)', item_name)
                            if not match:
                                raise ValueError(f"Invalid coil format: {item_name}")
                            
                            slit_size, thickness = map(float, match.groups())
                            purchase_order = PurchaseOrder.objects.using('nopa_db').get(po_no=row['PO Number'])

                            coil, created = Coil.objects.get_or_create(
                                coil_name=item_name,
                                defaults={
                                    "coil_description": row["Item Description"],
                                    "slit_size": slit_size,
                                    "slit_size_unit": mm_unit,
                                    "thickness": thickness,
                                    "thickness_unit": mm_unit,
                                    "weight_unit": tonne_unit,
                                    "created_by": request.user
                                }
                            )
                            
                            approval = RawMaterialCoilApproval.objects.create(
                                coil=coil,
                                approval_type='check_in',
                                quantity_requested=row['Quantity Requested'],
                                quantity_approved=row['Quantity Requested'],
                                weight_requested=row['Weight'],
                                weight_requested_unit=tonne_unit,
                                weight_approved=row['Weight'],
                                weight_approved_unit=tonne_unit,
                                requested_to=approved_by,
                                is_approved=True,
                                is_active=False,
                                invoice_number=row['Invoice Number'],
                                remarks=row['Remarks'],
                                price=row['Price'],
                                created_by=request.user,
                                po_id = purchase_order.id
                            )
                            
                            CoilStockHistory.objects.create(
                                coil=coil,
                                history_type='check_in',
                                quantity=row['Quantity Requested'],
                                weight=row['Weight'],
                                change_remarks=row['Remarks'],
                                created_by=request.user
                            )
                            
                        processed_items.append({
                            'item_name': item_name,
                            'status': 'success'
                        })
                        
                    except Exception as e:
                        processed_items.append({
                            'item_name': row['Item Name'],
                            'status': 'failed',
                            'error': str(e)
                        })
                        
            return Response({
                "success": True,
                "message": "Bulk import completed",
                "results": processed_items
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#script to fix all the weights inside the tock history   
class RawMaterialSheetHistoryFixView(APIView):
    # Constants for density calculation
    STEEL_DENSITY = 7865  # kg/m³
    MM3_TO_M3 = 1e-9  # Conversion factor from mm³ to m³
    permission_classes = [IsAuthenticated]

    def calculate_weight_kg(self, length_mm, width_mm, thickness_mm, quantity=1):
        """Calculate weight in kg based on dimensions and density"""
        # Calculate volume in mm³
        volume_mm3 = length_mm * width_mm * thickness_mm * quantity
        # Convert to m³
        volume_m3 = volume_mm3 * self.MM3_TO_M3
        # Calculate weight using density
        weight_kg = volume_m3 * self.STEEL_DENSITY
        return weight_kg

    def kg_to_tonnes(self, kg_weight):
        """Convert kg to tonnes"""
        return kg_weight / 1000

    def post(self, request):
        try:
            raw_material_id  = request.data.get('raw_material_id','')
            # Get all raw materials with "sheet" in their name
            raw_materials = RawMaterial.objects.filter(
                raw_material_name__icontains='sheet'
            )
            if raw_material_id:
                raw_materials = raw_materials.filter(id=raw_material_id)
            # Initialize counters for reporting
            total_raw_materials = raw_materials.count()
            created_count = 0
            updated_count = 0
            skipped_count = 0
            errors = []
            
            from django.utils import timezone
            import datetime
            
            with transaction.atomic():
                for raw_material in raw_materials:
                    try:
                        # Find the earliest history entry for this raw material (if any)
                        earliest_history = RawMaterialStockHistory.objects.filter(
                            raw_material=raw_material
                        ).order_by('created_at').first()
                        
                        # Find the first check-in for this raw material
                        first_checkin = RawMaterialStockHistory.objects.filter(
                            raw_material=raw_material,
                            history_type='check_in'
                        ).order_by('created_at').first()
                        
                        # Calculate the weight for 4000 quantity
                        weight_kg = self.calculate_weight_kg(
                            raw_material.blank_size,
                            raw_material.slit_size,
                            raw_material.thickness,
                            4000  # Fixed quantity
                        )
                        weight_tonnes = self.kg_to_tonnes(weight_kg)
                        
                        if first_checkin:
                            # Update the existing check-in
                            first_checkin.quantity = 4000
                            first_checkin.weight = weight_tonnes
                            first_checkin.change_remarks = f"System generated initial stock entry for {raw_material.raw_material_name}"
                            first_checkin.save()
                            updated_count += 1
                        else:
                            # Set the history date to be earlier than any existing history
                            if earliest_history:
                                # Set date 1 day before the earliest history
                                history_date = earliest_history.created_at - datetime.timedelta(days=1)
                            else:
                                # If no history exists, set to raw material creation date minus 1 day
                                history_date = raw_material.created_at + datetime.timedelta(days=1)

                            # Create a new check-in with default timestamps (will be auto-set)
                            new_history = RawMaterialStockHistory(
                                raw_material=raw_material,
                                history_type='check_in',
                                quantity=4000,
                                weight=weight_tonnes,
                                change_remarks=f"System generated initial stock entry for {raw_material.raw_material_name}",
                                created_by=request.user
                            )

                            # Save first to get an ID
                            new_history.save()

                            # Then update the created_at field directly in the database
                            # This bypasses the auto_now_add behavior
                            RawMaterialStockHistory.objects.filter(id=new_history.id).update(
                                created_at=history_date
                            )

                            # If there's a history_date field, update it too
                            if hasattr(new_history, 'history_date'):
                                RawMaterialStockHistory.objects.filter(id=new_history.id).update(
                                    history_date=history_date
                                )

                            created_count += 1
                        
                    except Exception as e:
                        errors.append({
                            'raw_material_id': raw_material.id,
                            'raw_material_name': raw_material.raw_material_name,
                            'error': str(e)
                        })
                        skipped_count += 1
            
            return Response({
                'success': True,
                'message': f'Processed {total_raw_materials} raw materials with "sheet" in name',
                'details': {
                    'total_raw_materials': total_raw_materials,
                    'created_count': created_count,
                    'updated_count': updated_count,
                    'skipped_count': skipped_count,
                    'error_count': len(errors),
                    'errors': errors
                }
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
 
 #

#script to fix all the stats of the inventory entities
class UpdateInventoryStatsView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            start_time = time.time()
            
            # Get parameters
            model_type = request.data.get('model_type', 'all')
            item_id = request.data.get('item_id')
            
            with transaction.atomic():
                results = {
                    'coils': {
                        'processed': 0,
                        'updated': 0,
                        'details': []
                    },
                    'raw_materials': {
                        'processed': 0,
                        'updated': 0,
                        'details': []
                    },
                    'products': {
                        'processed': 0,
                        'updated': 0,
                        'details': []
                    }
                }
                
                # Update Coils
                if model_type in ['all', 'coil']:
                    coils = Coil.objects.all()
                    if item_id and model_type == 'coil':
                        coils = coils.filter(id=item_id)
                    
                    for coil in coils:
                        results['coils']['processed'] += 1
                        
                        # Get current values
                        old_total_weight = clean_float_value(coil.total_weight)
                        old_used_weight = clean_float_value(coil.used_weight)
                        old_total_count = clean_float_value(coil.total_count)
                        old_used_count = clean_float_value(coil.used_count)
                        
                        # Calculate new totals
                        total_weight = clean_float_value(coil.stock_history.filter(
                            history_type='check_in'
                        ).aggregate(total=Sum('weight'))['total'] or 0)
                        
                        used_weight = clean_float_value(coil.stock_history.filter(
                            history_type='check_out'
                        ).aggregate(total=Sum('weight'))['total'] or 0)
                        
                        total_count = clean_float_value(coil.stock_history.filter(
                            history_type='check_in'
                        ).aggregate(total=Sum('quantity'))['total'] or 0)
                        
                        used_count = clean_float_value(coil.stock_history.filter(
                            history_type='check_out'
                        ).aggregate(total=Sum('quantity'))['total'] or 0)
                        
                        # Check if values changed
                        if (old_total_weight != total_weight or 
                            old_used_weight != used_weight or 
                            old_total_count != total_count or 
                            old_used_count != used_count):
                            
                            # Update stored values
                            coil.total_weight = total_weight
                            coil.used_weight = used_weight
                            coil.total_count = total_count
                            coil.used_count = used_count
                            coil.save(update_fields=[
                                'total_weight', 'used_weight', 
                                'total_count', 'used_count'
                            ])
                            
                            results['coils']['updated'] += 1
                            results['coils']['details'].append({
                                'id': coil.id,
                                'name': coil.coil_name,
                                'old_values': {
                                    'total_weight': old_total_weight,
                                    'used_weight': old_used_weight,
                                    'total_count': old_total_count,
                                    'used_count': old_used_count
                                },
                                'new_values': {
                                    'total_weight': total_weight,
                                    'used_weight': used_weight,
                                    'total_count': total_count,
                                    'used_count': used_count
                                }
                            })
                
                # Update Raw Materials
                if model_type in ['all', 'raw_material']:
                    raw_materials = RawMaterial.objects.all()
                    if item_id and model_type == 'raw_material':
                        raw_materials = raw_materials.filter(id=item_id)
                    
                    for raw_material in raw_materials:
                        results['raw_materials']['processed'] += 1
                        
                        # Get current values
                        old_total_weight = clean_float_value(raw_material.total_weight)
                        old_used_weight = clean_float_value(raw_material.used_weight)
                        old_total_quantity = clean_float_value(raw_material.total_quantity)
                        old_used_quantity = clean_float_value(raw_material.used_quantity)
                        
                        # Calculate new totals
                        total_weight = clean_float_value(raw_material.stock_history.filter(
                            history_type='check_in'
                        ).aggregate(total=Sum('weight'))['total'] or 0)
                        
                        used_weight = clean_float_value(raw_material.stock_history.filter(
                            history_type='check_out'
                        ).aggregate(total=Sum('weight'))['total'] or 0)
                        
                        total_quantity = clean_float_value(raw_material.stock_history.filter(
                            history_type='check_in'
                        ).aggregate(total=Sum('quantity'))['total'] or 0)
                        
                        used_quantity = clean_float_value(raw_material.stock_history.filter(
                            history_type='check_out'
                        ).aggregate(total=Sum('quantity'))['total'] or 0)
                        
                        # Check if values changed
                        if (old_total_weight != total_weight or 
                            old_used_weight != used_weight or 
                            old_total_quantity != total_quantity or 
                            old_used_quantity != used_quantity):
                            
                            # Update stored values
                            raw_material.total_weight = total_weight
                            raw_material.used_weight = used_weight
                            raw_material.total_quantity = total_quantity
                            raw_material.used_quantity = used_quantity
                            raw_material.save(update_fields=[
                                'total_weight', 'used_weight', 
                                'total_quantity', 'used_quantity'
                            ])
                            
                            results['raw_materials']['updated'] += 1
                            results['raw_materials']['details'].append({
                                'id': raw_material.id,
                                'name': raw_material.raw_material_name,
                                'old_values': {
                                    'total_weight': old_total_weight,
                                    'used_weight': old_used_weight,
                                    'total_quantity': old_total_quantity,
                                    'used_quantity': old_used_quantity
                                },
                                'new_values': {
                                    'total_weight': total_weight,
                                    'used_weight': used_weight,
                                    'total_quantity': total_quantity,
                                    'used_quantity': used_quantity
                                }
                            })
                
                # Update Products
                if model_type in ['all', 'product']:
                    products = Product.objects.all()
                    if item_id and model_type == 'product':
                        products = products.filter(id=item_id)
                    
                    for product in products:
                        results['products']['processed'] += 1
                        
                        # Get current values
                        old_total_weight = clean_float_value(product.total_weight)
                        old_used_weight = clean_float_value(product.used_weight)
                        old_total_quantity = clean_float_value(product.total_quantity)
                        old_out_quantity = clean_float_value(product.out_quantity)
                        
                        # Calculate new totals
                        total_quantity = clean_float_value(product.stock_history.filter(
                            history_type='check_in'
                        ).aggregate(total=Sum('quantity'))['total'] or 0)
                        
                        out_quantity = clean_float_value(product.stock_history.filter(
                            history_type='check_out'
                        ).aggregate(total=Sum('quantity'))['total'] or 0)
                        
                        total_weight = clean_float_value(product.stock_history.filter(
                            history_type='check_in'
                        ).aggregate(total=Sum('weight'))['total'] or 0)
                        
                        used_weight = clean_float_value(product.stock_history.filter(
                            history_type='check_out'
                        ).aggregate(total=Sum('weight'))['total'] or 0)
                        
                        # Check if values changed
                        if (old_total_weight != total_weight or 
                            old_used_weight != used_weight or 
                            old_total_quantity != total_quantity or 
                            old_out_quantity != out_quantity):
                            
                            # Update stored values
                            product.total_weight = total_weight
                            product.used_weight = used_weight
                            product.total_quantity = total_quantity
                            product.out_quantity = out_quantity
                            product.save(update_fields=[
                                'total_weight', 'used_weight', 
                                'total_quantity', 'out_quantity'
                            ])
                            
                            results['products']['updated'] += 1
                            results['products']['details'].append({
                                'id': product.id,
                                'name': product.product_name,
                                'old_values': {
                                    'total_weight': old_total_weight,
                                    'used_weight': old_used_weight,
                                    'total_quantity': old_total_quantity,
                                    'out_quantity': old_out_quantity
                                },
                                'new_values': {
                                    'total_weight': total_weight,
                                    'used_weight': used_weight,
                                    'total_quantity': total_quantity,
                                    'out_quantity': out_quantity
                                }
                            })
                
                # Calculate summary
                total_processed = (
                    results['coils']['processed'] + 
                    results['raw_materials']['processed'] + 
                    results['products']['processed']
                )
                
                total_updated = (
                    results['coils']['updated'] + 
                    results['raw_materials']['updated'] + 
                    results['products']['updated']
                )
                
                execution_time = time.time() - start_time
                
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Inventory stats update completed",
                    "data": {
                        "summary": {
                            "total_processed": total_processed,
                            "total_updated": total_updated,
                            "execution_time_seconds": round(execution_time, 2)
                        },
                        "results": results
                    }
                }, status=status.HTTP_200_OK)
                
        except Exception as e:
            import traceback
            return Response({
                "success": False,
                "status": 500,
                "message": f"An error occurred: {str(e)}",
                "error_type": type(e).__name__,
                "traceback": traceback.format_exc()
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)                

#script to update all the weights inside the inventory history
class UpdateSheetWeightsView(APIView):
    # Constants for density calculation
    STEEL_DENSITY = 7865  # kg/m³
    MM3_TO_M3 = 1e-9  # Conversion factor from mm³ to m³
    permission_classes = [IsAuthenticated]

    def calculate_weight_kg(self, length_mm, width_mm, thickness_mm, quantity=1):
        """Calculate weight in kg based on dimensions and density"""
        # Calculate volume in mm³
        volume_mm3 = length_mm * width_mm * thickness_mm * quantity
        # Convert to m³
        volume_m3 = volume_mm3 * self.MM3_TO_M3
        # Calculate weight using density
        weight_kg = volume_m3 * self.STEEL_DENSITY
        return weight_kg

    def kg_to_tonnes(self, kg_weight):
        """Convert kg to tonnes"""
        return kg_weight / 1000

    def post(self, request):
        try:
            # Get all raw materials with "sheet" in their name
            raw_materials = RawMaterial.objects.filter(
                raw_material_name__icontains='sheet'
            )
            
            # Get all products
            products = Product.objects.all()
            
            # Initialize counters for reporting
            raw_material_updates = []
            product_updates = []
            errors = []
            
            with transaction.atomic():
                # Process raw materials
                for raw_material in raw_materials:
                    try:
                        # Get all checkout history entries for this raw material
                        checkout_histories = RawMaterialStockHistory.objects.filter(
                            raw_material=raw_material,
                            history_type='check_out'
                        )
                        
                        for history in checkout_histories:
                            # Calculate the correct weight based on dimensions and quantity
                            weight_kg = self.calculate_weight_kg(
                                raw_material.blank_size,
                                raw_material.slit_size,
                                raw_material.thickness,
                                history.quantity
                            )
                            weight_tonnes = self.kg_to_tonnes(weight_kg)
                            
                            # Update the history entry with the correct weight
                            old_weight = history.weight
                            history.weight = weight_tonnes
                            history.save()
                            
                            raw_material_updates.append({
                                'raw_material_id': raw_material.id,
                                'raw_material_name': raw_material.raw_material_name,
                                'history_id': history.id,
                                'quantity': history.quantity,
                                'old_weight': old_weight,
                                'new_weight': weight_tonnes
                            })
                    
                    except Exception as e:
                        errors.append({
                            'raw_material_id': raw_material.id,
                            'raw_material_name': raw_material.raw_material_name,
                            'error': str(e)
                        })
                
                # Process products
                for product in products:
                    try:
                        # Get the process sequences for this product - using the correct field name 'sequence'
                        process_sequences = ProcessSequence.objects.filter(product=product)
                        
                        # Skip if no process sequence or more than one
                        if not process_sequences.exists() or process_sequences.count() > 1:
                            continue
                            
                        # Get the first (and only) process sequence
                        process_sequence = process_sequences.first()
                        
                        # Get all steps for this process sequence - using the correct field name 'sequence'
                        steps = ProcessStep.objects.filter(sequence=process_sequence).order_by('step_number')
                        
                        # Skip if no steps or more than one step
                        if not steps.exists() or steps.count() > 1:
                            continue
                            
                        # Get the single step
                        first_step = steps.first()
                        
                        # Get the raw material from the step
                        raw_material = None
                        if first_step.input_type == 'raw_material' and first_step.input_raw_material:
                            raw_material = first_step.input_raw_material
                        # elif first_step.input_type == 'coil' and first_step.input_coil:
                        #     # If input is a coil, we need to find a raw material derived from this coil
                        #     coil_raw_materials = RawMaterial.objects.filter(coil=first_step.input_coil)
                        #     if coil_raw_materials.exists():
                        #         raw_material = coil_raw_materials.first()
                        
                        if not raw_material:
                            continue
                            
                        # Get all checkin history entries for this product
                        checkin_histories = ProductStockHistory.objects.filter(
                            product=product,
                            history_type='check_in'
                        )
                        
                        for history in checkin_histories:
                            # Calculate the correct weight based on raw material dimensions and product quantity
                            weight_kg = self.calculate_weight_kg(
                                raw_material.blank_size,
                                raw_material.slit_size,
                                raw_material.thickness,
                                history.quantity
                            )
                            weight_tonnes = self.kg_to_tonnes(weight_kg)
                            
                            # Calculate scrap weight if scrap quantity exists
                            scrap_weight_tonnes = None
                            if hasattr(history, 'checkin_scrap_quantity') and history.checkin_scrap_quantity:
                                scrap_weight_kg = self.calculate_weight_kg(
                                    raw_material.blank_size,
                                    raw_material.slit_size,
                                    raw_material.thickness,
                                    history.checkin_scrap_quantity
                                )
                                scrap_weight_tonnes = self.kg_to_tonnes(scrap_weight_kg)
                            
                            # Update history entry
                            updates = {}
                            
                            # Update main weight if it exists
                            if hasattr(history, 'weight'):
                                old_weight = history.weight
                                history.weight = weight_tonnes
                                updates['weight'] = {'old': old_weight, 'new': weight_tonnes}
                            
                            # Update scrap weight if it exists
                            if hasattr(history, 'checkin_scrap_weight') and scrap_weight_tonnes is not None:
                                old_scrap_weight = history.checkin_scrap_weight
                                history.checkin_scrap_weight = scrap_weight_tonnes
                                updates['scrap_weight'] = {'old': old_scrap_weight, 'new': scrap_weight_tonnes}
                            
                            # Save changes if any updates were made
                            if updates:
                                history.save()
                                
                                product_updates.append({
                                    'product_id': product.id,
                                    'product_name': product.product_name,
                                    'raw_material_id': raw_material.id,
                                    'raw_material_name': raw_material.raw_material_name,
                                    'history_id': history.id,
                                    'quantity': history.quantity,
                                    'scrap_quantity': history.checkin_scrap_quantity if hasattr(history, 'checkin_scrap_quantity') else None,
                                    'updates': updates
                                })
                    
                    except Exception as e:
                        errors.append({
                            'product_id': product.id,
                            'product_name': product.product_name,
                            'error': str(e)
                        })


            
            return Response({
                'success': True,
                'message': 'Updated weights for sheet materials and related products',
                'details': {
                    'raw_materials_updated': len(raw_material_updates),
                    'products_updated': len(product_updates),
                    'error_count': len(errors),
                    'raw_material_updates': raw_material_updates,
                    'product_updates': product_updates,
                    'errors': errors
                }
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)