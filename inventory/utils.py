from master.models import Unit


from master.models import Unit


def convert_units(value, from_unit_id, to_unit_id):
    """
    Generic function to convert values between units
    Returns tuple of (converted_value, success, error_message)
    """
    try:
        from_unit = Unit.objects.get(id=from_unit_id)
        to_unit = Unit.objects.get(id=to_unit_id)
        
        # If units are same, return original value
        if from_unit_id == to_unit_id:
            return value, True, None
        
        # Case 1: Direct conversion when one is base of another
        if from_unit.base_unit and from_unit.base_unit.id == to_unit_id:
            # Convert from source to its base unit (which is the target)
            if from_unit.is_base_unit_smaller:
                converted_value = value * from_unit.base_conversion_factor
            else:
                converted_value = value / from_unit.base_conversion_factor
            return converted_value, True, None
            
        if to_unit.base_unit and to_unit.base_unit.id == from_unit_id:
            # Convert from source (which is the base of target) to target
            if to_unit.is_base_unit_smaller:
                converted_value = value / to_unit.base_conversion_factor
            else:
                converted_value = value * to_unit.base_conversion_factor
            return converted_value, True, None
        
        # Case 2: Both have the same base unit
        if from_unit.base_unit and to_unit.base_unit and from_unit.base_unit.id == to_unit.base_unit.id:
            # Convert from source to common base unit
            if from_unit.is_base_unit_smaller:
                base_value = value * from_unit.base_conversion_factor
            else:
                base_value = value / from_unit.base_conversion_factor
                
            # Convert from common base unit to target
            if to_unit.is_base_unit_smaller:
                converted_value = base_value / to_unit.base_conversion_factor
            else:
                converted_value = base_value * to_unit.base_conversion_factor
                
            return converted_value, True, None
            
        # If we reach here, units are incompatible
        return None, False, "Cannot convert between incompatible units"
        
    except Unit.DoesNotExist:
        return None, False, "Invalid unit IDs"
    except Exception as e:
        return None, False, str(e)
