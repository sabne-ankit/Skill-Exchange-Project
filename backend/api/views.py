from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.shortcuts import get_object_or_404
import PyPDF2.errors
import nltk
from .models import UserProfile, Skill, Resume, SkillMatch
from .serializers import (
    UserProfileSerializer,
    SkillSerializer,
    ResumeSerializer,
    SkillMatchSerializer
)
from .utils import (
    extract_text_from_pdf,
    extract_skills_from_text,
    get_skill_embedding,
    find_matching_users
)

class UserProfileViewSet(viewsets.ModelViewSet):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'patch', 'head', 'options']  # Only allow GET and PATCH

    def get_queryset(self):
        return UserProfile.objects.filter(user=self.request.user)
    
    def list(self, request):
        profile = self.get_queryset().first()
        if profile:
            serializer = self.get_serializer(profile)
            return Response(serializer.data)
        return Response({'error': 'Profile not found'}, status=status.HTTP_404_NOT_FOUND)

    def partial_update(self, request, *args, **kwargs):
        profile = self.get_queryset().first()
        if not profile:
            return Response({'error': 'Profile not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.get_serializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class SkillViewSet(viewsets.ModelViewSet):
    serializer_class = SkillSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Skill.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Get BERT embedding for the skill
        skill_name = serializer.validated_data['name']
        embedding = get_skill_embedding(skill_name)
        serializer.save(user=self.request.user, embedding=embedding)

class ResumeUploadView(APIView):
    parser_classes = (MultiPartParser, FormParser)
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            # Check if file was uploaded
            if 'file' not in request.FILES:
                return Response({
                    'error': 'No file uploaded'
                }, status=status.HTTP_400_BAD_REQUEST)

            file = request.FILES['file']
            
            # Validate file type
            if not file.name.lower().endswith('.pdf'):
                return Response({
                    'error': 'Only PDF files are accepted'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Validate file size (max 5MB)
            if file.size > 5 * 1024 * 1024:
                return Response({
                    'error': 'File size cannot exceed 5MB'
                }, status=status.HTTP_400_BAD_REQUEST)

            serializer = ResumeSerializer(data=request.data)
            
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            # Save the resume
            resume = serializer.save(user=request.user)
            
            try:
                # Extract text from PDF
                pdf_text = extract_text_from_pdf(resume.file)
                
                # Extract skills from text
                skills = extract_skills_from_text(pdf_text)
                
                if not skills:
                    resume.file.delete()
                    resume.delete()
                    return Response({
                        'error': 'No skills could be extracted from the resume'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Save extracted skills, avoiding duplicates
                saved_skills = []
                for skill_name in skills:
                    skill, created = Skill.objects.get_or_create(
                        user=request.user,
                        name=skill_name,
                        defaults={
                            'embedding': get_skill_embedding(skill_name)
                        }
                    )
                    saved_skills.append({
                        'name': skill.name,
                        'id': skill.id,
                        'isNew': created
                    })
                
                resume.processed = True
                resume.save()
                
                return Response({
                    'message': 'Resume processed successfully',
                    'skills_extracted': saved_skills,
                    'total_skills': len(saved_skills)
                }, status=status.HTTP_200_OK)
            
            except (PyPDF2.errors.PdfReadError, PyPDF2.errors.EmptyFileError):
                if resume:
                    resume.file.delete()
                    resume.delete()
                return Response({
                    'error': 'Could not read the PDF file. Please ensure it is not corrupted or password protected.'
                }, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                if resume:
                    resume.file.delete()
                    resume.delete()
                import traceback
                print(traceback.format_exc())  # Log the full error
                return Response({
                    'error': 'An error occurred while processing the resume. Please try again.'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        except Exception as e:
            import traceback
            print(traceback.format_exc())  # Log the full error
            return Response({
                'error': 'An error occurred while processing your request. Please try again.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class SkillMatchView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        desired_skill = request.data.get('skill')
        if not desired_skill:
            return Response({
                'error': 'Skill parameter is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Get all skills from other users
        all_skills = Skill.objects.exclude(user=request.user).values_list(
            'user_id', 'name', 'embedding'
        )

        # Find matching users
        matches = find_matching_users(desired_skill, all_skills)

        # Create or update SkillMatch objects
        skill_matches = []
        for user_id, similarity in matches:
            match = SkillMatch.objects.create(
                seeker=request.user,
                provider_id=user_id,
                desired_skill=desired_skill,
                similarity_score=similarity
            )
            skill_matches.append(match)

        serializer = SkillMatchSerializer(skill_matches, many=True)
        return Response(serializer.data)