#!/usr/bin/env python
import os
import sys
import django
from django.db.models import Q

# Set up Django environment
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_portal.settings')
django.setup()

from inventory.models import (
    RawMaterial, RawMaterialStockHistory, 
    Product, ProductStockHistory
)
from django.db import transaction
from django.db.models import F

# Constants
DENSITY = 7865  # kg/m³
MM3_TO_M3 = 1e-9  # Conversion factor from mm³ to m³

def calculate_volume_mm3(length, width, thickness):
    """Calculate volume in mm³ from dimensions in mm"""
    return length * width * thickness

def calculate_weight_kg(volume_mm3):
    """Calculate weight in kg from volume in mm³"""
    volume_m3 = volume_mm3 * MM3_TO_M3
    return volume_m3 * DENSITY

def calculate_quantity_from_weight(weight_kg, volume_mm3):
    """Calculate quantity (number of pieces) from weight"""
    if volume_mm3 <= 0:
        return 0
    weight_per_piece_kg = calculate_weight_kg(volume_mm3)
    if weight_per_piece_kg <= 0:
        return 0
    return weight_kg / weight_per_piece_kg

def kg_to_tonnes(kg_weight):
    """Convert kg to tonnes"""
    return kg_weight / 1000

def update_raw_material_histories():
    """Update raw material stock histories with missing quantities or weights"""
    print("Processing raw material stock histories...")
    
    # Get all raw materials that are sheets (not coils)
    raw_materials = RawMaterial.objects.filter(
        Q(raw_material_name__icontains='sheet') | 
        Q(raw_material_description__icontains='sheet')
    ).exclude(
        Q(raw_material_name__icontains='coil') | 
        Q(raw_material_description__icontains='coil')
    )
    
    total_updated = 0
    
    with transaction.atomic():
        for raw_material in raw_materials:
            # Calculate volume in mm³
            volume_mm3 = calculate_volume_mm3(
                raw_material.blank_size,
                raw_material.slit_size,
                raw_material.thickness
            )
            
            # Get histories with missing quantity or weight
            histories = RawMaterialStockHistory.objects.filter(
                raw_material=raw_material
            ).filter(
                Q(quantity__isnull=True) | Q(quantity=0) | 
                Q(weight__isnull=True) | Q(weight=0)
            )
            
            for history in histories:
                updated = False
                
                # If weight exists but quantity is missing
                if (history.weight and history.weight > 0 and 
                    (not history.quantity or history.quantity == 0)):
                    history.quantity = calculate_quantity_from_weight(
                        history.weight * 1000,  # Convert tonnes to kg
                        volume_mm3
                    )
                    updated = True
                
                # If quantity exists but weight is missing
                elif (history.quantity and history.quantity > 0 and 
                      (not history.weight or history.weight == 0)):
                    weight_kg = calculate_weight_kg(volume_mm3 * history.quantity)
                    history.weight = kg_to_tonnes(weight_kg)
                    updated = True
                
                if updated:
                    history.save()
                    total_updated += 1
                    print(f"Updated raw material history ID {history.id} for {raw_material.raw_material_name}")
    
    print(f"Total raw material histories updated: {total_updated}")
    return total_updated

def update_product_histories():
    """Update product stock histories with missing quantities or weights"""
    print("Processing product stock histories...")
    
    total_updated = 0
    
    with transaction.atomic():
        for product in Product.objects.all():
            # Try to find a process step that uses this product as output
            from process.models import ProcessStep
            step = ProcessStep.objects.filter(
                output_product=product,
                output_type='product'
            ).first()
            
            if not step or not step.input_raw_material:
                print(f"Skipping product {product.product_name}: No process step or input raw material found")
                continue
            
            # Use the input raw material's dimensions to calculate volume
            raw_material = step.input_raw_material
            
            # Calculate volume in mm³
            volume_mm3 = calculate_volume_mm3(
                raw_material.blank_size,
                raw_material.slit_size,
                raw_material.thickness
            )
            
            # Get histories with missing quantity or weight
            histories = ProductStockHistory.objects.filter(
                product=product
            ).filter(
                Q(quantity__isnull=True) | Q(quantity=0) | 
                Q(weight__isnull=True) | Q(weight=0)
            )
            
            for history in histories:
                updated = False
                
                # If weight exists but quantity is missing
                if (history.weight and history.weight > 0 and 
                    (not history.quantity or history.quantity == 0)):
                    history.quantity = calculate_quantity_from_weight(
                        history.weight * 1000,  # Convert tonnes to kg
                        volume_mm3
                    )
                    updated = True
                
                # If quantity exists but weight is missing
                elif (history.quantity and history.quantity > 0 and 
                      (not history.weight or history.weight == 0)):
                    weight_kg = calculate_weight_kg(volume_mm3 * history.quantity)
                    history.weight = kg_to_tonnes(weight_kg)
                    updated = True
                
                if updated:
                    history.save()
                    total_updated += 1
                    print(f"Updated product history ID {history.id} for {product.product_name}")
    
    print(f"Total product histories updated: {total_updated}")
    return total_updated

def main():
    print("Starting calculation of missing quantities and weights...")
    
    raw_material_updates = update_raw_material_histories()
    product_updates = update_product_histories()
    
    print("\nSummary:")
    print(f"Raw material histories updated: {raw_material_updates}")
    print(f"Product histories updated: {product_updates}")
    print(f"Total records updated: {raw_material_updates + product_updates}")
    print("Process completed successfully.")

if __name__ == "__main__":
    main()
