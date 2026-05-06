import pandas as pd
import os
import django
import sys

# Set up Django environment
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_portal.settings')
django.setup()

# Fix the import to use ProductCategory instead of ProductType
from inventory.models import Product, ProductCategory, Project, ProductCategoryProject
from accounts.models import User
from django.db import transaction

def import_products_from_excel(excel_file_path):
    # Get the default user for created_by field
    try:
        default_user = User.objects.get(email='teams@acmecorp.in')
    except User.DoesNotExist:
        print("Error: User with email 'teams@acmecorp.in' not found. Please create this user first.")
        return
    
    # Read the Excel file
    df = pd.read_excel(excel_file_path)
    
    # Rename columns to match our expected format
    expected_columns = ['Product', 'Product Category', 'Project']
    if not all(col in df.columns for col in expected_columns):
        print(f"Error: Excel file must contain these columns: {expected_columns}")
        return
    
    # Process each row in the Excel file
    processed_count = 0
    skipped_count = 0
    
    with transaction.atomic():
        for index, row in df.iterrows():
            product_name = str(row['Product']).strip()
            category_name = str(row['Product Category']).strip()
            project_name = str(row['Project']).strip()
            
            # Skip if any required field is empty
            if not product_name or not category_name or not project_name:
                print(f"Skipping row {index+2}: Missing required data")
                skipped_count += 1
                continue
            
            try:
                # Find or create the product category
                category, category_created = ProductCategory.objects.get_or_create(
                    name=category_name,
                    defaults={
                        'description': f'Auto-created from import for {category_name}',
                        'created_by': default_user
                    }
                )
                if category_created:
                    print(f"Created new Product Category: {category_name}")
                
                # Find or create the project
                project, project_created = Project.objects.get_or_create(
                    name=project_name,
                    defaults={
                        'description': f'Auto-created from import for {project_name}',
                        'created_by': default_user
                    }
                )
                if project_created:
                    print(f"Created new Project: {project_name}")
                
                # Find or create the ProductCategoryProject (bridge table entry)
                product_category_project, bridge_created = ProductCategoryProject.objects.get_or_create(
                    product_type=category,
                    project=project,
                    defaults={
                        'created_by': default_user
                    }
                )
                if bridge_created:
                    print(f"Created new Category-Project link: {category_name} - {project_name}")
                
                # Find the product and update it, or skip if not found
                try:
                    product = Product.objects.get(product_name=product_name)
                    product.product_category_project = product_category_project
                    product.save()
                    print(f"Updated Product: {product_name} with Category-Project: {category_name} - {project_name}")
                    processed_count += 1
                except Product.DoesNotExist:
                    print(f"Product not found: {product_name} - skipping")
                    skipped_count += 1
                    continue
                
            except Exception as e:
                print(f"Error processing row {index+2}: {e}")
                skipped_count += 1
    
    print(f"\nImport completed: {processed_count} products processed, {skipped_count} skipped")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python link_product_category.py <excel_file_path>")
        sys.exit(1)
    
    excel_file_path = sys.argv[1]
    if not os.path.exists(excel_file_path):
        print(f"Error: File not found: {excel_file_path}")
        sys.exit(1)
    
    import_products_from_excel(excel_file_path)
