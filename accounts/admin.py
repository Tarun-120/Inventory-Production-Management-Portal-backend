from django.contrib import admin

# Register your models here.
from .models import User, Permission

admin.site.register(User)
admin.site.register(Permission)