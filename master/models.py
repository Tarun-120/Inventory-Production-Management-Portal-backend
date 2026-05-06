from django.db import models
from django.conf import settings
from accounts.models import User
class BaseModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        User,  # Reference to the User model
        on_delete=models.CASCADE,
        related_name="%(class)s_created_by"
    )

    class Meta:
        abstract = True  # Makes this model abstract, so it won't create a database table
        
class Unit(models.Model):
    """
    Model for storing all the Units
    unit has a field base_unit which is used to map other related units
    if base_unit is smaller than the unit, then make is_base_unit_smaller flag true
    """
    UNIT_TYPE_CHOICES = (('DISTANCE', 'DISTANCE'), ('WEIGHT', 'WEIGHT'), ('NUMBER', 'NUMBER'), ('CURRENT', 'CURRENT'), ('VOLTAGE', 'VOLTAGE'), ('CAPACITY', 'CAPACITY'), ('ENERGY', 'ENERGY'))
    symbol = models.CharField(max_length=10)
    name = models.CharField(max_length=40)
    type = models.CharField(max_length=20, choices=UNIT_TYPE_CHOICES)
    base_unit = models.ForeignKey('Unit', null=True, blank=True, on_delete=models.CASCADE)
    is_base_unit_smaller = models.BooleanField(default=True)
    base_conversion_factor = models.IntegerField(default=1)