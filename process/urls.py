from django.urls import path
from .views import ProcessCorrectView, ProcessExcelUploadView, ProcessSequenceStepsView, ProcessSequenceView, ProcessStepManageView, SequenceStepsDetailView

urlpatterns = [
    path('sequences/create/', ProcessSequenceView.as_view()),
    path('sequences/<int:sequence_id>/delete/', ProcessSequenceView.as_view()),
    path('sequences/<int:sequence_id>/steps/add/', ProcessStepManageView.as_view()),
    path('sequences/<int:sequence_id>/steps/update/', ProcessStepManageView.as_view()),
    path('sequences/<int:sequence_id>/steps/<int:step_id>/delete/', ProcessStepManageView.as_view()),
    path('sequences/single-step-process-script/', ProcessExcelUploadView.as_view()),
    path('get/<str:fetch_type>/', ProcessSequenceStepsView.as_view()),
    path('fix-steps/',ProcessCorrectView.as_view()),
    path('sequences/<int:sequence_id>/steps/', SequenceStepsDetailView.as_view(), name='sequence-steps-detail'),

]
