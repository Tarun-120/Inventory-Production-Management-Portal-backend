from django.db import models
from django.contrib.auth.models import AbstractUser

class Permission(models.Model):
    DEFAULT = 'Default'
    VIEW_ALL_PO = 'View_All_PO'
    
    
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name
    class Meta:
        managed = False
        db_table = 'accounts_permission'
        app_label = 'purchase_order_app'


class Projects(models.Model):
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=200, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    gst = models.CharField(max_length=15, null=True, blank=True)
    pincode = models.CharField(max_length=10, blank=True, null=True)
    contact_person_name = models.CharField(max_length=100, default="")
    contact_person_phone = models.CharField(max_length=15, default="")
    has_budget = models.BooleanField(default=False)
    code = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'master_projects'
        app_label = 'purchase_order_app'

    def __str__(self):
        return str(self.id)

class User(AbstractUser):
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=150, unique=False, blank=True, null=True)
    department = models.CharField(max_length=100, default="")
    contact_number = models.CharField(max_length=15, default="")
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    ADMIN = 'Admin'
    RFQ_FILLER = 'RFQFiller'
    ACCOUNTS_TEAM = 'AccountsTeam'
    ACCOUNTS_TEAM_MANAGER = 'AccountsTeamManager'
    MANAGER = 'Manager'
    SENIOR_MANAGER = 'SeniorManager'
    FINANCE = 'Finance'
    FINANCE_MANAGER = 'FinanceManager'
    FINANCE_SENIOR_MANAGER = 'FinanceSeniorManager'
    BOSFiller = 'BOSFiller'
    BOSManager = 'BOSManager'
    
    ROLE_CHOICES = [
        (ADMIN, 'Admin'),
        (RFQ_FILLER, 'RFQFiller'),
        (ACCOUNTS_TEAM, 'AccountsTeam'),
        (MANAGER, 'Manager'),
        (SENIOR_MANAGER, 'SeniorManager'),
        (ACCOUNTS_TEAM_MANAGER, 'AccountsTeamManager'),
        (FINANCE, 'Finance'),
        (FINANCE_MANAGER, 'FinanceManager'),
        (FINANCE_SENIOR_MANAGER, 'FinanceSeniorManager'),
        (BOSFiller, 'BOSFiller'),
        (BOSManager, 'BOSManager')
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=RFQ_FILLER)
    groups = models.ManyToManyField(
        'auth.Group',
        through='UserGroup',
        related_name='po_users'
    )
    # Use a single permissions field
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        through='UserPermission',
        related_name='po_users_permissions_set'  # Added distinct related_name
    )
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        managed = False
        db_table = 'accounts_user'
        app_label = 'purchase_order_app'

    def __str__(self):
        return self.email

