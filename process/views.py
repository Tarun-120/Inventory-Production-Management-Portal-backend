from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from master.models import Unit
from .models import ProcessSequence, ProcessStep, StepInput, StepOutput
from inventory.models import Coil, CoilStockHistory, Product, ProductStockHistory, RawMaterial, RawMaterialStockHistory
from rest_framework.permissions import IsAuthenticated
from django.db.models import F, Value, CharField
from rest_framework.pagination import PageNumberPagination
from django.core.paginator import Paginator

def is_sequence_used(sequence_id):
    sequence = ProcessSequence.objects.get(id=sequence_id, is_active=True)
                
    # Check if any steps in this sequence have been used in stock history
    steps_in_sequence = ProcessStep.objects.filter(sequence=sequence, is_active=True)
    
    # Check if any of these steps have been used in stock history
    used_in_history = (
        RawMaterialStockHistory.objects.filter(process_step__in=steps_in_sequence).exists() or
        ProductStockHistory.objects.filter(process_step__in=steps_in_sequence).exists() or
        CoilStockHistory.objects.filter(process_step__in=steps_in_sequence).exists()
    )
    return used_in_history

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 30
    page_size_query_param = 'page_size'
    max_page_size = 100
    
#to make a process sequence for a product
class ProcessSequenceView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        try:
            data = request.data.get('sequence_data')
            if not data.get('product_id'):
                return Response({
                    "success": False,
                    "message": "product_id is required parameter"
                }, status=status.HTTP_400_BAD_REQUEST)

            product = Product.objects.get(id=data['product_id'])
            sequence = ProcessSequence.objects.create(
                name=data['name'],
                description=data.get('description', ''),
                product=product,
                created_by=request.user
            )
            
            return Response({
                "success": True,
                "data": {
                    'id': sequence.id,
                    'name': sequence.name,
                    'product_id': product.id
                }
            }, status=status.HTTP_201_CREATED)
        except Product.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Product with id {data['product_id']} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def delete(self, request, sequence_id):
        try:
            sequence = ProcessSequence.objects.get(id=sequence_id,is_active=True)
            sequence.is_active = False
            sequence.save()
            return Response({
                "success": True,
                "message": "Process sequence deleted successfully"
            }, status=status.HTTP_200_OK)
        except ProcessSequence.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Process sequence with id {sequence_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#to add steps to the sequence
class ProcessStepManageView(APIView):
    #API to add steps to a sequence with additional logic
    def post(self, request, sequence_id):
        try:
            with transaction.atomic():  # Add transaction to ensure all-or-nothing operation
                used_in_history = is_sequence_used(sequence_id)
                data = request.data.get('step_data')
                if used_in_history:
                    return Response({
                        "success": False,
                        "message": "This sequence has been used in production. Steps cannot be modified."
                    }, status=status.HTTP_400_BAD_REQUEST)
                    
                sequence = ProcessSequence.objects.get(id=sequence_id, is_active=True)
                
                # Get requested step number, default to last position if not specified
                requested_step_number = data.get('step_number', ProcessStep.objects.filter(sequence=sequence, is_active=True).count() + 1)
                requested_step_number = min(requested_step_number, ProcessStep.objects.filter(sequence=sequence, is_active=True).count() + 1)
                
                # Shift existing steps to make room for new step
                ProcessStep.objects.filter(
                    sequence=sequence,
                    step_number__gte=requested_step_number,
                    is_active=True
                ).update(step_number=F('step_number') + 1)
                
                # Create new step at requested position
                step = ProcessStep.objects.create(
                    sequence=sequence,
                    step_number=requested_step_number,
                    name=data['name'],
                    description=data.get('description', ''),
                    created_by=request.user
                )
                
                # Process inputs (can be an array)
                inputs_data = data.get('inputs', [])
                if not isinstance(inputs_data, list):
                    inputs_data = [inputs_data]
                    
                for input_data in inputs_data:
                    input_type = input_data.get('input_type')
                    input_id = input_data.get('input_id')
                    
                    # Validate input exists before creating relationship
                    if input_type == 'raw_material':
                        try:
                            RawMaterial.objects.get(id=input_id)
                        except RawMaterial.DoesNotExist:
                            raise ValueError(f"Raw material with ID {input_id} does not exist")
                    elif input_type == 'coil':
                        try:
                            Coil.objects.get(id=input_id)
                        except Coil.DoesNotExist:
                            raise ValueError(f"Coil with ID {input_id} does not exist")
                    elif input_type == 'product':
                        try:
                            Product.objects.get(id=input_id)
                        except Product.DoesNotExist:
                            raise ValueError(f"Product with ID {input_id} does not exist")
                    else:
                        raise ValueError(f"Invalid input type: {input_type}")
                    
                    step_input = StepInput(
                        step=step,
                        input_type=input_type,
                        created_by=request.user
                    )
                    
                    # Set the appropriate field based on input_type
                    if input_type == 'raw_material':
                        step_input.raw_material_id = input_id
                    elif input_type == 'coil':
                        step_input.coil_id = input_id
                    elif input_type == 'product':
                        step_input.product_id = input_id
                        
                    step_input.save()
                
                # Process outputs (can be an array)
                outputs_data = data.get('outputs', [])
                if not isinstance(outputs_data, list):
                    outputs_data = [outputs_data]
                    
                for output_data in outputs_data:
                    output_type = output_data.get('output_type')
                    output_id = output_data.get('output_id')
                    
                    # Validate output exists before creating relationship
                    if output_type == 'raw_material':
                        try:
                            RawMaterial.objects.get(id=output_id)
                        except RawMaterial.DoesNotExist:
                            raise ValueError(f"Raw material with ID {output_id} does not exist")
                    elif output_type == 'coil':
                        try:
                            Coil.objects.get(id=output_id)
                        except Coil.DoesNotExist:
                            raise ValueError(f"Coil with ID {output_id} does not exist")
                    elif output_type == 'product':
                        try:
                            Product.objects.get(id=output_id)
                        except Product.DoesNotExist:
                            raise ValueError(f"Product with ID {output_id} does not exist")
                    else:
                        raise ValueError(f"Invalid output type: {output_type}")
                    
                    step_output = StepOutput(
                        step=step,
                        output_type=output_type,
                        created_by=request.user
                    )
                    
                    # Set the appropriate field based on output_type
                    if output_type == 'raw_material':
                        step_output.raw_material_id = output_id
                    elif output_type == 'coil':
                        step_output.coil_id = output_id
                    elif output_type == 'product':
                        step_output.product_id = output_id
                        
                    step_output.save()
                
                return Response({
                    "success": True,
                    "data": {
                        'id': step.id,
                        'name': step.name,
                        'step_number': step.step_number
                    }
                }, status=status.HTTP_201_CREATED)
        except ProcessSequence.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Process sequence with id {sequence_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except ValueError as e:
            # Handle validation errors separately
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    #API to udate existing steps like changing its descriptiob n all also changing the inputs and the outputs of the step    
    def put(self, request, sequence_id):
        try:
            with transaction.atomic():  # Add transaction to ensure all-or-nothing operation
                used_in_history = is_sequence_used(sequence_id)
                if used_in_history:
                    return Response({
                        "success": False,
                        "message": "This sequence has been used in production. Steps cannot be modified."
                    }, status=status.HTTP_400_BAD_REQUEST)
                    
                step_data = request.data.get('step_data')
                step_id = step_data.get('id')
                if not step_id:
                    return Response({
                        "success": False,
                        "message": "Step ID is required for updating."
                    }, status=status.HTTP_400_BAD_REQUEST)
                    
                if not ProcessSequence.objects.get(id=sequence_id, is_active=True).steps.filter(id=step_id, is_active=True).exists():
                    return Response({
                        "success": False,
                        "message": "Step not found or not active in the sequence."
                    }, status=status.HTTP_404_NOT_FOUND)
                    
                step = ProcessStep.objects.get(id=step_id, is_active=True)
                
                # Update basic step fields, but exclude step_number to prevent reordering
                allowed_fields = ['name', 'description']
                for field in allowed_fields:
                    if field in step_data:
                        setattr(step, field, step_data[field])
                
                step.save()
                
                # Handle inputs update if provided
                if 'inputs' in step_data:
                    inputs_data = step_data['inputs']
                    if not isinstance(inputs_data, list):
                        inputs_data = [inputs_data]
                    
                    # Remove existing inputs
                    step.inputs.all().delete()
                    
                    # Add new inputs
                    for input_data in inputs_data:
                        input_type = input_data.get('input_type')
                        input_id = input_data.get('input_id')
                        
                        # Validate input exists before creating relationship
                        if input_type == 'raw_material':
                            try:
                                print("Raw Material ID:", input_id)
                                RawMaterial.objects.get(pk=input_id)
                            except RawMaterial.DoesNotExist:
                                raise ValueError(f"Raw material with ID {input_id} does not exist")
                        elif input_type == 'coil':
                            try:
                                Coil.objects.get(id=input_id)
                            except Coil.DoesNotExist:
                                raise ValueError(f"Coil with ID {input_id} does not exist")
                        elif input_type == 'product':
                            try:
                                Product.objects.get(id=input_id)
                            except Product.DoesNotExist:
                                raise ValueError(f"Product with ID {input_id} does not exist")
                        else:
                            raise ValueError(f"Invalid input type: {input_type}")
                        
                        step_input = StepInput(
                            step=step,
                            input_type=input_type,
                            created_by=request.user
                        )
                        
                        # Set the appropriate field based on input_type
                        if input_type == 'raw_material':
                            step_input.raw_material_id = input_id
                        elif input_type == 'coil':
                            step_input.coil_id = input_id
                        elif input_type == 'product':
                            step_input.product_id = input_id
                            
                        step_input.save()
                
                # Handle outputs update if provided
                if 'outputs' in step_data:
                    outputs_data = step_data['outputs']
                    if not isinstance(outputs_data, list):
                        outputs_data = [outputs_data]
                    
                    # Remove existing outputs
                    step.outputs.all().delete()
                    
                    # Add new outputs
                    for output_data in outputs_data:
                        output_type = output_data.get('output_type')
                        output_id = output_data.get('output_id')
                        
                        # Validate output exists before creating relationship
                        if output_type == 'raw_material':
                            try:
                                RawMaterial.objects.get(id=output_id)
                            except RawMaterial.DoesNotExist:
                                raise ValueError(f"Raw material with ID {output_id} does not exist")
                        elif output_type == 'coil':
                            try:
                                Coil.objects.get(id=output_id)
                            except Coil.DoesNotExist:
                                raise ValueError(f"Coil with ID {output_id} does not exist")
                        elif output_type == 'product':
                            try:
                                Product.objects.get(id=output_id)
                            except Product.DoesNotExist:
                                raise ValueError(f"Product with ID {output_id} does not exist")
                        else:
                            raise ValueError(f"Invalid output type: {output_type}")
                        
                        step_output = StepOutput(
                            step=step,
                            output_type=output_type,
                            created_by=request.user
                        )
                        
                        # Set the appropriate field based on output_type
                        if output_type == 'raw_material':
                            step_output.raw_material_id = output_id
                        elif output_type == 'coil':
                            step_output.coil_id = output_id
                        elif output_type == 'product':
                            step_output.product_id = output_id
                            
                        step_output.save()
                
                return Response({
                    "success": True,
                    "message": "Process step updated successfully"
                }, status=status.HTTP_200_OK)
        except ProcessStep.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Process step with id {step_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except ValueError as e:
            # Handle validation errors separately
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        # except Exception as e:
           
        #     return Response({
        #         "success": False,
        #         "message": str(e)
        #     }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def delete(self, request, sequence_id, step_id):
        try:
            with transaction.atomic():
                used_in_history = is_sequence_used(sequence_id)
                if used_in_history:
                    return Response({
                        "success": False,
                        "message": "This sequence has been used in production. Steps cannot be modified."
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                proccess_sequence = ProcessSequence.objects.get(id=sequence_id, is_active=True)
                if not proccess_sequence:
                    return Response({
                        "success": False,
                        "message": "Sequence not found"
                    }, status=status.HTTP_404_NOT_FOUND)
                    
                if not proccess_sequence.steps.filter(id=step_id, is_active=True).exists():
                    return Response({
                        "success": False,
                        "message": "Step not found or not active in the sequence."
                    }, status=status.HTTP_404_NOT_FOUND)
                    
                step = ProcessStep.objects.get(id=step_id, is_active=True)
                deleted_step_number = step.step_number
                
                # Soft delete the step
                step.is_active = False
                step.inputs.all().update(is_active=False)
                step.outputs.all().update(is_active=False)
                step.save()
                
                # Reorder remaining steps
                ProcessStep.objects.filter(
                    sequence_id=sequence_id,
                    step_number__gt=deleted_step_number,
                    is_active=True
                ).update(step_number=F('step_number') - 1)
                
                return Response({
                    "success": True,
                    "message": "Process step deleted successfully"
                }, status=status.HTTP_200_OK)
        except ProcessStep.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Process step with id {step_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except ProcessSequence.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Process sequence with id {sequence_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#to show all the sequences in the db
class ProcessSequenceStepsView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, fetch_type):
        id = request.query_params.get('id')
        try:
            if fetch_type == 'sequence':
                # Fetch sequences for a product
                if id is not None:
                    product = Product.objects.get(id=id)
                    raw_material_id = request.query_params.get('raw_material_id')
                    coil_id = request.query_params.get('coil_id')

                    # Base query for active sequences for this product
                    sequences = ProcessSequence.objects.filter(
                        product=product,
                        is_active=True,
                    )

                    # Filter sequences that have steps with the specified raw material or coil input
                    if raw_material_id:
                        sequences = sequences.filter(
                            steps__inputs__input_type='raw_material',
                            steps__inputs__raw_material_id=raw_material_id,
                            steps__is_active=True
                        ).distinct()
                    elif coil_id:
                        sequences = sequences.filter(
                            steps__inputs__input_type='coil',
                            steps__inputs__coil_id=coil_id,
                            steps__is_active=True
                        ).distinct()
            
                    # Filter to only include sequences with exactly one step
                    sequences_with_single_step = []
                    for sequence in sequences:
                        step_count = ProcessStep.objects.filter(
                            sequence=sequence,
                            is_active=True
                        ).count()
                        
                        if step_count == 1:
                            sequences_with_single_step.append(sequence)
                    sequences_data = []
                    for sequence in sequences:
                        sequences_data.append({
                            'sequence_id': sequence.id,
                            'sequence_name': sequence.name,
                            'sequence_description': sequence.description,
                            'product': sequence.product.product_name
                        })
                    
                    return Response({
                        "success": True,
                        "status": 200,
                        "message": "Product sequences fetched successfully",
                        "data": {
                            "product_id": product.id,
                            "product_name": product.product_name,
                            "sequences": sequences_data
                        }
                    }, status=status.HTTP_200_OK)
                else:
                    # Get the page number and items per page
                    per_page = 30
                    page = request.query_params.get('page', 1)
                    try:
                        page = int(page)
                    except ValueError:
                        page = 1

                    # First paginate the sequences at the database level
                    sequences = ProcessSequence.objects.filter(is_active=True)
                    total_count = sequences.count()
                    paginator = Paginator(sequences, per_page)

                    if page > paginator.num_pages:
                        return Response({
                            "success": False,
                            "status": 404,
                            "message": f"Page {page} does not exist. Total pages: {paginator.num_pages}"
                        }, status=status.HTTP_404_NOT_FOUND)

                    # Get only the sequences for the current page
                    page_sequences = paginator.get_page(page)

                    # Now build the data for just this page
                    sequences_data = []
                    for sequence in page_sequences:

                        # Get all steps for this sequence
                        steps = ProcessStep.objects.filter(sequence=sequence, is_active=True)
                        no_of_steps = steps.count()
                        
                        sequences_data.append({
                            'sequence_id': sequence.id,
                            'sequence_name': sequence.name,
                            'sequence_description': sequence.description,
                            'product': sequence.product.product_name,
                            'no_of_steps': no_of_steps,
                            'is_editable': not is_sequence_used(sequence.id)
                        })
                    # Return the paginated response
                    return Response({
                        "success": True,
                        "status": 200,
                        "message": "All sequences fetched successfully",
                        "data": {
                            'total_count': total_count,
                            'total_pages': paginator.num_pages,
                            'current_page': page,
                            'results': sequences_data
                        }
                    }, status=status.HTTP_200_OK)
                
            elif fetch_type == 'steps':
                # Fetch steps for a sequence
                sequence = ProcessSequence.objects.get(id=id)
                steps = ProcessStep.objects.filter(
                    sequence=sequence,
                    is_active=True
                ).order_by('step_number')
                
                steps_data = []
                for step in steps:
                    # Get the first input for this step (if any)
                    step_input = step.inputs.first()
                    input_type = step_input.input_type if step_input else None
                    input_material = None
                    
                    if step_input:
                        if step_input.input_type == 'raw_material' and step_input.raw_material:
                            input_material = {
                                'id': step_input.raw_material.id,
                                'name': step_input.raw_material.raw_material_name
                            }
                        elif step_input.input_type == 'coil' and step_input.coil:
                            input_material = {
                                'id': step_input.coil.id,
                                'name': step_input.coil.coil_name
                            }
                        elif step_input.input_type == 'product' and step_input.product:
                            input_material = {
                                'id': step_input.product.id,
                                'name': step_input.product.product_name
                            }
                    
                    # Get the first output for this step (if any)
                    step_output = step.outputs.first()
                    output_type = step_output.output_type if step_output else None
                    output_material = None
                    
                    if step_output:
                        if step_output.output_type == 'raw_material' and step_output.raw_material:
                            output_material = {
                                'id': step_output.raw_material.id,
                                'name': step_output.raw_material.raw_material_name
                            }
                        elif step_output.output_type == 'coil' and step_output.coil:
                            output_material = {
                                'id': step_output.coil.id,
                                'name': step_output.coil.coil_name
                            }
                        elif step_output.output_type == 'product' and step_output.product:
                            output_material = {
                                'id': step_output.product.id,
                                'name': step_output.product.product_name
                            }
                    
                    steps_data.append({
                        'id': step.id,
                        'name': step.name,
                        'description': step.description,
                        'step_number': step.step_number,
                        'input_type': input_type,
                        'input_material': input_material,
                        'output_type': output_type,
                        'output_material': output_material
                    })
                
                return Response({
                    "success": True,
                    "status": 200,
                    "message": "Sequence steps fetched successfully",
                    "data": {
                        "sequence_id": sequence.id,
                        "sequence_name": sequence.name,
                        "steps": steps_data
                    }
                }, status=status.HTTP_200_OK)         
            else:
                return Response({
                    "success": False,
                    "status": 400,
                    "message": "Invalid fetch type. Must be 'sequence' or 'steps'"
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except (Product.DoesNotExist, ProcessSequence.DoesNotExist):
            return Response({
                "success": False,
                "status": 404,
                "message": f"{'Product' if fetch_type == 'sequence' else 'Sequence'} not found"
            }, status=status.HTTP_404_NOT_FOUND)
            
        except Exception as e:
            return Response({
                "success": False,
                "status": 500,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class SequenceStepsDetailView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, sequence_id):
        try:
            # Get the sequence
            sequence = ProcessSequence.objects.get(id=sequence_id, is_active=True)
            
            # Get all active steps in this sequence, ordered by step_number
            steps = ProcessStep.objects.filter(
                sequence=sequence,
                is_active=True
            ).order_by('step_number')
            
            steps_data = []
            for step in steps:
                # Get all inputs for this step
                inputs = StepInput.objects.filter(step=step, is_active=True)
                inputs_data = []
                
                for input_item in inputs:
                    input_data = {
                        'id': input_item.id,
                        'input_type': input_item.input_type,
                    }
                    
                    # Add specific input details based on type
                    if input_item.input_type == 'raw_material' and input_item.raw_material:
                        input_data['input_id'] = input_item.raw_material.id
                        input_data['name'] = input_item.raw_material.raw_material_name
                        input_data['description'] = input_item.raw_material.raw_material_description
                    elif input_item.input_type == 'coil' and input_item.coil:
                        input_data['input_id'] = input_item.coil.id
                        input_data['name'] = input_item.coil.coil_name
                        input_data['description'] = input_item.coil.coil_description
                    elif input_item.input_type == 'product' and input_item.product:
                        input_data['input_id'] = input_item.product.id
                        input_data['name'] = input_item.product.product_name
                        input_data['description'] = input_item.product.product_description
                    
                    inputs_data.append(input_data)
                
                # Get all outputs for this step
                outputs = StepOutput.objects.filter(step=step, is_active=True)
                outputs_data = []
                
                for output_item in outputs:
                    output_data = {
                        'id': output_item.id,
                        'output_type': output_item.output_type,
                    }
                    
                    # Add specific output details based on type
                    if output_item.output_type == 'raw_material' and output_item.raw_material:
                        output_data['output_id'] = output_item.raw_material.id
                        output_data['name'] = output_item.raw_material.raw_material_name
                        output_data['description'] = output_item.raw_material.raw_material_description
                    elif output_item.output_type == 'coil' and output_item.coil:
                        output_data['output_id'] = output_item.coil.id
                        output_data['name'] = output_item.coil.coil_name
                        output_data['description'] = output_item.coil.coil_description
                    elif output_item.output_type == 'product' and output_item.product:
                        output_data['output_id'] = output_item.product.id
                        output_data['name'] = output_item.product.product_name
                        output_data['description'] = output_item.product.product_description
                    
                    outputs_data.append(output_data)
                
                # Add step data with its inputs and outputs
                steps_data.append({
                    'id': step.id,
                    'name': step.name,
                    'description': step.description,
                    'step_number': step.step_number,
                    'inputs': inputs_data,
                    'outputs': outputs_data,
                    'created_at': step.created_at,
                    'created_by': step.created_by.username if step.created_by else None
                })
            
            is_editable = not is_sequence_used(sequence.id)
            
            return Response({
                "success": True,
                "message": "Sequence steps retrieved successfully",
                "data": {
                    "sequence": {
                        "id": sequence.id,
                        "name": sequence.name,
                        "description": sequence.description,
                        "product": {
                            "id": sequence.product.id,
                            "name": sequence.product.product_name
                        },
                        "is_editable": is_editable,
                        "created_at": sequence.created_at,
                        "created_by": sequence.created_by.username if sequence.created_by else None
                    },
                    "steps": steps_data
                }
            }, status=status.HTTP_200_OK)
            
        except ProcessSequence.DoesNotExist:
            return Response({
                "success": False,
                "message": f"Process sequence with id {sequence_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                                
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
import pandas as pd
from datetime import datetime
from django.db import transaction
import re
# Convert kg to tonnes
def kg_to_tonnes(kg_weight):
    return kg_weight / 1000

def parse_dimensions(sheet_name):
    # More flexible pattern to handle various formats:
    # - Optional space or dash after "Sheet"
    # - Dimensions separated by 'x', 'X', or '*'
    # - Optional spaces around separators
    # - Optional quotes at the end
    pattern = r'Sheet\s*-?\s*(\d+\.?\d*)\s*[xX*]\s*(\d+\.?\d*)\s*[xX*]\s*(\d+\.?\d*)\"?'
    match = re.match(pattern, sheet_name.strip())
    
    if match:
        blank_size, slit_size, thickness = map(float, match.groups())
        return blank_size, slit_size, thickness
    
    # Try alternative format with no space between Sheet and dash
    pattern2 = r'Sheet-\s*(\d+\.?\d*)\s*[xX*]\s*(\d+\.?\d*)\s*[xX*]\s*(\d+\.?\d*)\"?'
    match = re.match(pattern2, sheet_name.strip())
    
    if match:
        blank_size, slit_size, thickness = map(float, match.groups())
        return blank_size, slit_size, thickness
    
    raise ValueError(f"Unable to parse dimensions from sheet name: {sheet_name}")

def parse_date(date_str):
    # If already datetime object or pandas timestamp
    if isinstance(date_str, (datetime, pd.Timestamp)):
        return date_str.replace(year=2025)
        
    date_formats = [
        '%d-%b-%y',      # 02-Mar-25
        '%d-%b',         # 26-Feb
        '%d-%m-%Y',      # 02-07-2025
        '%m/%d/%Y',      # 1/30/2025
        '%Y-%m-%d %H:%M:%S'  # 2025-02-26 00:00:00
    ]
    
    # Convert to string if not already
    date_str = str(date_str)
    
    for date_format in date_formats:
        try:
            parsed_date = datetime.strptime(date_str, date_format)
            parsed_date = parsed_date.replace(year=2025)
            return parsed_date
        except ValueError:
            continue
    
    raise ValueError(f"Unable to parse date: {date_str}")

def process_excel_row(row):
    return {
        'date': parse_date(row['Date']),
        'raw_material_name': row['Raw Material'],
        'checkout_quantity': float(row['Checkout']),
        'product_name': row['Product'],
        'checkin_quantity': float(row['Checkin']),
        'step_name': row['Proccess Step'],
        'sequence_name': row['Proccess Sequence']
    }
# Constants for density calculation
STEEL_DENSITY = 7865  # kg/m³
MM3_TO_M3 = 1e-9  # Conversion factor from mm³ to m³

def calculate_weight_kg(length_mm, width_mm, thickness_mm, quantity=1):
    """Calculate weight in kg based on dimensions and density"""
    # Calculate volume in mm³
    volume_mm3 = length_mm * width_mm * thickness_mm * quantity
    # Convert to m³
    volume_m3 = volume_mm3 * MM3_TO_M3
    # Calculate weight using density
    weight_kg = volume_m3 * STEEL_DENSITY
    return weight_kg

def kg_to_tonnes(kg_weight):
    """Convert kg to tonnes"""
    return kg_weight / 1000

#script to connect raw_materials to products using a sequence
class ProcessExcelUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            excel_file = request.FILES.get('file')
            
            if not excel_file:
                return Response({
                    "success": False,
                    "message": "Excel file is required"
                }, status=status.HTTP_400_BAD_REQUEST)
                
            df = pd.read_excel(excel_file)
            # Initialize report tracking
            processing_report = {
                'matched_sheets': [],
                'new_sheets': [],
                'total_processed': 0,
                'duplicate_steps_avoided': 0
            }
            
            # In your ProcessExcelUploadView class:
            with transaction.atomic():
                for _, row in df.iterrows():
                    data = process_excel_row(row)
                    mm_unit = Unit.objects.get(symbol='mm')
                    tonne_unit = Unit.objects.get(symbol='T')
                    number_unit = Unit.objects.get(symbol='nos')
                    # Check if we're dealing with a coil or raw material
                    is_coil = data['raw_material_name'].lower() == 'coil'
                    
                    if is_coil:
                        # For coils, use the provided Slit Size and Thickness directly
                        slit_size = float(data.get('Slit Size', 0))
                        thickness = float(data.get('Thickness', 0))
                        
                        # Check if coil exists
                        existing_coil = Coil.objects.filter(
                            thickness=thickness,
                            slit_size=slit_size,
                            thickness_unit=mm_unit,
                            slit_size_unit=mm_unit
                        ).first()

                        coil_created = False
                        if existing_coil:
                            coil = existing_coil
                            processing_report['matched_coils'].append({
                                'coil_name': f"Coil {slit_size}mm x {thickness}mm",
                                'matched_id': existing_coil.id,
                                'dimensions': {
                                    'thickness': thickness,
                                    'slit_size': slit_size
                                }
                            })
                        # else:
                        #     coil = Coil.objects.create(
                        #         coil_name=f"Coil {slit_size}mm x {thickness}mm",
                        #         coil_description=data.get('raw_material_description', ''),
                        #         thickness=thickness,
                        #         thickness_unit=mm_unit,
                        #         slit_size=slit_size,
                        #         slit_size_unit=mm_unit,
                        #         weight_unit=tonne_unit,
                        #         quantity_unit=number_unit,
                        #         created_by=request.user
                        #     )
                        #     coil_created = True
                        #     processing_report['new_coils'].append({
                        #         'coil_name': f"Coil {slit_size}mm x {thickness}mm",
                        #         'created_id': coil.id,
                        #         'dimensions': {
                        #             'thickness': thickness,
                        #             'slit_size': slit_size
                        #         }
                        #     })
                        
                        # Check if product exists
                        product, product_created = Product.objects.get_or_create(
                            product_name=data['product_name'],
                            defaults={
                                'created_by': request.user,
                                'weight_unit': tonne_unit,
                                'quantity_unit': number_unit,
                            }
                        )

                        sequence = ProcessSequence.objects.get_or_create(
                            name=data['sequence_name'],
                            product=product,
                            defaults={
                                'description': data['sequence_name'],
                                'created_by': request.user
                            }
                        )[0]

                        # Check if a step with the same input/output already exists in this sequence
                        existing_step = None
                        for step in ProcessStep.objects.filter(sequence=sequence, is_active=True):
                            # Check if this step has a coil input and product output matching our data
                            has_matching_input = step.inputs.filter(input_type='coil', coil=coil).exists()
                            has_matching_output = step.outputs.filter(output_type='product', product=product).exists()
                            
                            if has_matching_input and has_matching_output:
                                existing_step = step
                                break

                        if existing_step:
                            step = existing_step
                            processing_report['duplicate_steps_avoided'] += 1
                        else:
                            # Create new step
                            step = ProcessStep.objects.create(
                                sequence=sequence,
                                name=data['step_name'],
                                step_number=1,
                                description=data['step_name'],
                                created_by=request.user
                            )
                            
                            # Create input
                            StepInput.objects.create(
                                step=step,
                                input_type='coil',
                                coil=coil,
                                created_by=request.user
                            )
                            
                            # Create output
                            StepOutput.objects.create(
                                step=step,
                                output_type='product',
                                product=product,
                                created_by=request.user
                            )
                            
                            processing_report['total_processed'] += 1
                    else:
                        blank_size, slit_size, thickness = parse_dimensions(data['raw_material_name'])
                        
                        # Check if raw material exists
                        existing_raw_material = RawMaterial.objects.filter(
                            thickness=thickness,
                            slit_size=slit_size,
                            blank_size=blank_size,
                            thickness_unit=mm_unit,
                            slit_size_unit=mm_unit,
                            blank_size_unit=mm_unit
                        ).first()

                        raw_material_created = False
                        if existing_raw_material:
                            raw_material = existing_raw_material
                            processing_report['matched_sheets'].append({
                                'raw_material_name': data['raw_material_name'],
                                'matched_id': existing_raw_material.id,
                                'dimensions': {
                                    'thickness': thickness,
                                    'slit_size': slit_size,
                                    'blank_size': blank_size
                                }
                            })
                        else:
                            raw_material = RawMaterial.objects.create(
                                raw_material_name=data['raw_material_name'],
                                raw_material_description=data.get('raw_material_description', ''),
                                thickness=thickness,
                                thickness_unit=mm_unit,
                                slit_size=slit_size,
                                slit_size_unit=mm_unit,
                                blank_size=blank_size,
                                blank_size_unit=mm_unit,
                                weight_unit=tonne_unit,
                                quantity_unit=number_unit,
                                created_by=request.user
                            )
                            raw_material_created = True
                            processing_report['new_sheets'].append({
                                'raw_material_name': data['raw_material_name'],
                                'created_id': raw_material.id,
                                'dimensions': {
                                    'thickness': thickness,
                                    'slit_size': slit_size,
                                    'blank_size': blank_size
                                }
                            })

                        # Check if product exists
                        product, product_created = Product.objects.get_or_create(
                            product_name=data['product_name'],
                            defaults={
                                'created_by': request.user,
                                'weight_unit': tonne_unit,
                                'quantity_unit': number_unit,
                            }
                        )

                        sequence = ProcessSequence.objects.get_or_create(
                            name=data['sequence_name'],
                            product=product,
                            defaults={
                                'description': data['sequence_name'],
                                'created_by': request.user
                            }
                        )[0]

                        # Check if a step with the same input/output already exists in this sequence
                        existing_step = None
                        for step in ProcessStep.objects.filter(sequence=sequence, is_active=True):
                            # Check if this step has a raw material input and product output matching our data
                            has_matching_input = step.inputs.filter(input_type='raw_material', raw_material=raw_material).exists()
                            has_matching_output = step.outputs.filter(output_type='product', product=product).exists()
                            
                            if has_matching_input and has_matching_output:
                                existing_step = step
                                break

                        if existing_step:
                            step = existing_step
                        else:
                            # Create new step
                            step = ProcessStep.objects.create(
                                sequence=sequence,
                                name=data['step_name'],
                                step_number=1,
                                description=data['step_name'],
                                created_by=request.user
                            )
                            
                            # Create input
                            StepInput.objects.create(
                                step=step,
                                input_type='raw_material',
                                raw_material=raw_material,
                                created_by=request.user
                            )
                            
                            # Create output
                            StepOutput.objects.create(
                                step=step,
                                output_type='product',
                                product=product,
                                created_by=request.user
                            )

                    # # Create stock history entries only if raw material or product is new
                    # if raw_material_created:
                    #     # Calculate raw material weight based on dimensions and density
                    #     raw_material_weight_kg = calculate_weight_kg(
                    #         raw_material.blank_size,
                    #         raw_material.slit_size,
                    #         raw_material.thickness,
                    #         data['checkout_quantity']
                    #     )
                    #     raw_material_weight_tonnes = kg_to_tonnes(raw_material_weight_kg)

                    #     # Create raw material stock history
                    #     RawMaterialStockHistory.objects.create(
                    #         raw_material=raw_material,
                    #         history_type='check_in',
                    #         quantity=data['checkout_quantity'],
                    #         weight=raw_material_weight_tonnes,  # Weight in tonnes
                    #         # process_step=step,
                    #         created_by=request.user,
                    #         created_at=data['date']
                    #     )

                    # if product_created:
                    #     # Calculate product weight based on dimensions and density
                    #     product_weight_kg = calculate_weight_kg(
                    #         raw_material.blank_size,
                    #         raw_material.slit_size,
                    #         raw_material.thickness,
                    #         data['checkin_quantity']
                    #     )
                    #     product_weight_tonnes = kg_to_tonnes(product_weight_kg)

                        # # Create product stock history
                        # ProductStockHistory.objects.create(
                        #     product=product,
                        #     history_type='check_in',
                        #     quantity=data['checkin_quantity'],
                        #     weight=product_weight_tonnes,  # Weight in tonnes
                        #     process_step=step,
                        #     created_by=request.user,
                        #     created_at=data['date']
                        # )

            return Response({
                "success": True,
                "message": "Excel data processed successfully",
                "report": {
                    "total_processed": processing_report['total_processed'],
                    "matched_sheets_count": len(processing_report['matched_sheets']),
                    "new_sheets_count": len(processing_report['new_sheets']),
                    "duplicate_steps_avoided": processing_report.get('duplicate_steps_avoided', 0),
                    "matched_sheets": processing_report['matched_sheets'],
                    "new_sheets": processing_report['new_sheets']
                }
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#script to correct all the products raw_materials
class ProcessCorrectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            excel_file = request.FILES.get('file')
            is_correction = request.data.get('correction', 'false').lower() == 'true'
            
            if not excel_file and not is_correction:
                return Response({
                    "success": False,
                    "message": "Excel file is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Handle correction mode
            if is_correction:
                # Correct mappings with proper product names and raw materials
                correction_mappings = [
                    {"product": "G1057L76W", "correct_raw_material": "Sheet -1057x135x0.8"},
                    {"product": "G1067L52W", "correct_raw_material": "Sheet -1067x135x0.8"},
                    {"product": "G380L72W", "correct_raw_material": "Sheet -380x135x0.8"},
                    {"product": "G380L76W", "correct_raw_material": "Sheet -380x135x0.8"},
                    {"product": "G380L86W", "correct_raw_material": "Sheet -380x135x0.8"},
                    {"product": "RC2320L30H", "correct_raw_material": "Sheet -2320x135x0.8"},
                    {"product": "RC487L30H", "correct_raw_material": "Sheet -487x430x0.8"},
                    {"product": "RI-35", "correct_raw_material": "Sheet -365x135x0.8"},
                    {"product": "RI30H", "correct_raw_material": "Sheet -365x135x0.8"},
                    {"product": "Skin Rail 2500L50H", "correct_raw_material": "Sheet -2500x163x1.2"}
                ]
                
                # Initialize report tracking
                correction_report = {
                    'corrected_steps': [],
                    'failed_corrections': [],
                    'total_processed': 0
                }
                
                mm_unit = Unit.objects.get(symbol='mm')
                tonne_unit = Unit.objects.get(symbol='T')
                
                with transaction.atomic():
                    for index, mapping in enumerate(correction_mappings):
                        try:
                            product_name = mapping["product"]
                            correct_raw_material_name = mapping["correct_raw_material"]
                            
                            # Find the product
                            product = Product.objects.get(product_name=product_name)
                            
                            # Parse dimensions from the correct raw material name
                            blank_size, slit_size, thickness = parse_dimensions(correct_raw_material_name)
                            
                            # Find or create the correct raw material
                            correct_raw_material, created = RawMaterial.objects.get_or_create(
                                thickness=thickness,
                                slit_size=slit_size,
                                blank_size=blank_size,
                                thickness_unit=mm_unit,
                                slit_size_unit=mm_unit,
                                blank_size_unit=mm_unit,
                                defaults={
                                    'raw_material_name': correct_raw_material_name,
                                    'raw_material_description': f'Raw material for {product_name}',
                                    'weight_unit': tonne_unit,
                                    'created_by': request.user
                                }
                            )
                            
                            # Find all process steps for this product
                            product_steps = ProcessStep.objects.filter(
                                output_type='product',
                                output_product=product,
                                is_active=True
                            )
                            
                            # Update steps to use the correct raw material
                            corrected_count = 0
                            for step in product_steps:
                                # Update the step to use the correct raw material
                                step.input_type = 'raw_material'
                                step.input_raw_material = correct_raw_material
                                step.input_coil = None  # Clear any coil reference
                                step.save()
                                corrected_count += 1
                            
                            # If no steps were found for this product, create a new one
                            if corrected_count == 0:
                                # Find or create a sequence for this product
                                sequence = ProcessSequence.objects.get_or_create(
                                    name=f"Process for {product_name}",
                                    product=product,
                                    defaults={
                                        'description': f"Process sequence for {product_name}",
                                        'created_by': request.user
                                    }
                                )[0]
                                
                                # Create a new step
                                step = ProcessStep.objects.create(
                                    sequence=sequence,
                                    name=f"Convert {correct_raw_material_name} to {product_name}",
                                    step_number=1,
                                    description=f"Process {correct_raw_material_name} into {product_name}",
                                    input_type='raw_material',
                                    output_type='product',
                                    input_raw_material=correct_raw_material,
                                    output_product=product,
                                    created_by=request.user
                                )
                                corrected_count = 1
                            
                            correction_report['corrected_steps'].append({
                                'index': index,
                                'product': product_name,
                                'correct_raw_material': correct_raw_material_name,
                                'steps_corrected': corrected_count,
                                'raw_material_created': created
                            })
                            
                            correction_report['total_processed'] += 1
                            
                        except Exception as e:
                            correction_report['failed_corrections'].append({
                                'index': index,
                                'error': str(e),
                                'mapping': mapping
                            })
                
                # Clean up any unused raw materials with names like "Sheet -1057x135x0.9" through "Sheet -1057x135x0.17"
                incorrect_raw_materials = [
                    "Sheet -1057x135x0.9",
                    "Sheet -1057x135x0.10",
                    "Sheet -1057x135x0.11",
                    "Sheet -1057x135x0.12",
                    "Sheet -1057x135x0.13",
                    "Sheet -1057x135x0.14",
                    "Sheet -1057x135x0.15",
                    "Sheet -1057x135x0.16",
                    "Sheet -1057x135x0.17"
                ]
                
                deleted_raw_materials = []
                for raw_material_name in incorrect_raw_materials:
                    raw_material = RawMaterial.objects.filter(
                        raw_material_name=raw_material_name,
                    ).first()
                    
                    if raw_material and not ProcessStep.objects.filter(input_raw_material=raw_material, is_active=True).exists():

                        raw_material.delete()
                        deleted_raw_materials.append({
                            'id': raw_material.id,
                            'name': raw_material_name
                        })
                
                correction_report['deleted_raw_materials'] = deleted_raw_materials
                
                return Response({
                    "success": True,
                    "message": "Raw material corrections processed successfully",
                    "report": correction_report
                }, status=status.HTTP_200_OK)
            
            # Original excel processing logic
            df = pd.read_excel(excel_file)
            # Initialize report tracking
            processing_report = {
                'matched_sheets': [],
                'new_sheets': [],
                'total_processed': 0,
                'duplicate_steps_avoided': 0
            }
            
            # In your ProcessExcelUploadView class:
            with transaction.atomic():
                for _, row in df.iterrows():
                    data = process_excel_row(row)
                    mm_unit = Unit.objects.get(symbol='mm')
                    tonne_unit = Unit.objects.get(symbol='T')
                    number_unit = Unit.objects.get(symbol='Number')
                    
                    blank_size, slit_size, thickness = parse_dimensions(data['raw_material_name'])
                    
                    # Check if raw material exists
                    existing_raw_material = RawMaterial.objects.filter(
                        thickness=thickness,
                        slit_size=slit_size,
                        blank_size=blank_size,
                        thickness_unit=mm_unit,
                        slit_size_unit=mm_unit,
                        blank_size_unit=mm_unit
                    ).first()

                    raw_material_created = False
                    if existing_raw_material:
                        raw_material = existing_raw_material
                        processing_report['matched_sheets'].append({
                            'raw_material_name': data['raw_material_name'],
                            'matched_id': existing_raw_material.id,
                            'dimensions': {
                                'thickness': thickness,
                                'slit_size': slit_size,
                                'blank_size': blank_size
                            }
                        })
                    else:
                        raw_material = RawMaterial.objects.create(
                            raw_material_name=data['raw_material_name'],
                            raw_material_description=data.get('raw_material_description', ''),
                            thickness=thickness,
                            thickness_unit=mm_unit,
                            slit_size=slit_size,
                            slit_size_unit=mm_unit,
                            blank_size=blank_size,
                            blank_size_unit=mm_unit,
                            weight_unit=tonne_unit,
                            quantity_unit=number_unit,
                            created_by=request.user
                        )
                        raw_material_created = True
                        processing_report['new_sheets'].append({
                            'raw_material_name': data['raw_material_name'],
                            'created_id': raw_material.id,
                            'dimensions': {
                                'thickness': thickness,
                                'slit_size': slit_size,
                                'blank_size': blank_size
                            }
                        })

                    # Check if product exists
                    product, product_created = Product.objects.get_or_create(
                        product_name=data['product_name'],
                        defaults={
                            'created_by': request.user
                        }
                    )

                    sequence = ProcessSequence.objects.get_or_create(
                        name=data['sequence_name'],
                        product=product,
                        defaults={
                            'description': data['sequence_name'],
                            'created_by': request.user
                        }
                    )[0]

                    # Check if a step with the same input/output already exists in this sequence
                    existing_step = ProcessStep.objects.filter(
                        sequence=sequence,
                        input_type='raw_material',
                        output_type='product',
                        input_raw_material=raw_material,
                        output_product=product,
                        is_active=True
                    ).first()

                    if existing_step:
                        step = existing_step
                    else:
                        step = ProcessStep.objects.create(
                            sequence=sequence,
                            name=data['step_name'],
                            step_number=1,
                            description=data['step_name'],
                            input_type='raw_material',
                            output_type='product',
                            input_raw_material=raw_material,
                            output_product=product,
                            created_by=request.user
                        )

            return Response({
                "success": True,
                "message": "Excel data processed successfully",
                "report": {
                    "total_processed": processing_report['total_processed'],
                    "matched_sheets_count": len(processing_report['matched_sheets']),
                    "new_sheets_count": len(processing_report['new_sheets']),
                    "duplicate_steps_avoided": processing_report.get('duplicate_steps_avoided', 0),
                    "matched_sheets": processing_report['matched_sheets'],
                    "new_sheets": processing_report['new_sheets']
                }
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                "success": False,
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)