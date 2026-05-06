from django.db import models
from master.models import BaseModel
from django.db.models import Sum,UniqueConstraint,Q

#mostly only them coils used to make M purlins
class Coil(BaseModel):
    slit_size = models.FloatField(default=0)
    thickness = models.FloatField(default=0)
    slit_size_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='coil_slit_size_unit', null=True, blank=True)
    thickness_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='coil_thickness_unit', null=True, blank=True)
    coil_name = models.TextField(null=True, blank=True)
    coil_description = models.TextField(null=True, blank=True)
    weight_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='coil_weight_unit', null=True, blank=True)
    quantity_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='coil_quantity_unit', null=True, blank=True)

    # Replace properties with actual fields
    total_weight = models.FloatField(default=0)
    used_weight = models.FloatField(default=0)
    total_count = models.FloatField(default=0)
    used_count = models.FloatField(default=0)
    total_scrap_quantity = models.FloatField(default=0)
    total_scrap_weight = models.FloatField(default=0)
    used_scrap_quantity = models.FloatField(default=0)
    used_scrap_weight = models.FloatField(default=0)

    def __str__(self):
        return f"Coil {self.count} - {self.slit_size}mm"

#mostly only them sheets that come after cutting of coils from outside
class RawMaterial(BaseModel):
    raw_material_name = models.TextField(null=True, blank=True)
    raw_material_description = models.TextField(null=True, blank=True)
    thickness = models.FloatField(default=None, null=True, blank=True)
    thickness_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_thickness_unit', null=True, blank=True)
    slit_size = models.FloatField(default=None, null=True, blank=True)
    slit_size_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_slit_size_unit', null=True, blank=True)
    blank_size = models.FloatField(default=0)
    blank_size_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_blank_size_unit', null=True, blank=True)
    coil = models.ForeignKey('Coil', on_delete=models.SET_NULL, null=True, blank=True, related_name='raw_materials')
    weight_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_weight_unit', null=True, blank=True)
    quantity_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_quantity_unit', null=True, blank=True)
    
    # Replace properties with actual fields
    total_weight = models.FloatField(default=0)
    used_weight = models.FloatField(default=0)
    total_quantity = models.FloatField(default=0)
    used_quantity = models.FloatField(default=0)
    total_scrap_quantity = models.FloatField(default=0)
    total_scrap_weight = models.FloatField(default=0)
    used_scrap_quantity = models.FloatField(default=0)
    used_scrap_weight = models.FloatField(default=0)

    def __str__(self):
        return f"{self.item.name} - {self.price}"

    class Meta:
        verbose_name = 'Raw Material'
        verbose_name_plural = 'Raw Materials'

class CoilStockHistory(BaseModel):
    HISTORY_TYPES = (
        ('check_in', 'Check In'),
        ('check_out', 'Check Out'),
        ('details_update', 'Details Update')
    )
    
    coil = models.ForeignKey(Coil, on_delete=models.CASCADE, related_name='stock_history')
    history_type = models.CharField(max_length=20, choices=HISTORY_TYPES)
    quantity = models.FloatField(null=True, blank=True)
    weight = models.FloatField(null=True, blank=True)
    history_date = models.DateTimeField(null=True, blank=True)
    
    # For tracking specifications changes only
    old_coil_name = models.TextField(null=True, blank=True, default=None)
    new_coil_name = models.TextField(null=True, blank=True, default=None)
    old_slit_size = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    new_slit_size = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    change_remarks = models.TextField(null=True, blank=True)#when the coil is approved for the approval table its remarks will come here(in case of checkin or out)
    process_step = models.ForeignKey('process.ProcessStep', null=True, blank=True, on_delete=models.SET_NULL, related_name='coil_stock_entries')
    checkin_scrap_quantity = models.FloatField(null=True, blank=True)
    checkin_scrap_weight = models.FloatField(null=True, blank=True)
    checkout_scrap_quantity = models.FloatField(null=True, blank=True)
    checkout_scrap_weight = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"Coil {self.coil.id} - {self.history_type}"

    class Meta:
        verbose_name = 'Coil Stock History'
        verbose_name_plural = 'Coil Stock Histories'

