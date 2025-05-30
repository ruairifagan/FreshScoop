"""
Keyword Extraction Service for Articles

This service extracts keywords and key phrases from article content to enable
article linking by shared topics and terminology.

REQUIREMENTS:
- spaCy library with en_core_web_sm model (python -m spacy download en_core_web_sm)
"""

import logging
import json
import re
from typing import List, Dict, Any, Set
import spacy
from collections import Counter

logger = logging.getLogger(__name__)

# Load spaCy model - this is a required dependency
try:
    nlp = spacy.load("en_core_web_sm")
    logger.info("spaCy model loaded successfully for keyword extraction")
except Exception as e:
    logger.error(f"CRITICAL ERROR: Could not load spaCy model: {e}")
    logger.error("The system requires spaCy with the en_core_web_sm model.")
    logger.error("Install with: python -m spacy download en_core_web_sm")
    raise ImportError("Required spaCy model not available") from e

# Stopwords to exclude from keywords
ADDITIONAL_STOPWORDS = {
    "said", "says", "told", "according", "reported", "article", 
    "reuters", "ap", "afp", "read", "click", "share", "comment",
    "follow", "like", "subscribe", "watch", "listen", "download",
    "email", "privacy", "policy", "terms", "copyright", "reserved",
    "rights", "news", "latest", "breaking", "update", "exclusive",
    "report", "story", "published", "updated", "pm", "am", "gmt",
    "utc", "et", "pt", "post", "press", "media", "release",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
}

def extract_keywords(text: str, title: str = "", max_keywords: int = 15, min_freq: int = 1) -> List[str]:
    """
    Extract the most important keywords from the article text
    
    Args:
        text: The article text to extract keywords from
        title: The article title (weighted more heavily)
        max_keywords: Maximum number of keywords to return
        min_freq: Minimum frequency for a term to be included
        
    Returns:
        List of extracted keywords
    """
    if not text and not title:
        return []
    
    # Combine title and text, with title repeated for emphasis
    full_text = f"{title} {title} {title} {text}"
    
    # Process the text with spaCy
    doc = nlp(full_text)
    
    # Extract candidate keywords (nouns, proper nouns, and important adjectives)
    keywords = []
    for token in doc:
        if (token.pos_ in {"NOUN", "PROPN"} or 
            (token.pos_ == "ADJ" and token.dep_ in {"amod", "compound"})):
            # Filter out stopwords and short terms
            if (not token.is_stop and 
                len(token.text) > 2 and 
                token.text.lower() not in ADDITIONAL_STOPWORDS):
                keywords.append(token.lemma_.lower())
    
    # Count frequencies
    keyword_freq = Counter(keywords)
    
    # Filter by minimum frequency
    filtered_keywords = [k for k, c in keyword_freq.items() if c >= min_freq]
    
    # Sort by frequency (descending)
    sorted_keywords = sorted(filtered_keywords, 
                             key=lambda k: keyword_freq[k], 
                             reverse=True)
    
    # Return top keywords up to max_keywords
    return sorted_keywords[:max_keywords]

def extract_named_entities(text: str, title: str = "") -> Dict[str, List[str]]:
    """
    Extract named entities from the article text
    
    Args:
        text: The article text to extract entities from
        title: The article title
        
    Returns:
        Dictionary of entity types and their values
    """
    if not text and not title:
        return {}
    
    # Combine title and text
    full_text = f"{title}. {text}"
    
    # Process the text with spaCy
    doc = nlp(full_text)
    
    # Extract entities
    entities = {}
    for ent in doc.ents:
        entity_type = ent.label_
        entity_text = ent.text
        
        # Skip very short entities
        if len(entity_text) <= 2:
            continue
            
        # Initialize entity type if not present
        if entity_type not in entities:
            entities[entity_type] = []
            
        # Add entity if not already present
        if entity_text not in entities[entity_type]:
            entities[entity_type].append(entity_text)
    
    return entities

def extract_keyphrases(text: str, title: str = "", max_phrases: int = 10) -> List[str]:
    """
    Extract key phrases from article text
    
    Args:
        text: The article text
        title: The article title
        max_phrases: Maximum number of phrases to return
        
    Returns:
        List of key phrases
    """
    if not text and not title:
        return []
    
    # Combine title and text
    full_text = f"{title}. {text}"
    
    # Process the text with spaCy
    doc = nlp(full_text)
    
    # Extract noun chunks as potential key phrases
    phrases = []
    for chunk in doc.noun_chunks:
        # Filter out chunks with stopwords and short chunks
        if (not chunk.root.is_stop and 
            len(chunk.text) > 3 and 
            len(chunk.text.split()) <= 4):  # Limit to max 4 words
            phrases.append(chunk.text.lower())
    
    # Count frequencies
    phrase_freq = Counter(phrases)
    
    # Sort by frequency (descending)
    sorted_phrases = sorted(phrase_freq.keys(), 
                           key=lambda k: phrase_freq[k], 
                           reverse=True)
    
    # Return top phrases up to max_phrases
    return sorted_phrases[:max_phrases]

def get_all_terms(text: str, title: str = "") -> Dict[str, Any]:
    """
    Extract all types of key terms from article text
    
    Args:
        text: The article text
        title: The article title
        
    Returns:
        Dictionary with keywords, keyphrases, and entities
    """
    return {
        "keywords": extract_keywords(text, title),
        "keyphrases": extract_keyphrases(text, title),
        "entities": extract_named_entities(text, title)
    } 