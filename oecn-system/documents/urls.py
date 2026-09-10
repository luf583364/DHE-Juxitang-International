from django.urls import path
from documents import views

app_name = 'documents'
urlpatterns = [
    path('list/', views.document_list),
    path('', views.upload, name='upload'),
    path('<int:document_id>/download/', views.download, name='download'),
]
