from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.db.models import Q
from .models import Skill, UserProfile
from .serializers import UserProfileSerializer

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def search_users(request):
    q = request.GET.get('q', '')
    skill_level = request.GET.get('skill_level', 'all')
    category = request.GET.get('category', 'all')

    # Start with all users except the current user
    queryset = User.objects.exclude(id=request.user.id)

    # Apply search query if provided
    if q:
        queryset = queryset.filter(
            Q(username__icontains=q) |
            Q(userprofile__bio__icontains=q) |
            Q(skills__name__icontains=q)
        ).distinct()

    # Apply skill level filter
    if skill_level != 'all':
        queryset = queryset.filter(skills__proficiency_level=skill_level)

    # Apply category filter if provided
    if category != 'all':
        # You can add category filtering logic here based on your needs
        pass

    # Get the profiles for the filtered users
    profiles = UserProfile.objects.filter(user__in=queryset)
    serializer = UserProfileSerializer(profiles, many=True)

    return Response({
        'results': serializer.data,
        'count': len(serializer.data)
    })