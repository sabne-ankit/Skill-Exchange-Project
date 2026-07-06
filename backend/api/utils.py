import PyPDF2
import nltk
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from typing import List, Tuple
import json

def ensure_nltk_data():
    """Ensure all required NLTK data is downloaded"""
    # Try to download essential packages
    try:
        nltk.download('punkt', quiet=True)
        nltk.download('averaged_perceptron_tagger', quiet=True)
        nltk.download('maxent_ne_chunker', quiet=True)
        nltk.download('words', quiet=True)
    except Exception as e:
        print(f"Warning: Could not download NLTK data: {str(e)}")
        print("Continuing with fallback tokenization methods...")
    
    # Verify punkt tokenizer is accessible
    try:
        nltk.data.load('tokenizers/punkt/english.pickle')
    except:
        try:
            # One more attempt to download punkt specifically
            nltk.download('punkt', quiet=True)
        except:
            print("Warning: Could not load punkt tokenizer. Using fallback methods.")

# Initialize NLTK data
ensure_nltk_data()

# Initialize the BERT model lazily
_model = None

def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer('paraphrase-MiniLM-L6-v2')
    return _model

def extract_text_from_pdf(pdf_file) -> str:
    """Extract text from uploaded PDF file."""
    reader = PyPDF2.PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    return text

def extract_skills_from_text(text: str) -> List[str]:
    """Extract skills from text using regex and a predefined skills list."""
    from .skills_data import COMMON_SKILLS
    import re
    
    # Clean and normalize text
    text = text.lower()
    found_skills = set()
    
    # First, look for exact matches of multi-word skills
    for skill in COMMON_SKILLS:
        if ' ' in skill:
            # Look for the skill with word boundaries
            pattern = r'\b' + re.escape(skill) + r'\b'
            if re.search(pattern, text):
                found_skills.add(skill)
    
    # Split text into words using regex
    # This will match any sequence of word characters (letters, numbers, underscores)
    words = re.findall(r'\b\w+\b', text)
    
    # Check single words against skills list
    for word in words:
        if word in COMMON_SKILLS:
            found_skills.add(word)
    
    # Look for technical patterns
    for word in words:
        # Check for common technical patterns
        if len(word) > 2:  # Ignore very short words
            # Common technical patterns
            if (any(char.isdigit() for char in word) or  # Contains numbers (e.g., sql2019)
                word.endswith(('js', 'db', 'ml', 'ai', 'ui', 'ux', 'py')) or  # Common technical suffixes
                word.startswith(('py', 'js', 'ng', 'rx'))):  # Common technical prefixes
                if word in COMMON_SKILLS:
                    found_skills.add(word)
    
    # Look for consecutive words that might form skills
    text_with_boundaries = ' ' + text + ' '
    for i in range(len(words) - 1):
        two_words = ' ' + words[i] + ' ' + words[i + 1] + ' '
        if two_words in text_with_boundaries:
            compound = (words[i] + ' ' + words[i + 1]).lower()
            if compound in COMMON_SKILLS:
                found_skills.add(compound)
    
    return sorted(list(found_skills))

def get_skill_embedding(skill_text: str) -> List[float]:
    """Get BERT embedding for a skill."""
    model = get_model()
    embedding = model.encode([skill_text])[0]
    return embedding.tolist()

def calculate_skill_similarity(skill_embedding: List[float], target_embedding: List[float]) -> float:
    """Calculate cosine similarity between two skill embeddings."""
    embedding1 = np.array(skill_embedding).reshape(1, -1)
    embedding2 = np.array(target_embedding).reshape(1, -1)
    return float(cosine_similarity(embedding1, embedding2)[0][0])

def find_matching_users(desired_skill: str, all_skills: List[Tuple[int, str, List[float]]]) -> List[Tuple[int, float]]:
    """
    Find users with similar skills using cosine similarity.
    Returns list of (user_id, similarity_score) tuples.
    """
    desired_embedding = get_skill_embedding(desired_skill)
    
    matches = []
    for user_id, skill_name, embedding in all_skills:
        if embedding:
            similarity = calculate_skill_similarity(embedding, desired_embedding)
            matches.append((user_id, similarity))
    
    # Sort by similarity score in descending order
    matches.sort(key=lambda x: x[1], reverse=True)
    return matches[:10]  # Return top 10 matches