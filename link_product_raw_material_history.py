import os
import django
import sys
from datetime import timedelta

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_portal.settings')
django.setup()

from django.db.models import Q
from inventory.models import ProductStockHistory, RawMaterialStockHistory
from django.utils import timezone

def clean_float_value(value):
    """Convert value to float, handling None and other types."""
    if value is None:
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0

def format_date(date_obj):
    if date_obj:
        return date_obj.strftime("%Y-%m-%d %H:%M:%S")
    return "Not available"

def find_matches_by_timestamp():
    # Get all product check-ins without linked raw material checkout
    unlinked_product_checkins = ProductStockHistory.objects.filter(
        history_type='check_in',
        linked_raw_material_checkout__isnull=True
    )
    
    print(f"===== FOUND {unlinked_product_checkins.count()} UNLINKED PRODUCT CHECK-INS =====\n")
    
    # Track matches for summary
    exact_matches = 0
    time_window_matches = 0
    no_matches = 0
    
    # Print detailed information for each unlinked product check-in
    for i, product_checkin in enumerate(unlinked_product_checkins, 1):
        print(f"\n{'='*80}")
        print(f"UNLINKED PRODUCT CHECK-IN #{i} (ID: {product_checkin.id})")
        print(f"{'='*80}")
        
        # Product information
        product = product_checkin.product
        product_name = product.product_name if product else "Unknown"
        
        print(f"PRODUCT DETAILS:")
        print(f"  - Name: {product_name}")
        print(f"  - ID: {product.id if product else 'N/A'}")
        print(f"  - Quantity: {product_checkin.quantity}")
        print(f"  - Created At: {format_date(product_checkin.created_at)}")
        
        # Find raw material checkouts with matching timestamp (within 1 minute)
        if product_checkin.created_at:
            # Define time window (1 minute before and after)
            time_before = product_checkin.created_at - timedelta(minutes=1)
            time_after = product_checkin.created_at + timedelta(minutes=1)
            
            # First try exact timestamp match
            exact_timestamp_matches = RawMaterialStockHistory.objects.filter(
                history_type='check_out',
                created_at=product_checkin.created_at,
                resulting_product_entries__isnull=True
            )
            
            if exact_timestamp_matches.exists():
                print(f"\nFOUND {exact_timestamp_matches.count()} MATCHES WITH EXACT SAME TIMESTAMP:")
                for j, match in enumerate(exact_timestamp_matches, 1):
                    raw_material = match.raw_material
                    raw_material_name = raw_material.raw_material_name if raw_material else "Unknown"
                    
                    print(f"  MATCH #{j} (ID: {match.id}):")
                    print(f"  - Raw Material: {raw_material_name} (ID: {raw_material.id if raw_material else 'N/A'})")
                    print(f"  - Quantity: {match.quantity}")
                    print(f"  - Weight: {match.weight}")
                    print(f"  - Created At: {format_date(match.created_at)}")
                    print(f"  - Process Step: {match.process_step.id if match.process_step else 'None'}")
                    
                    # Calculate quantity difference as percentage
                    product_qty = clean_float_value(product_checkin.quantity)
                    raw_qty = clean_float_value(match.quantity)
                    if product_qty > 0 and raw_qty > 0:
                        diff_percent = abs(product_qty - raw_qty) / max(product_qty, raw_qty) * 100
                        print(f"  - Quantity Difference: {abs(product_qty - raw_qty)} ({diff_percent:.2f}%)")
                
                exact_matches += 1
            else:
                # If no exact match, try time window match
                time_window_matches_qs = RawMaterialStockHistory.objects.filter(
                    history_type='check_out',
                    created_at__gte=time_before,
                    created_at__lte=time_after,
                    resulting_product_entries__isnull=True
                ).order_by('created_at')
                
                if time_window_matches_qs.exists():
                    print(f"\nFOUND {time_window_matches_qs.count()} MATCHES WITHIN 1 MINUTE TIME WINDOW:")
                    for j, match in enumerate(time_window_matches_qs, 1):
                        raw_material = match.raw_material
                        raw_material_name = raw_material.raw_material_name if raw_material else "Unknown"
                        
                        # Calculate time difference in seconds
                        time_diff = abs((match.created_at - product_checkin.created_at).total_seconds())
                        
                        print(f"  MATCH #{j} (ID: {match.id}):")
                        print(f"  - Raw Material: {raw_material_name} (ID: {raw_material.id if raw_material else 'N/A'})")
                        print(f"  - Quantity: {match.quantity}")
                        print(f"  - Weight: {match.weight}")
                        print(f"  - Created At: {format_date(match.created_at)}")
                        print(f"  - Time Difference: {time_diff:.2f} seconds")
                        print(f"  - Process Step: {match.process_step.id if match.process_step else 'None'}")
                        
                        # Calculate quantity difference as percentage
                        product_qty = clean_float_value(product_checkin.quantity)
                        raw_qty = clean_float_value(match.quantity)
                        if product_qty > 0 and raw_qty > 0:
                            diff_percent = abs(product_qty - raw_qty) / max(product_qty, raw_qty) * 100
                            print(f"  - Quantity Difference: {abs(product_qty - raw_qty)} ({diff_percent:.2f}%)")
                    
                    time_window_matches += 1
                else:
                    print("\nNO MATCHING RAW MATERIAL CHECKOUTS FOUND WITHIN 1 MINUTE TIME WINDOW")
                    no_matches += 1
        else:
            print("\nNO CREATED_AT TIMESTAMP AVAILABLE FOR THIS PRODUCT CHECK-IN")
            no_matches += 1
        
        print(f"\n{'='*80}")
    
    # Print summary
    print(f"\n\n===== MATCHING SUMMARY =====")
    print(f"Total unlinked product check-ins: {unlinked_product_checkins.count()}")
    print(f"  - With exact timestamp matches: {exact_matches}")
    print(f"  - With matches within 1 minute: {time_window_matches}")
    print(f"  - With no matching checkouts: {no_matches}")

if __name__ == "__main__":
    find_matches_by_timestamp()