class RawMaterialStockHistory(BaseModel):
    HISTORY_TYPES = (
        ('check_in', 'Check In'),
        ('check_out', 'Check Out'),
        ('details_update', 'Details Update')
    )
    
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.CASCADE, related_name='stock_history')
    history_type = models.CharField(max_length=20, choices=HISTORY_TYPES)
    quantity = models.FloatField(null=True, blank=True)
    weight = models.FloatField(null=True, blank=True)
    history_date = models.DateTimeField(null=True, blank=True)
    
    # Fields for details update tracking
    old_raw_material_name = models.TextField(null=True, blank=True, default=None)
    new_raw_material_name = models.TextField(null=True, blank=True, default=None)
    old_coil = models.ForeignKey('Coil', null=True, blank=True, on_delete=models.SET_NULL, related_name='history_old_coil')
    new_coil = models.ForeignKey('Coil', null=True, blank=True, on_delete=models.SET_NULL, related_name='history_new_coil')
    change_remarks = models.TextField(null=True, blank=True)#when the raw material/sheet is approved for the approval table its remarks will come here(in case of checkin or out)
    process_step = models.ForeignKey('process.ProcessStep', null=True, blank=True, on_delete=models.SET_NULL, related_name='raw_material_stock_entries')
    linked_coil_checkout = models.ForeignKey(CoilStockHistory, null=True, blank=True, on_delete=models.SET_NULL, related_name='raw_material_stock_entries')
    checkin_scrap_quantity = models.FloatField(null=True, blank=True)
    checkin_scrap_weight = models.FloatField(null=True, blank=True)
    checkout_scrap_quantity = models.FloatField(null=True, blank=True)
    checkout_scrap_weight = models.FloatField(null=True, blank=True)

    def __str__(self):
        if self.history_type == 'details_update':
            return f"{self.raw_material.item.name} - Details Updated"
        return f"{self.raw_material.item.name} - {self.history_type}"

    class Meta:
        verbose_name = 'Raw Material Stock History'
        verbose_name_plural = 'Raw Material Stock Histories'

#anything other than coils or raw_materials
class Product(BaseModel):
    Product_Types = (
    ('SFG', 'semi-finished-good'),
    ('FG', 'Finished-Good')
    )
    product_name = models.TextField(null=True, blank=True)
    product_type = models.CharField(max_length=20, choices=Product_Types, default='FG')
    product_description = models.TextField(null=True, blank=True)
    thickness = models.FloatField(default=None, null=True, blank=True)
    thickness_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='product_thickness_unit', null=True, blank=True)
    blank_size = models.FloatField(default=0)
    blank_size_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='product_blank_size_unit', null=True, blank=True)
    slit_size = models.FloatField(default=None, null=True, blank=True)
    slit_size_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='product_slit_size_unit', null=True, blank=True)
    weight_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='product_weight_unit', null=True, blank=True)
    quantity_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='product_quantity_unit', null=True, blank=True)
    product_category_project = models.ForeignKey('ProductCategoryProject', on_delete=models.SET_NULL, null=True, blank=True, related_name='products')

    # Replace properties with actual fields
    total_quantity = models.FloatField(default=0)
    out_quantity = models.FloatField(default=0)
    total_weight = models.FloatField(default=0)
    used_weight = models.FloatField(default=0)
    total_scrap_quantity = models.FloatField(default=0)
    total_scrap_weight = models.FloatField(default=0)
    used_scrap_quantity = models.FloatField(default=0)
    used_scrap_weight = models.FloatField(default=0)

    def __str__(self):
        return f"{self.product_name} - {self.blank_size}"

