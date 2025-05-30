"""
Text analysis module for article processing using Hugging Face models.
Provides functions for summarization, sentiment analysis, and bias detection.
"""
import logging
import json
import os
import traceback
from typing import Dict, List, Union, Optional, Any
import torch
from transformers import (
    AutoModelForSeq2SeqLM, 
    AutoTokenizer,
    pipeline
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global variables to store models and tokenizers
_summarization_model = None
_summarization_tokenizer = None
_classifier_pipeline = None

# Model configurations
MODEL_NAME = "t5-base"  # Changed from "google/flan-t5-large" to "t5-base" to avoid sentencepiece dependency
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
MAX_NEW_TOKENS = 256

def initialize_models():
    """Initialize all models at startup to avoid repeated loading"""
    global _summarization_model, _summarization_tokenizer, _classifier_pipeline
    
    try:
        logger.info(f"Initializing models on device: {DEVICE}")
        
        # Load model and tokenizer once
        _summarization_model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
        _summarization_tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        
        # Move model to appropriate device
        _summarization_model = _summarization_model.to(DEVICE)
        
        # Create zero-shot classification pipeline
        _classifier_pipeline = pipeline(
            "zero-shot-classification",
            model=MODEL_NAME,
            device=0 if DEVICE == "cuda" else -1
        )
        
        logger.info("Models successfully initialized")
        return True
    except Exception as e:
        logger.error(f"Error initializing models: {e}")
        traceback.print_exc()
        return False

def generate_text(prompt: str, max_new_tokens: int = MAX_NEW_TOKENS) -> str:
    """Generate text using the T5 model based on a prompt"""
    global _summarization_model, _summarization_tokenizer
    
    # Initialize models if they're not already loaded
    if _summarization_model is None or _summarization_tokenizer is None:
        success = initialize_models()
        if not success:
            logger.error("Failed to initialize models for text generation")
            return ""
    
    try:
        # For T5 models, add the prefix for the task
        if prompt.startswith("summarize:") or prompt.startswith("translate:"):
            # Already has a prefix
            t5_prompt = prompt
        else:
            # Add summarize prefix for T5
            t5_prompt = f"summarize: {prompt}"
            
        # Tokenize input
        inputs = _summarization_tokenizer(t5_prompt, return_tensors="pt", max_length=1024, truncation=True).to(DEVICE)
        
        # Generate output
        outputs = _summarization_model.generate(
            **inputs, 
            max_new_tokens=max_new_tokens, 
            do_sample=True,
            temperature=0.7,
            top_p=0.9,
        )
        
        # Decode and return
        response = _summarization_tokenizer.decode(outputs[0], skip_special_tokens=True)
        return response.strip()
    except Exception as e:
        logger.error(f"Error generating text: {e}")
        traceback.print_exc()
        return ""

def classify_text(text: str, labels: List[str]) -> Dict[str, float]:
    """Classify text using zero-shot classification"""
    global _classifier_pipeline
    
    # Initialize models if they're not already loaded
    if _classifier_pipeline is None:
        success = initialize_models()
        if not success:
            logger.error("Failed to initialize models for text classification")
            return {label: 0.0 for label in labels}
    
    try:
        # For T5 model, we need to make a suitable hypothesis for each label
        # Run classification
        result = _classifier_pipeline(text, labels, hypothesis_template="This text is about {}")
        
        # Return dictionary of labels and scores
        return {
            label: score 
            for label, score in zip(result["labels"], result["scores"])
        }
    except Exception as e:
        logger.error(f"Error classifying text: {e}")
        traceback.print_exc()
        return {label: 0.0 for label in labels}

def summarize_article(text: str) -> str:
    """Generate a bullet-point summary of an article"""
    
    # Truncate text if it's too long (T5 has a context limit)
    max_input_length = 512
    if len(text) > max_input_length:
        text = text[:max_input_length]
    
    # T5 requires a prefix for the task
    prompt = f"summarize: {text}"
    
    try:
        response = generate_text(prompt, max_new_tokens=MAX_NEW_TOKENS)
        
        # Format the response as bullet points if it isn't already
        if not response.startswith("* ") and not response.startswith("- "):
            # Split by sentences and add bullet points
            sentences = response.split(". ")
            bullet_points = []
            for sentence in sentences:
                if sentence:
                    # Clean and add bullet point
                    clean_sentence = sentence.strip()
                    if clean_sentence:
                        if not clean_sentence.endswith("."):
                            clean_sentence += "."
                        bullet_points.append(f"* {clean_sentence}")
            
            if bullet_points:
                return "\n".join(bullet_points)
        
        # Return the raw response if parsing fails
        return response
    except Exception as e:
        logger.error(f"Error summarizing article: {e}")
        traceback.print_exc()
        return ""

def analyze_sentiment(text: str) -> str:
    """Analyze the sentiment of an article (positive, negative, neutral)"""
    
    # Truncate text if it's too long
    max_input_length = 512
    if len(text) > max_input_length:
        text = text[:max_input_length]
    
    try:
        # Use zero-shot classification for sentiment
        sentiment_labels = ["positive", "negative", "neutral"]
        result = classify_text(text, sentiment_labels)
        
        # Return the sentiment with highest score
        return max(result.items(), key=lambda x: x[1])[0]
    except Exception as e:
        logger.error(f"Error analyzing sentiment: {e}")
        traceback.print_exc()
        return "neutral"  # Default to neutral on error

def detect_bias(text: str) -> str:
    """Detect political bias in an article"""
    
    # Truncate text if it's too long
    max_input_length = 512
    if len(text) > max_input_length:
        text = text[:max_input_length]
    
    try:
        # First classify into broad categories
        broad_labels = ["left", "center", "right"]
        broad_result = classify_text(text, broad_labels)
        
        # Get the top category
        top_category = max(broad_result.items(), key=lambda x: x[1])[0]
        
        # If the top category is left or right, do a more fine-grained classification
        if top_category == "left":
            fine_labels = ["left", "mid left"]
            fine_result = classify_text(text, fine_labels)
            return max(fine_result.items(), key=lambda x: x[1])[0]
        elif top_category == "right":
            fine_labels = ["right", "mid right"]
            fine_result = classify_text(text, fine_labels)
            return max(fine_result.items(), key=lambda x: x[1])[0]
        else:
            return "center"
    except Exception as e:
        logger.error(f"Error detecting bias: {e}")
        traceback.print_exc()
        return "center"  # Default to center on error

def process_article_text(text: str, task: str) -> Any:
    """
    General-purpose interface for text analysis tasks
    
    Args:
        text: The article text to analyze
        task: The task to perform (summarization, sentiment, bias)
        
    Returns:
        The result of the specified task
    """
    if not text:
        logger.warning("Empty text provided for analysis")
        return None
    
    try:
        if task == "summarization":
            return summarize_article(text)
        elif task == "sentiment":
            return analyze_sentiment(text)
        elif task == "bias":
            return detect_bias(text)
        else:
            logger.error(f"Unknown task: {task}")
            return None
    except Exception as e:
        logger.error(f"Error in process_article_text: {e}")
        traceback.print_exc()
        return None

def analyze_full_article(text: str) -> Dict[str, Any]:
    """
    Perform complete analysis on article text
    
    Args:
        text: The article text to analyze
        
    Returns:
        Dictionary with summary, sentiment, and bias or None if ANY analysis component fails
    """
    if not text:
        logger.warning("Empty text provided for analysis")
        return None
    
    try:
        # Initialize models if not already loaded
        if _summarization_model is None:
            success = initialize_models()
            if not success:
                logger.error("Failed to initialize models for article analysis")
                return None
        
        # Since T5 doesn't handle multi-task prompts as well as FLAN-T5,
        # we'll run the tasks individually
        summary = summarize_article(text)
        sentiment = analyze_sentiment(text)
        bias = detect_bias(text)
        
        # Only return results if ALL components were successfully generated
        if summary and sentiment and bias:
            return {
                "summary": summary,
                "sentiment": sentiment,
                "bias": bias
            }
            
        # If any component failed, log which ones failed
        if not summary:
            logger.warning("Failed to generate summary")
        if not sentiment:
            logger.warning("Failed to generate sentiment analysis")
        if not bias:
            logger.warning("Failed to generate bias analysis")
            
        logger.warning("One or more analysis components failed - returning None")
        return None
    except Exception as e:
        logger.error(f"Error in full article analysis: {e}")
        traceback.print_exc()
        return None

# Initialize models on module import
if __name__ != "__main__":
    try:
        logger.info("Preloading models...")
        initialize_models()
    except Exception as e:
        logger.error(f"Error preloading models: {e}")
        traceback.print_exc() 