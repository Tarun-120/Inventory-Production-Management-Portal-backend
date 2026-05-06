
from django.urls import path, include

from master.views import UnitView

urlpatterns = [
    # path('admin/', admin.site.urls),
    path('units/', UnitView.as_view(), name='unit-list'),
] 
