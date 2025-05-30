"""
Test script for topic classification outside of Docker

Usage:
    python test_classification.py "This is a sample article about technology and AI"
"""
import sys
from app.services.topic_modeling.standard_categories import identify_category, STANDARD_CATEGORIES

def test_classification(text):
    category_code = identify_category(text)
    if category_code:
        category = STANDARD_CATEGORIES[category_code]
        print(f"Category: {category['name']} (Code: {category_code})")
        print(f"Description: {category['description']}")
    else:
        print("No category identified")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        article_text = sys.argv[1]
    else:
        article_text = """
        Google has announced a new version of its AI model. The company says the 
        new model is more advanced and will be integrated into its search engine.
        """
    
    test_classification(article_text) 