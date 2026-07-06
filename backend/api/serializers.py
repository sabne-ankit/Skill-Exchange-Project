from rest_framework import serializers
from django.contrib.auth.models import User
from .models import UserProfile, Skill, Resume, SkillMatch

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email')

class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ('id', 'name', 'description', 'proficiency_level', 'created_at')
        read_only_fields = ('user',)

class UserProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    skills = SkillSerializer(many=True, read_only=True, source='user.skills.all')
    
    class Meta:
        model = UserProfile
        fields = ('id', 'user', 'bio', 'skills', 'created_at', 'updated_at')

class ResumeSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    filename = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()

    class Meta:
        model = Resume
        fields = ('id', 'file', 'file_url', 'filename', 'processed', 'created_at', 'skills')
        read_only_fields = ('user', 'processed', 'file_url', 'filename', 'skills')

    def get_file_url(self, obj):
        return obj.file.url if obj.file else None

    def get_filename(self, obj):
        return obj.file.name.split('/')[-1] if obj.file else None

    def get_skills(self, obj):
        # Get all skills associated with the resume's user
        skills = obj.user.skills.all()
        return SkillSerializer(skills, many=True).data

class SkillMatchSerializer(serializers.ModelSerializer):
    provider = UserSerializer(read_only=True)
    
    class Meta:
        model = SkillMatch
        fields = ('id', 'provider', 'desired_skill', 'similarity_score', 'created_at')
        read_only_fields = ('seeker', 'provider', 'similarity_score')