from rest_framework import serializers
from master.models import Items
from master.serializers import ItemsSerializer
from .models import RawMaterialCoilApproval, RawMaterial, Coil
from accounts.models import User  # Import User model

class CoilSerializer(serializers.ModelSerializer):
    item = ItemsSerializer()

    class Meta:
        model = Coil
        fields = ['item', 'weight', 'slit_size']  # Removed total_count and used_count

    def create(self, validated_data):
        item_data = validated_data.pop('item')
        item, _ = Items.objects.get_or_create(**item_data)
        coil = Coil.objects.create(item=item, **validated_data)
        return coil

class RawMaterialSerializer(serializers.ModelSerializer):
    item = ItemsSerializer()
    coil = CoilSerializer(allow_null=True, required=False)

    class Meta:
        model = RawMaterial
        fields = ['item', 'price', 'coil']  # Removed total_quantity and used_quantity

    def create(self, validated_data):
        item_data = validated_data.pop('item')
        coil_data = validated_data.pop('coil', None)
        item, _ = Items.objects.get_or_create(**item_data)

        coil = None
        if coil_data:
            coil = Coil.objects.create(item=item, **coil_data)

        raw_material = RawMaterial.objects.create(item=item, coil=coil, **validated_data)
        return raw_material

class RawMaterialCoilApprovalSerializer(serializers.ModelSerializer):
    raw_material = RawMaterialSerializer(allow_null=True, required=False)
    coil = CoilSerializer(allow_null=True, required=False)
    requested_to = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())  # Assuming you want to pass user ID

    class Meta:
        model = RawMaterialCoilApproval
        fields = ['raw_material', 'coil', 'approval_type', 'quantity_requested', 'requested_to', 'po_number', 'invoice_number', 'remarks']

    def validate(self, data):
        """
        Ensure that either raw_material or coil is provided, but not both.
        """
        raw_material = data.get('raw_material')
        coil = data.get('coil')

        if raw_material and coil:
            raise serializers.ValidationError("You must provide either raw_material or coil, but not both.")
        if not raw_material and not coil:
             raise serializers.ValidationError("You must provide either raw_material or coil.")
        return data

    def create(self, validated_data):
        validated_data['is_approved'] = False

        raw_material_data = validated_data.pop('raw_material', None)
        coil_data = validated_data.pop('coil', None)

        if raw_material_data:
            raw_material = RawMaterialSerializer().create(raw_material_data)
            return RawMaterialCoilApproval.objects.create(raw_material=raw_material, coil=None, **validated_data)
        elif coil_data:
            coil = CoilSerializer().create(coil_data)
            return RawMaterialCoilApproval.objects.create(raw_material=None, coil=coil, **validated_data)
        else:
            raise serializers.ValidationError("Either raw_material or coil data must be provided.")