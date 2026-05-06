from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from master.models import Unit
from master.serializers import UnitSerializer

# Create your views here.
class UnitView(APIView):
    permission_classes = [IsAuthenticated]

    # GET method to retrieve the list of units
    def get(self, request):
        units = Unit.objects.all()
        serializer = UnitSerializer(units, many=True)
        output = {
            "status": 200,
            "success": True,
            "message": "Data fetched successfully",
            "data": serializer.data
        }
        return Response(output, status=status.HTTP_200_OK)

    # POST method to create a new unit
    def post(self, request):
        serializer = UnitSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            output = {
                "status": 201,
                "success": True,
                "message": "Data saved successfully",
                "data": serializer.data
            }
            return Response(output, status=status.HTTP_201_CREATED)
        
        output = {
            "status": 400,
            "success": False,
            "error": serializer.errors
        }
        return Response(output, status=status.HTTP_200_OK)