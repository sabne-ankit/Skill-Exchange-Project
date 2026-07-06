from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from . import auth_views
from . import search_views
from . import resume_views

router = DefaultRouter()
router.register(r'profile', views.UserProfileViewSet, basename='profile')
router.register(r'skills', views.SkillViewSet, basename='skills')

urlpatterns = [
    path('', include(router.urls)),
    path('auth/register/', auth_views.register_user, name='register'),
    path('auth/login/', auth_views.login_user, name='login'),
    path('auth/check-username/<str:username>/', auth_views.check_username, name='check_username'),
    path('upload_resume/', resume_views.ResumeUploadView.as_view(), name='upload_resume'),
    path('resume/current/', resume_views.ResumeUploadView.as_view(), name='current_resume'),
    path('match_skills/', views.SkillMatchView.as_view(), name='match_skills'),
    path('users/search/', search_views.search_users, name='search_users'),
]