class ProductStockHistory(BaseModel):
    HISTORY_TYPES = (
        ('check_in', 'Check In'),
        ('check_out', 'Check Out'),
        ('details_update', 'Details Update')
    )
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_history')
    history_type = models.CharField(max_length=20, choices=HISTORY_TYPES)
    quantity = models.FloatField(null=True, blank=True)
    weight = models.FloatField(null=True, blank=True)
    history_date = models.DateTimeField(null=True, blank=True)
    linked_coil_checkout = models.ForeignKey('CoilStockHistory', null=True, blank=True, on_delete=models.SET_NULL, related_name='resulting_product_entries')
    linked_raw_material_checkout = models.ForeignKey('RawMaterialStockHistory', null=True, blank=True, on_delete=models.SET_NULL, related_name='resulting_product_entries')
    
    # For tracking changes
    old_product_name = models.TextField(null=True, blank=True, default=None)
    new_product_name = models.TextField(null=True, blank=True, default=None)
    old_thickness = models.FloatField(null=True, blank=True)
    new_thickness = models.FloatField(null=True, blank=True)
    old_blank_size = models.FloatField(null=True, blank=True)
    new_blank_size = models.FloatField(null=True, blank=True)
    old_slit_size = models.FloatField(null=True, blank=True)
    new_slit_size = models.FloatField(null=True, blank=True)
    process_step = models.ForeignKey('process.ProcessStep', null=True, blank=True, on_delete=models.SET_NULL, related_name='product_stock_entries')
    checkin_scrap_quantity = models.FloatField(null=True, blank=True)
    checkin_scrap_weight = models.FloatField(null=True, blank=True)
    checkout_scrap_quantity = models.FloatField(null=True, blank=True)
    checkout_scrap_weight = models.FloatField(null=True, blank=True)
    
    change_remarks = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.product.product_name} - {self.history_type}"

    class Meta:
        verbose_name = 'Product Stock History'
        verbose_name_plural = 'Product Stock Histories'

class RawMaterialCoilApproval(BaseModel):
    APPROVAL_TYPES = (
        ('check_in', 'Check In'),
        ('check_out', 'Check Out'),
    )

    raw_material = models.ForeignKey(RawMaterial, null=True, blank=True, on_delete=models.CASCADE, related_name='approvals')#to store into which rawmaterial or coil stock inhas been done
    coil = models.ForeignKey(Coil, null=True, blank=True, on_delete=models.CASCADE, related_name='approvals')
    approval_type = models.CharField(max_length=20, choices=APPROVAL_TYPES)
    quantity_requested = models.FloatField()
    quantity_requested_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_coil_quantity_requested_unit', null=True, blank=True)
    quantity_approved = models.FloatField(null=True, blank=True)
    quantity_approved_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_coil_quantity_approved_unit', null=True, blank=True)
    weight_requested = models.FloatField(null=True, blank=True)
    weight_requested_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_coil_weight_requested_unit', null=True, blank=True)
    weight_approved = models.FloatField(null=True, blank=True)
    weight_approved_unit = models.ForeignKey('master.Unit', on_delete=models.CASCADE, related_name='raw_material_coil_weight_approved_unit', null=True, blank=True)
    requested_to = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='raw_material_approvals')
    is_approved = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    history_date = models.DateTimeField(null=True, blank=True)
    linked_coil_checkout = models.ForeignKey(CoilStockHistory, null=True, blank=True, on_delete=models.SET_NULL, related_name='coil_approval_entries')
    po_item_list = models.IntegerField(null=True, blank=True) #to check for from which PO it comes
    po_id = models.IntegerField(null=True, blank=True)
    invoice_number = models.CharField(max_length=50)
    remarks = models.TextField(null=True, blank=True)
    price = models.FloatField(default=0,null=True, blank=True)

    def __str__(self):
        return f"{self.raw_material.item.name} - {self.approval_type} - {'Approved' if self.is_approved else 'Pending'}"

    class Meta:
        verbose_name = 'Raw Material Approval'
        verbose_name_plural = 'Raw Material Approvals'
        constraints = [
            UniqueConstraint(
                fields=['raw_material', 'po_item_list', 'requested_to'],
                condition=Q(is_active=True) & Q(is_approved=False),#only active if pending approval
                name='unique_raw_material_pending_approval'
            ),
            UniqueConstraint(
                fields=['coil', 'po_item_list', 'requested_to'],
                condition=Q(is_active=True) & Q(is_approved=False),
                name='unique_coil_pending_approval'
            )
        ]

class ProductCategory(BaseModel):
    name = models.CharField()
    description = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    def __str__(self):
        return self.name
    
class Project(BaseModel):
    name = models.CharField()
    description = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    def __str__(self):
        return self.name
    
class ProductCategoryProject(BaseModel):
    product_category = models.ForeignKey('ProductCategory', on_delete=models.CASCADE, related_name='product_type_projects')
    project = models.ForeignKey('Project', on_delete=models.CASCADE, related_name='product_type_projects')
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.product_type.name} - {self.project.name}"
    
    class Meta:
        verbose_name = 'Product Type Project'
        verbose_name_plural = 'Product Type Projects'
        unique_together = ['product_category', 'project']