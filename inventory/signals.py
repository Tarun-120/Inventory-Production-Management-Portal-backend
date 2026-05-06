from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from inventory.models import CoilStockHistory, RawMaterialStockHistory, ProductStockHistory

@receiver(post_save, sender=CoilStockHistory)
def update_coil_stats_on_save(sender, instance, created, **kwargs):
    """
    Incrementally update coil stats when a stock history entry is created or updated
    """
    if not created:
        # If this is an update to an existing history entry, we need to handle it differently
        # This would require tracking the old values before the update
        # For simplicity, we'll recalculate the totals in this case
        update_coil_stats_full(instance.coil)
        return
    
    coil = instance.coil
    # Update based on history type
    if instance.history_type == 'check_in':
        coil.total_weight += instance.weight if instance.weight else 0
        coil.total_count += instance.quantity if instance.quantity else 0
    elif instance.history_type == 'check_out':
        coil.used_weight += instance.weight if instance.weight else 0
        coil.used_count += instance.quantity if instance.quantity else 0
        # Add direct scrap tracking for check-out if applicable
        if hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity:
            coil.used_scrap_quantity += instance.checkout_scrap_quantity
        if hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight:
            coil.used_scrap_weight += instance.checkout_scrap_weight
    # Save the changes
    update_fields = ['total_weight', 'used_weight', 'total_count', 'used_count']
    if instance.history_type == 'check_out' and (
        (hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity) or
        (hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight)
    ):
        update_fields.extend(['used_scrap_quantity', 'used_scrap_weight'])
    
    coil.save(update_fields=update_fields)

@receiver(post_delete, sender=CoilStockHistory)
def update_coil_stats_on_delete(sender, instance, **kwargs):
    """
    Incrementally update coil stats when a stock history entry is deleted
    """
    coil = instance.coil
    
    # Reverse the effect of the deleted entry
    if instance.history_type == 'check_in':
        coil.total_weight -= instance.weight if instance.weight else 0
        coil.total_count -= instance.quantity if instance.quantity else 0
    elif instance.history_type == 'check_out':
        coil.used_weight -= instance.weight if instance.weight else 0
        coil.used_count -= instance.quantity if instance.quantity else 0
        # Reverse direct scrap tracking for check-out if applicable
        if hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity:
            coil.used_scrap_quantity -= instance.checkout_scrap_quantity
        if hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight:
            coil.used_scrap_weight -= instance.checkout_scrap_weight

    
    # Save the changes
    update_fields = ['total_weight', 'used_weight', 'total_count', 'used_count']
    if instance.history_type == 'check_out' and (
        (hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity) or
        (hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight)
    ):
        update_fields.extend(['used_scrap_quantity', 'used_scrap_weight'])
    
    if any(field in ['total_scrap_quantity', 'total_scrap_weight'] for field in update_fields):
        update_fields.extend(['total_scrap_quantity', 'total_scrap_weight'])
    
    coil.save(update_fields=update_fields)

