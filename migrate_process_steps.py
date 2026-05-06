#!/usr/bin/env python
import os
import django



# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_portal.settings')
django.setup()

from accounts.models import User
from process.models import ProcessStep, StepInput, StepOutput

def migrate_process_steps():
    # Get all existing process steps
    steps = ProcessStep.objects.all()
    print(f"Found {steps.count()} process steps to migrate")
    default_user = User.objects.get(email='teams@acmecorp.in')
    # Counter for successful migrations
    input_count = 0
    output_count = 0
    
    for step in steps:
        # Migrate input
        if step.input_type == 'raw_material' and step.input_raw_material:
            step_input = StepInput(
                step=step,
                input_type='raw_material',
                raw_material=step.input_raw_material,
                created_by=default_user
                # quantity=1.0
            )
            step_input.save()
            input_count += 1
            print(f"Migrated raw material input for step {step.id}: {step.name}")
            
        elif step.input_type == 'coil' and step.input_coil:
            step_input = StepInput(
                step=step,
                input_type='coil',
                coil=step.input_coil,
                created_by=default_user
                # quantity=1.0
            )
            step_input.save()
            input_count += 1
            print(f"Migrated coil input for step {step.id}: {step.name}")
        
        # Migrate output
        if step.output_type == 'raw_material' and step.output_raw_material:
            step_output = StepOutput(
                step=step,
                output_type='raw_material',
                raw_material=step.output_raw_material,
                created_by=default_user
                # quantity=1.0
            )
            step_output.save()
            output_count += 1
            print(f"Migrated raw material output for step {step.id}: {step.name}")
            
        elif step.output_type == 'product' and step.output_product:
            step_output = StepOutput(
                step=step,
                output_type='product',
                product=step.output_product,
                created_by=default_user
                # quantity=1.0
            )
            step_output.save()
            output_count += 1
            print(f"Migrated product output for step {step.id}: {step.name}")
    
    print(f"Migration complete. Migrated {input_count} inputs and {output_count} outputs.")

if __name__ == "__main__":
    print("Starting migration of process steps...")
    migrate_process_steps()
    print("Migration completed successfully.")