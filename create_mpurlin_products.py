import pandas as pd
import os
import django
import sys

# Set up Django environment
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_portal.settings')
django.setup()

from inventory.models import Product, Coil, ProductCategory, ProductCategoryProject, Project
from process.models import ProcessSequence, ProcessStep
from master.models import Unit
from accounts.models import User
from django.db import transaction

def create_mpurlin_products(excel_file_path, column_name, sheet_name=None):
    # Get the default user for created_by field
    try:
        default_user = User.objects.get(email='teams@acmecorp.in')
    except User.DoesNotExist:
        print("Error: User with email 'teams@acmecorp.in' not found. Please create this user first.")
        return
   
    # Read the Excel file - handle multiple sheets
    if sheet_name:
        print(f"Reading sheet: {sheet_name}")
        df = pd.read_excel(excel_file_path, sheet_name=sheet_name)
    else:
        # Get all sheets
        all_sheets = pd.read_excel(excel_file_path, sheet_name=None)
        sheet_names = list(all_sheets.keys())
        
        if len(sheet_names) > 1:
            print(f"Excel file contains multiple sheets: {sheet_names}")
            print(f"Processing first sheet: {sheet_names[0]}")
        
        df = all_sheets[sheet_names[0]]
   
    # Check if the specified column exists
    if column_name not in df.columns:
        print(f"Error: Column '{column_name}' not found in the Excel file.")
        print(f"Available columns: {df.columns.tolist()}")
        return
   
    # Get required units
    try:
        mm_unit = Unit.objects.get(symbol='mm')
        tonne_unit = Unit.objects.get(symbol='T')
        number_unit = Unit.objects.get(symbol='nos')
    except Unit.DoesNotExist:
        print("Error: Required units (mm, T, nos) not found. Please create these units first.")
        return
   
    # Find the coil with 0.9mm thickness and 407mm slit size
    coil = Coil.objects.get(
        thickness=0.9,
        slit_size=407,
        thickness_unit=mm_unit,
        slit_size_unit=mm_unit
    )
    if coil is not None:
       print("Error: Coil with 0.9mm thickness and 407mm slit size  found.")
    # Extract all M-Purlin values from the column
    mpurlin_values = df[column_name].dropna().astype(str).str.strip().unique()
   
    # Process each unique M-Purlin
    created_count = 0
    existing_count = 0
    error_count = 0
   
    # Get product category and project
    try:
        project = Project.objects.get(name__icontains='Inroof')
        print(f"Found Project: {project.name} (ID: {project.id})")
    except Project.DoesNotExist:
        print("Error: Project containing 'Inroof' not found. Creating a default one.")
        project = Project.objects.create(
            name='Inroof',
            description='Default project for M-Purlin products',
            created_by=default_user
        )
    
    try:
        product_category = ProductCategory.objects.get(name__icontains='M-Purlin')
        print(f"Found Product Category: {product_category.name} (ID: {product_category.id})")
    except ProductCategory.DoesNotExist:
        print("Error: Product Category containing 'M-Purlin' not found. Creating a default one.")
        product_category = ProductCategory.objects.create(
            name='M-Purlin',
            description='M-Purlin products category',
            created_by=default_user
        )
    
    try:
        product_category_project = ProductCategoryProject.objects.get(
            product_category=product_category,
            project=project
        )
        print(f"Found Product Category Project link (ID: {product_category_project.id})")
    except ProductCategoryProject.DoesNotExist:
        print("Creating new Product Category Project link")
        product_category_project = ProductCategoryProject.objects.create(
            product_category=product_category,
            project=project,
            created_by=default_user
        )

    with transaction.atomic():
        for mpurlin in mpurlin_values:
            # Skip empty values
            if not mpurlin or mpurlin.lower() == 'nan':
                continue
               
            try:
                # Create or get the product
                product, product_created = Product.objects.get_or_create(
                    product_name=mpurlin,
                    defaults={
                        'product_description': f'M-Purlin {mpurlin}',
                        'weight_unit': tonne_unit,
                        'quantity_unit': number_unit,
                        'created_by': default_user,
                        'product_category_project': product_category_project,
                    }
                )
               
                if product_created:
                    print(f"Created new Product: {mpurlin}")
                    created_count += 1
                else:
                    print(f"Using existing Product: {mpurlin} (ID: {product.id})")
                    # Update product_category_project if it's not set
                    if not product.product_category_project:
                        product.product_category_project = product_category_project
                        product.save(update_fields=['product_category_project'])
                        print(f"  - Updated product_category_project for {mpurlin}")
                    existing_count += 1
               
                # Create or get the process sequence
                sequence, sequence_created = ProcessSequence.objects.get_or_create(
                    name=f'Production of {mpurlin}',
                    product=product,
                    defaults={
                        'description': f'Production sequence for {mpurlin}',
                        'created_by': default_user,
                        'is_active': True
                    }
                )
               
                if sequence_created:
                    print(f"Created new Process Sequence for {mpurlin}")
               
                # Check if a step already exists in this sequence
                existing_step = ProcessStep.objects.filter(
                    sequence=sequence,
                    input_type='coil',
                    output_type='product',
                    input_coil=coil,
                    output_product=product,
                    is_active=True
                ).first()
               
                if not existing_step:
                    # Create the process step
                    step = ProcessStep.objects.create(
                        sequence=sequence,
                        step_number=1,
                        name='Bending',
                        description='Bending',
                        input_type='coil',
                        output_type='product',
                        input_coil=coil,
                        output_product=product,
                        created_by=default_user,
                        is_active=True
                    )
                    print(f"Created new Process Step for {mpurlin}")
                else:
                    print(f"Process Step already exists for {mpurlin}")
               
            except Exception as e:
                print(f"Error processing {mpurlin}: {str(e)}")
                error_count += 1
   
    print(f"\nProcessing completed:")
    print(f"- Created {created_count} new M-Purlin products")
    print(f"- Found {existing_count} existing M-Purlin products")
    print(f"- Encountered {error_count} errors")
    print(f"- All products linked to Coil 407mm x 0.9mm")

def process_all_sheets(excel_file_path, column_name):
    """Process all sheets in the Excel file"""
    # Get all sheet names
    xl = pd.ExcelFile(excel_file_path)
    sheet_names = xl.sheet_names
    
    print(f"Excel file contains {len(sheet_names)} sheets: {sheet_names}")
    
    for sheet_name in sheet_names:
        print(f"\n=== Processing sheet: {sheet_name} ===")
        create_mpurlin_products(excel_file_path, column_name, sheet_name)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python create_mpurlin_products.py <excel_file_path> [column_name] [--all-sheets]")
        print("If column_name is not provided, 'M-Purlin Length' will be used as default")
        sys.exit(1)
   
    excel_file_path = sys.argv[1]
    if not os.path.exists(excel_file_path):
        print(f"Error: File not found: {excel_file_path}")
        sys.exit(1)
   
    column_name = 'M-Purlin Length'  # Default column name
    process_all = False
    
    # Parse arguments
    for arg in sys.argv[2:]:
        if arg == '--all-sheets':
            process_all = True
        else:
            column_name = arg
    
    if process_all:
        process_all_sheets(excel_file_path, column_name)
    else:
        create_mpurlin_products(excel_file_path, column_name)
