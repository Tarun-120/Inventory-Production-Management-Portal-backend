import os
import django
import sys
import time
import math
from datetime import timedelta

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_portal.settings')
django.setup()

from django.db import transaction
from django.db.models import Q, Sum
from inventory.models import RawMaterial, Coil, ProductStockHistory

def clean_float_value(value):
    """Convert value to float, handling None and other types."""
    if value is None:
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0

def update_scrap_stats(model_type='all', item_id=None):
    """
    Update total scrap quantity and weight for raw materials and coils.
    
    Args:
        model_type (str): Type of model to update: 'all', 'raw_material', or 'coil'
        item_id (int): Specific item ID to update (optional)
    """
    start_time = time.time()
    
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
        }
    }
    
    with transaction.atomic():
        # Update Raw Materials
        if model_type in ['all', 'raw_material']:
            raw_materials = RawMaterial.objects.all()
            if item_id and model_type == 'raw_material':
                raw_materials = raw_materials.filter(id=item_id)
            
            print(f"Processing {raw_materials.count()} raw materials...")
            
            for raw_material in raw_materials:
                results['raw_materials']['processed'] += 1
                
                # Get current values
                old_total_scrap_quantity = clean_float_value(raw_material.total_scrap_quantity)
                old_total_scrap_weight = clean_float_value(raw_material.total_scrap_weight)
                
                # Find all product check-ins linked to this raw material's checkouts
                linked_product_checkins = ProductStockHistory.objects.filter(
                    linked_raw_material_checkout__raw_material=raw_material,
                    history_type='check_in'
                )
                
                # Calculate total scrap
                total_scrap_quantity = clean_float_value(linked_product_checkins.aggregate(
                    total=Sum('checkin_scrap_quantity')
                )['total'] or 0)
                
                total_scrap_weight = clean_float_value(linked_product_checkins.aggregate(
                    total=Sum('checkin_scrap_weight')
                )['total'] or 0)
                
                # Check if values changed
                if (old_total_scrap_quantity != total_scrap_quantity or 
                    old_total_scrap_weight != total_scrap_weight):
                    
                    # Update stored values
                    raw_material.total_scrap_quantity = total_scrap_quantity
                    raw_material.total_scrap_weight = total_scrap_weight
                    raw_material.save(update_fields=[
                        'total_scrap_quantity', 'total_scrap_weight'
                    ])
                    
                    results['raw_materials']['updated'] += 1
                    results['raw_materials']['details'].append({
                        'id': raw_material.id,
                        'name': raw_material.raw_material_name,
                        'old_values': {
                            'total_scrap_quantity': old_total_scrap_quantity,
                            'total_scrap_weight': old_total_scrap_weight
                        },
                        'new_values': {
                            'total_scrap_quantity': total_scrap_quantity,
                            'total_scrap_weight': total_scrap_weight
                        }
                    })
                    
                    print(f"Updated raw material {raw_material.id}: {raw_material.raw_material_name} - "
                          f"Scrap quantity: {old_total_scrap_quantity} → {total_scrap_quantity}, "
                          f"Scrap weight: {old_total_scrap_weight} → {total_scrap_weight}")
        
        # Update Coils
        if model_type in ['all', 'coil']:
            coils = Coil.objects.all()
            if item_id and model_type == 'coil':
                coils = coils.filter(id=item_id)
            
            print(f"Processing {coils.count()} coils...")
            
            for coil in coils:
                results['coils']['processed'] += 1
                
                # Get current values
                old_total_scrap_quantity = clean_float_value(coil.total_scrap_quantity)
                old_total_scrap_weight = clean_float_value(coil.total_scrap_weight)
                
                # Find all product check-ins linked to this coil's checkouts
                linked_product_checkins = ProductStockHistory.objects.filter(
                    linked_coil_checkout__coil=coil,
                    history_type='check_in'
                )
                
                # Calculate total scrap
                total_scrap_quantity = clean_float_value(linked_product_checkins.aggregate(
                    total=Sum('checkin_scrap_quantity')
                )['total'] or 0)
                
                total_scrap_weight = clean_float_value(linked_product_checkins.aggregate(
                    total=Sum('checkin_scrap_weight')
                )['total'] or 0)
                
                # Check if values changed
                if (old_total_scrap_quantity != total_scrap_quantity or 
                    old_total_scrap_weight != total_scrap_weight):
                    
                    # Update stored values
                    coil.total_scrap_quantity = total_scrap_quantity
                    coil.total_scrap_weight = total_scrap_weight
                    coil.save(update_fields=[
                        'total_scrap_quantity', 'total_scrap_weight'
                    ])
                    
                    results['coils']['updated'] += 1
                    results['coils']['details'].append({
                        'id': coil.id,
                        'name': coil.coil_name,
                        'old_values': {
                            'total_scrap_quantity': old_total_scrap_quantity,
                            'total_scrap_weight': old_total_scrap_weight
                        },
                        'new_values': {
                            'total_scrap_quantity': total_scrap_quantity,
                            'total_scrap_weight': total_scrap_weight
                        }
                    })
                    
                    print(f"Updated coil {coil.id}: {coil.coil_name} - "
                          f"Scrap quantity: {old_total_scrap_quantity} → {total_scrap_quantity}, "
                          f"Scrap weight: {old_total_scrap_weight} → {total_scrap_weight}")
    
    # Calculate summary
    total_processed = (
        results['coils']['processed'] + 
        results['raw_materials']['processed']
    )
    
    total_updated = (
        results['coils']['updated'] + 
        results['raw_materials']['updated']
    )
    
    execution_time = time.time() - start_time
    
    print(f"\nScrap stats update completed in {round(execution_time, 2)} seconds")
    print(f"Total processed: {total_processed}")
    print(f"Total updated: {total_updated}")
    print(f"Raw materials: {results['raw_materials']['processed']} processed, {results['raw_materials']['updated']} updated")
    print(f"Coils: {results['coils']['processed']} processed, {results['coils']['updated']} updated")
    
    return results

if __name__ == "__main__":
    # Parse command line arguments
    model_type = 'all'
    item_id = None
    
    if len(sys.argv) > 1:
        model_type = sys.argv[1]
    
    if len(sys.argv) > 2:
        try:
            item_id = int(sys.argv[2])
        except ValueError:
            print(f"Error: item_id must be an integer, got '{sys.argv[2]}'")
            sys.exit(1)
    
    # Run the update
    update_scrap_stats(model_type, item_id)