class UserGroup(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    group = models.ForeignKey('auth.Group', on_delete=models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = 'accounts_user_groups'
        app_label = 'purchase_order_app'

class UserPermission(models.Model):
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    permission = models.ForeignKey('auth.Permission', on_delete=models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = 'accounts_user_user_permissions'
        app_label = 'purchase_order_app'
        
class Supplier(models.Model):
    code = models.CharField(max_length=50, unique=True, null=True, blank=True)
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=200, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    gst = models.TextField(null=True, blank=True)
    pincode = models.CharField(max_length=10, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'master_supplier'
        app_label = 'purchase_order_app'

    def __str__(self):
        return self.name

class Purchaser(models.Model):
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=200, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    pincode = models.CharField(max_length=10, blank=True, null=True)
    gst = models.CharField(max_length=15, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'master_purchaser'
        app_label = 'purchase_order_app'

    def __str__(self):
        return self.name

class RFQ(models.Model):
    PRIORITY_CHOICES = [
        ('Critical', 'Critical'),
        ('High', 'High'),
        ('Medium', 'Medium'),
        ('Normal', 'Normal'),
        ('Low', 'Low'),
    ]

    STATUS_CHOICES = (
        (1, 'RFQ Created'),
        (2, 'RFQ Approved'),
        (3, 'PO Process Started'),
        (4, 'PO Process Completed'),
        (5, 'NOPA Process Started'),
        (6, 'NOPA Process Completed'),
        (7, 'Completed'),
        (8, 'Rejected'),
        (9, 'Cancelled'),
        (10, 'Rejected and Revised'),
    )

    rfq_no = models.CharField(max_length=50, unique=True, null=True, blank=True)
    purchaser = models.ForeignKey(Purchaser, on_delete=models.DO_NOTHING)
    requested_by = models.ForeignKey(User, on_delete=models.DO_NOTHING, related_name='requested_rfqs')
    requested_to = models.ForeignKey(User, on_delete=models.DO_NOTHING, related_name='assigned_rfqs')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='Normal')
    project_name = models.CharField(max_length=100, default='', null=True, blank=True)
    description = models.TextField(default='')
    material_category = models.CharField(max_length=100)
    resale_details = models.JSONField(null=True, blank=True)
    item_list = models.JSONField(null=True, blank=True)
    approved_by = models.ForeignKey(User, on_delete=models.DO_NOTHING, related_name="rfq_approved_by", null=True, blank=True)
    approved_by_date = models.DateField(null=True, blank=True)
    is_manager_approval = models.BooleanField(default=False)
    approved_by_manager = models.ForeignKey(User, on_delete=models.DO_NOTHING, related_name="manager_approved_by", null=True, blank=True)
    approved_by_manager_date = models.DateField(null=True, blank=True)
    attachments = models.BooleanField(default=False)
    attachment_list = models.JSONField(null=True, blank=True)
    revision = models.IntegerField(default=0, null=True, blank=True)
    is_po_generated = models.BooleanField(default=False)
    is_rfq_rejected = models.BooleanField(default=False)
    rejected_by = models.ForeignKey(User, on_delete=models.DO_NOTHING, related_name="rejected_by", null=True, blank=True)
    is_rfq_closed = models.BooleanField(default=False)
    is_only_rfq = models.BooleanField(default=False)
    status = models.IntegerField(choices=STATUS_CHOICES, default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'rfq_rfq'
        app_label = 'purchase_order_app'

    def get_status_display(self):
        return dict(RFQ.STATUS_CHOICES)[self.status]

    def __str__(self):
        return str(self.id)

class PurchaseOrder(models.Model):
    STATUS_CHOICES = (
        (1, 'PO Created'),
        (2, 'PO Approved'),
        (3, 'NOPA Process Started'),
        (4, 'NOPA Completed'),
        (5, 'Completed'),
        (6, 'Cancelled'),
        (7, 'Partially Paid'),
        (8, 'Payment Completed'),
        (9, 'PO Partially Approved'),
        (10, 'PO Rejected'),
    )
    PORTAL_CHOICES = (
        ('NOPA', 'Generated from NOPA Portal'),
        ('INROOF', 'Generated from Inroof Portal'),
    )
    po_no = models.CharField(max_length=50, unique=True, null=True, blank=True)
    purchaser = models.ForeignKey(Purchaser, on_delete=models.CASCADE)
    project = models.ForeignKey(Projects, on_delete=models.CASCADE, null =True, blank=True)
    is_project = models.BooleanField(default=False)
    rfq = models.ForeignKey(RFQ, on_delete=models.CASCADE, null=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE)
    payment_terms = models.TextField()
    delivery_terms = models.TextField(null=True, blank=True)
    item_list = models.JSONField(null=True, blank=True) 
    remarks = models.TextField(null=True, blank=True)
    #make a different table for made by approved by or same fileds in rfq po an nopa table
    made_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name = "made_by")
    approved_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="approved_by", null=True, blank=True)
    approved_by_date = models.DateField(null=True, blank=True)
    is_approved = models.BooleanField(default=False)
    total_amount = models.DecimalField(max_digits=20, decimal_places=2)
    #taxable_value
    #tax_amount
    amount_remaining= models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    #make different table for resale 
    is_resale = models.BooleanField(default=False)
    # make different table for pincode, state and city, address
    customer_delivery_address =  models.TextField(null=True, blank=True)
    #make different table
    contact_person_name = models.CharField(max_length=100, null=True, blank=True)
    contact_person_phone = models.CharField(max_length=15, null=True, blank=True)
    # same as RFQ
    revision = models.IntegerField(default=0)
    contract_no = models.CharField(max_length=50, null=True, blank=True)
    revision_remark = models.CharField(max_length=200, null=True, blank=True)
    #make po history
    #make different table for payment
    payment_history=models.JSONField(null=False, blank=False)   
    sub_total = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    #remoce this use status
    is_po_closed=models.BooleanField(default=False)
    #make tax percent
    tax_amount = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    #same as RFQ
    status = models.IntegerField(choices=STATUS_CHOICES, default=1)
    terms_and_conditions = models.TextField(null=True, blank=True)
    is_exworks = models.BooleanField(default=False)
    attachments = models.BooleanField(default=False)
    attachment_list = models.JSONField(null=True,blank=True)
    #make base model then abstarct it
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    cancellation_remarks = models.CharField(max_length=200, null=True, blank=True)
    # Add this field to your existing model
    portal_source = models.CharField(
        max_length=10,
        null=True,
        blank=True,
    )
    class Meta:
        managed = False
        db_table = 'purchase_order_purchaseorder'
        app_label = 'purchase_order_app'
    def __str__(self):
        return str(self.id)
       
class Section(models.Model):
    name = models.TextField()

    class Meta:
        managed = False
        db_table = 'master_section'
        app_label = 'purchase_order_app'

    def __str__(self):
        return self.name

class Items(models.Model):
    name = models.TextField()
    code = models.TextField(null=True, blank=True)
    hsn_code = models.TextField(null=True, blank=True)
    description = models.TextField()
    section = models.ForeignKey(Section, on_delete=models.DO_NOTHING, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'master_items'
        app_label = 'purchase_order_app'

    def __str__(self):
        return self.name

class Unit(models.Model):
    # Add Unit model fields based on your database schema
    class Meta:
        managed = False
        db_table = 'master_unit'
        app_label = 'purchase_order_app'

class POItemList(models.Model):
    item = models.ForeignKey(Items, on_delete=models.DO_NOTHING)
    quantity = models.DecimalField(max_digits=20, decimal_places=2)
    purpose = models.TextField(null=True, blank=True)
    quantity_left = models.DecimalField(max_digits=20, decimal_places=2)
    unit_price = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    other_charges = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    other_charges_name = models.TextField(null=True, blank=True)
    total_unit_price = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    unit = models.ForeignKey(Unit, null=True, blank=True, on_delete=models.DO_NOTHING)
    tax_percent = models.DecimalField(max_digits=20, decimal_places=2)
    po = models.ForeignKey('PurchaseOrder', on_delete=models.DO_NOTHING, null=True, blank=True)
    expected_delivery_date = models.DateField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'purchase_order_poitemlist'
        app_label = 'purchase_order_app'

    def __str__(self):
        return f"{self.item.name} - {self.quantity}"
