from django.db import models
from master.models import BaseModel
from inventory.models import RawMaterial, Coil, Product

class ProcessSequence(BaseModel):
    name = models.TextField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    product = models.ForeignKey("inventory.Product", on_delete=models.CASCADE, related_name="process_sequences")
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.name} - {self.product.item.name}"

class ProcessStep(BaseModel):
    # INPUT_TYPE_CHOICES = (
    #     ('raw_material', 'Raw Material'),
    #     ('coil', 'Coil')
    # )
    
    # OUTPUT_TYPE_CHOICES = (
    #     ('raw_material', 'Raw Material'),
    #     ('product', 'Product')
    # )

    sequence = models.ForeignKey(ProcessSequence, on_delete=models.CASCADE, related_name='steps')
    step_number = models.PositiveIntegerField()
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    
    # # Input configuration
    # input_type = models.CharField(max_length=20, choices=INPUT_TYPE_CHOICES)
    # input_raw_material = models.ForeignKey("inventory.RawMaterial", null=True, blank=True, on_delete=models.SET_NULL, related_name='as_input_steps')
    # # Input configuration
    # input_coil = models.ForeignKey("inventory.Coil", null=True, blank=True, on_delete=models.SET_NULL, related_name="as_input_steps")
    
    # # Output configuration
    # output_type = models.CharField(max_length=20, choices=OUTPUT_TYPE_CHOICES)
    # output_raw_material = models.ForeignKey("inventory.RawMaterial", null=True, blank=True, on_delete=models.SET_NULL, related_name='as_output_steps')
    #  # Output configuration
    # output_product = models.ForeignKey("inventory.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="as_output_steps")
    
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - Step {self.step_number} in {self.sequence.name}"

    class Meta:
        ordering = ['sequence', 'step_number']
        unique_together = ['sequence', 'step_number', 'is_active']
        
class StepInput(BaseModel):
    INPUT_TYPE_CHOICES = (
        ('raw_material', 'Raw Material'),
        ('coil', 'Coil'),
        ('product', 'Product')
    )
    
    step = models.ForeignKey(ProcessStep, on_delete=models.CASCADE, related_name='inputs')
    input_type = models.CharField(max_length=20, choices=INPUT_TYPE_CHOICES)
    is_active = models.BooleanField(default=True)
    # quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1.0)
    
    # References to different input types
    raw_material = models.ForeignKey("inventory.RawMaterial", null=True, blank=True, 
                                    on_delete=models.SET_NULL, related_name='as_step_inputs')
    coil = models.ForeignKey("inventory.Coil", null=True, blank=True, 
                            on_delete=models.SET_NULL, related_name="as_step_inputs")
    product = models.ForeignKey("inventory.Product", null=True, blank=True, 
                               on_delete=models.SET_NULL, related_name="as_step_inputs")
    
    def __str__(self):
        return f"Input for {self.step.name}: {self.get_input_type_display()}"
    
    def clean(self):
        # Ensure only one input type is set
        input_count = sum(1 for field in [self.raw_material, self.coil, self.product] if field is not None)
        if input_count != 1:
            raise models.ValidationError("Exactly one input type must be specified")
        
        # Ensure the selected input type matches the field that's set
        if self.input_type == 'raw_material' and not self.raw_material:
            raise models.ValidationError("Raw material must be specified for raw_material input type")
        elif self.input_type == 'coil' and not self.coil:
            raise models.ValidationError("Coil must be specified for coil input type")
        elif self.input_type == 'product' and not self.product:
            raise models.ValidationError("Product must be specified for product input type")

class StepOutput(BaseModel):
    OUTPUT_TYPE_CHOICES = (
        ('raw_material', 'Raw Material'),
        ('coil', 'Coil'),
        ('product', 'Product')
    )
    
    step = models.ForeignKey(ProcessStep, on_delete=models.CASCADE, related_name='outputs')
    output_type = models.CharField(max_length=20, choices=OUTPUT_TYPE_CHOICES)
    is_active = models.BooleanField(default=True)
    # quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1.0)
    
    # References to different output types
    raw_material = models.ForeignKey("inventory.RawMaterial", null=True, blank=True, 
                                    on_delete=models.SET_NULL, related_name='as_step_outputs')
    coil = models.ForeignKey("inventory.Coil", null=True, blank=True, 
                            on_delete=models.SET_NULL, related_name="as_step_outputs")
    product = models.ForeignKey("inventory.Product", null=True, blank=True, 
                               on_delete=models.SET_NULL, related_name="as_step_outputs")
    
    def __str__(self):
        return f"Output for {self.step.name}: {self.get_output_type_display()}"
    
    def clean(self):
        # Ensure only one output type is set
        output_count = sum(1 for field in [self.raw_material, self.coil, self.product] if field is not None)
        if output_count != 1:
            raise models.ValidationError("Exactly one output type must be specified")
        
        # Ensure the selected output type matches the field that's set
        if self.output_type == 'raw_material' and not self.raw_material:
            raise models.ValidationError("Raw material must be specified for raw_material output type")
        elif self.output_type == 'coil' and not self.coil:
            raise models.ValidationError("Coil must be specified for coil output type")
        elif self.output_type == 'product' and not self.product:
            raise models.ValidationError("Product must be specified for product output type")