def update_coil_stats_full(coil):
    """Helper function to fully recalculate coil stats when needed"""
    from django.db.models import Sum
    
    # Recalculate totals
    total_weight = coil.stock_history.filter(
        history_type='check_in'
    ).aggregate(total=Sum('weight'))['total'] or 0
    
    used_weight = coil.stock_history.filter(
        history_type='check_out'
    ).aggregate(total=Sum('weight'))['total'] or 0
    
    total_count = coil.stock_history.filter(
        history_type='check_in'
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    used_count = coil.stock_history.filter(
        history_type='check_out'
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    # Calculate direct scrap totals from checkout
    used_scrap_quantity = coil.stock_history.filter(
        history_type='check_out'
    ).aggregate(total=Sum('checkout_scrap_quantity'))['total'] or 0
    
    used_scrap_weight = coil.stock_history.filter(
        history_type='check_out'
    ).aggregate(total=Sum('checkout_scrap_weight'))['total'] or 0
    
    # Update fields
    coil.total_weight = total_weight
    coil.used_weight = used_weight
    coil.total_count = total_count
    coil.used_count = used_count
    coil.used_scrap_quantity = used_scrap_quantity
    coil.used_scrap_weight = used_scrap_weight
    
    # Save the changes
    coil.save(update_fields=[
        'total_weight', 'used_weight', 'total_count', 'used_count',
        'used_scrap_quantity', 'used_scrap_weight'
    ])
    
# Similar approach for RawMaterial
@receiver(post_save, sender=RawMaterialStockHistory)
def update_raw_material_stats_on_save(sender, instance, created, **kwargs):
    if not created:
        update_raw_material_stats_full(instance.raw_material)
        return
    
    raw_material = instance.raw_material
    
    if instance.history_type == 'check_in':
        raw_material.total_weight += instance.weight if instance.weight else 0
        raw_material.total_quantity += instance.quantity if instance.quantity else 0
    elif instance.history_type == 'check_out':
        raw_material.used_weight += instance.weight if instance.weight else 0
        raw_material.used_quantity += instance.quantity if instance.quantity else 0
        # Add direct scrap tracking for check-out if applicable
        if hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity:
            raw_material.used_scrap_quantity += instance.checkout_scrap_quantity
        if hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight:
            raw_material.used_scrap_weight += instance.checkout_scrap_weight
    
    update_fields = ['total_weight', 'used_weight', 'total_quantity', 'used_quantity']
    if instance.history_type == 'check_out' and (
        (hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity) or
        (hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight)
    ):
        update_fields.extend(['used_scrap_quantity', 'used_scrap_weight'])
    
    raw_material.save(update_fields=update_fields)

@receiver(post_delete, sender=RawMaterialStockHistory)
def update_raw_material_stats_on_delete(sender, instance, **kwargs):
    raw_material = instance.raw_material
    
    if instance.history_type == 'check_in':
        raw_material.total_weight -= instance.weight if instance.weight else 0
        raw_material.total_quantity -= instance.quantity if instance.quantity else 0
    elif instance.history_type == 'check_out':
        raw_material.used_weight -= instance.weight if instance.weight else 0
        raw_material.used_quantity -= instance.quantity if instance.quantity else 0
        # Reverse direct scrap tracking for check-out if applicable
        if hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity:
            raw_material.used_scrap_quantity -= instance.checkout_scrap_quantity
        if hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight:
            raw_material.used_scrap_weight -= instance.checkout_scrap_weight
    
    # Ensure no negative values
    raw_material.total_weight = max(0, raw_material.total_weight)
    raw_material.used_weight = max(0, raw_material.used_weight)
    raw_material.total_quantity = max(0, raw_material.total_quantity)
    raw_material.used_quantity = max(0, raw_material.used_quantity)
    raw_material.used_scrap_quantity = max(0, raw_material.used_scrap_quantity)
    raw_material.used_scrap_weight = max(0, raw_material.used_scrap_weight)
    raw_material.total_scrap_quantity = max(0, raw_material.total_scrap_quantity)
    raw_material.total_scrap_weight = max(0, raw_material.total_scrap_weight)
    
    update_fields = ['total_weight', 'used_weight', 'total_quantity', 'used_quantity']
    if instance.history_type == 'check_out' and (
        (hasattr(instance, 'checkout_scrap_quantity') and instance.checkout_scrap_quantity) or
        (hasattr(instance, 'checkout_scrap_weight') and instance.checkout_scrap_weight)
    ):
        update_fields.extend(['used_scrap_quantity', 'used_scrap_weight'])
    
    if any(field in ['total_scrap_quantity', 'total_scrap_weight'] for field in update_fields):
        update_fields.extend(['total_scrap_quantity', 'total_scrap_weight'])
    
    raw_material.save(update_fields=update_fields)

def update_raw_material_stats_full(raw_material):
    from django.db.models import Sum
    
    total_weight = raw_material.stock_history.filter(
        history_type='check_in'
    ).aggregate(total=Sum('weight'))['total'] or 0
    
    # Regular material checkout (excluding scrap checkouts)
    used_weight = raw_material.stock_history.filter(
        history_type='check_out'
    ).exclude(
        checkout_scrap_quantity__isnull=False, 
        checkout_scrap_weight__isnull=False
    ).aggregate(total=Sum('weight'))['total'] or 0
    
    total_quantity = raw_material.stock_history.filter(
        history_type='check_in'
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    # Regular material checkout (excluding scrap checkouts)
    used_quantity = raw_material.stock_history.filter(
        history_type='check_out'
    ).exclude(
        checkout_scrap_quantity__isnull=False, 
        checkout_scrap_weight__isnull=False
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    # Calculate scrap usage
    used_scrap_quantity = raw_material.stock_history.filter(
        history_type='check_out',
        checkout_scrap_quantity__isnull=False
    ).aggregate(total=Sum('checkout_scrap_quantity'))['total'] or 0
    
    used_scrap_weight = raw_material.stock_history.filter(
        history_type='check_out',
        checkout_scrap_weight__isnull=False
    ).aggregate(total=Sum('checkout_scrap_weight'))['total'] or 0
    
    raw_material.total_weight = total_weight
    raw_material.used_weight = used_weight
    raw_material.total_quantity = total_quantity
    raw_material.used_quantity = used_quantity
    raw_material.used_scrap_quantity = used_scrap_quantity
    raw_material.used_scrap_weight = used_scrap_weight
    
    raw_material.save(update_fields=[
        'total_weight', 'used_weight', 'total_quantity', 'used_quantity',
        'used_scrap_quantity', 'used_scrap_weight'
    ])
    
# Similar approach for Product
@receiver(post_save, sender=ProductStockHistory)
def update_product_stats_on_save(sender, instance, created, **kwargs):
    if not created:
        update_product_stats_full(instance.product)
        return
    
    product = instance.product
    if instance.history_type == 'check_in':
        product.total_weight += instance.weight if instance.weight else 0
        product.total_quantity += instance.quantity if instance.quantity else 0
    elif instance.history_type == 'check_out':
        product.used_weight += instance.weight if instance.weight else 0
        product.out_quantity += instance.quantity if instance.quantity else 0
        if instance.checkout_scrap_quantity or instance.checkout_scrap_weight:
            # Update used scrap stats
            product.used_scrap_quantity += instance.checkout_scrap_quantity if instance.checkout_scrap_quantity else 0
            product.used_scrap_weight += instance.checkout_scrap_weight if instance.checkout_scrap_weight else 0
        else:
            # Regular product checkout
            product.used_weight += instance.weight if instance.weight else 0
            product.out_quantity += instance.quantity if instance.quantity else 0
    
    update_fields = ['total_weight', 'used_weight', 'total_quantity', 'out_quantity',
                     'used_scrap_quantity', 'used_scrap_weight']
    product.save(update_fields=update_fields)
    product.save(update_fields=['total_weight', 'used_weight', 'total_quantity', 'out_quantity'])

@receiver(post_delete, sender=ProductStockHistory)
def update_product_stats_on_delete(sender, instance, **kwargs):
    product = instance.product
    
    if instance.history_type == 'check_in':
        product.total_weight -= instance.weight if instance.weight else 0
        product.total_quantity -= instance.quantity if instance.quantity else 0
    elif instance.history_type == 'check_out':
        # If checkout_scrap fields are present, it means scrap was being used
        if instance.checkout_scrap_quantity or instance.checkout_scrap_weight:
            # Reverse used scrap stats
            product.used_scrap_quantity -= instance.checkout_scrap_quantity if instance.checkout_scrap_quantity else 0
            product.used_scrap_weight -= instance.checkout_scrap_weight if instance.checkout_scrap_weight else 0
        else:
            # Regular product checkout
            product.used_weight -= instance.weight if instance.weight else 0
            product.out_quantity -= instance.quantity if instance.quantity else 0
    
    # Ensure no negative values
    product.total_weight = max(0, product.total_weight)
    product.used_weight = max(0, product.used_weight)
    product.total_quantity = max(0, product.total_quantity)
    product.out_quantity = max(0, product.out_quantity)
    product.used_scrap_quantity = max(0, product.used_scrap_quantity)
    product.used_scrap_weight = max(0, product.used_scrap_weight)
    
    
    product.save(update_fields=['total_weight', 'used_weight', 'total_quantity', 'out_quantity', 'used_scrap_quantity', 'used_scrap_weight'])

def update_product_stats_full(product):
    from django.db.models import Sum
    
    # Regular check-ins (total inventory)
    total_quantity = product.stock_history.filter(
        history_type='check_in'
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    # Regular check-outs (excluding scrap checkouts)
    out_quantity = product.stock_history.filter(
        history_type='check_out'
    ).exclude(
        checkout_scrap_quantity__isnull=False, 
        checkout_scrap_weight__isnull=False
    ).aggregate(total=Sum('quantity'))['total'] or 0
    
    # Regular check-ins (total inventory)
    total_weight = product.stock_history.filter(
        history_type='check_in'
    ).aggregate(total=Sum('weight'))['total'] or 0
    
    # Regular check-outs (excluding scrap checkouts)
    used_weight = product.stock_history.filter(
        history_type='check_out'
    ).exclude(
        checkout_scrap_quantity__isnull=False, 
        checkout_scrap_weight__isnull=False
    ).aggregate(total=Sum('weight'))['total'] or 0
    
    # Calculate scrap usage
    used_scrap_quantity = product.stock_history.filter(
        history_type='check_out',
        checkout_scrap_quantity__isnull=False
    ).aggregate(total=Sum('checkout_scrap_quantity'))['total'] or 0
    
    used_scrap_weight = product.stock_history.filter(
        history_type='check_out',
        checkout_scrap_weight__isnull=False
    ).aggregate(total=Sum('checkout_scrap_weight'))['total'] or 0
    
    product.total_weight = total_weight
    product.used_weight = used_weight
    product.total_quantity = total_quantity
    product.out_quantity = out_quantity
    product.used_scrap_quantity = used_scrap_quantity
    product.used_scrap_weight = used_scrap_weight
    
    product.save(update_fields=[
        'total_weight', 'used_weight', 'total_quantity', 'out_quantity',
        'used_scrap_quantity', 'used_scrap_weight'
    ])

@receiver(post_save, sender=ProductStockHistory)
def update_scrap_stats_on_product_checkin(sender, instance, created, **kwargs):
    """
    When a product is checked in, update the scrap quantity and weight 
    in the linked raw material or coil.
    """
    print("Inside update_scrap_stats_on_product_checkin")
    # Only process check-ins with scrap data
    if instance.history_type == 'check_in' and hasattr(instance, 'checkin_scrap_quantity') and instance.checkin_scrap_quantity:
        # If linked to a raw material checkout
        if instance.linked_raw_material_checkout and instance.linked_raw_material_checkout.raw_material:
            raw_material = instance.linked_raw_material_checkout.raw_material
            
            # Simply add the scrap values to the totals
            raw_material.total_scrap_quantity = raw_material.total_scrap_quantity + instance.checkin_scrap_quantity
            raw_material.total_scrap_weight = raw_material.total_scrap_weight + instance.checkin_scrap_weight
            
            # Save only the scrap fields
            raw_material.save(update_fields=['total_scrap_quantity', 'total_scrap_weight'])
        
        # If linked to a coil checkout
        elif instance.linked_coil_checkout and instance.linked_coil_checkout.coil:
            coil = instance.linked_coil_checkout.coil
            
            # Simply add the scrap values to the totals
            coil.total_scrap_quantity = coil.total_scrap_quantity + instance.checkin_scrap_quantity
            coil.total_scrap_weight = coil.total_scrap_weight + instance.checkin_scrap_weight
            
            # Save only the scrap fields
            coil.save(update_fields=['total_scrap_quantity', 'total_scrap_weight'])