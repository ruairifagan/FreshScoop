"""\nStandard Categories for Article Classification\n\nThis module defines standard categories for news articles that provide a consistent\ntaxonomy across the application, with a focus on Technology, Sports, and Politics.\n"""

STANDARD_CATEGORIES = {
    "POLITICS": {
        "name": "Politics",
        "description": "News related to government, elections, politicians, and policy",
        "keywords": [
            "politics", "government", "election", "president", "vote", "congress", 
            "parliament", "senate", "house", "democrat", "republican", "policy", 
            "minister", "chancellor", "prime minister", "legislation", "law", "bill", 
            "campaign", "political", "politician", "MP", "senator", "democracy", 
            "democratic", "diplomacy", "diplomatic", "constitutional", "judiciary", 
            "court", "supreme court", "judicial", "ruling", "candidate"
        ]
    },
    "TECHNOLOGY": {
        "name": "Technology",
        "description": "News related to technology, gadgets, software, and digital innovation",
        "keywords": [
            "technology", "tech", "software", "hardware", "computer", "AI", "artificial intelligence",
            "machine learning", "data", "algorithm", "robot", "automation", "internet", "digital",
            "cybersecurity", "cyber", "startup", "innovation", "programming", "code", "developer",
            "app", "application", "smartphone", "mobile", "device", "gadget", "electronics",
            "computing", "bitcoin", "blockchain", "cryptocurrency", "crypto", "VR", "AR", "virtual reality"
        ]
    },
    "BUSINESS": {
        "name": "Business",
        "description": "News related to business, economy, markets, and finance",
        "keywords": [
            "business", "economy", "economic", "market", "stock", "finance", "financial",
            "investment", "investor", "trade", "trading", "commerce", "commercial", "industry",
            "industrial", "corporate", "corporation", "company", "enterprise", "entrepreneur",
            "GDP", "recession", "inflation", "banking", "bank", "loan", "debt", "credit",
            "mortgage", "insurance", "tax", "taxation", "fiscal", "monetary", "budget"
        ]
    },
    "SPORTS": {
        "name": "Sports",
        "description": "News related to sports, athletics, and games",
        "keywords": [
            "sports", "sport", "game", "match", "tournament", "championship", "athlete",
            "athletic", "soccer", "football", "basketball", "baseball", "hockey", "tennis",
            "golf", "rugby", "cricket", "swimming", "volleyball", "boxing", "wrestling",
            "Olympics", "Olympic", "league", "tournament", "cup", "score", "player", "team",
            "coach", "manager", "stadium", "arena", "race", "racing", "competition"
        ]
    }
}

def identify_category(text: str) -> str:
    """\n    Identify the most likely category for a given text\n    \n    Args:\n        text: The text to categorize\n        \n    Returns:\n        The category code (e.g., \"POLITICS\", \"BUSINESS\")\n    """  # inserted
    if not text:
        return None
    text = text.lower()
    category_scores = {}
    title_weight = 2.0
    title_part = text[:200]
    for category_code, category_data in STANDARD_CATEGORIES.items():
        score = 0
        for keyword in category_data['keywords']:
            keyword_lower = keyword.lower()
            if keyword_lower in title_part:
                score += title_weight
            if keyword_lower in text:
                score += 1
            import re
            word_pattern = r'\b{}\b'.format(re.escape(keyword_lower))
            exact_matches = len(re.findall(word_pattern, text))
            if exact_matches > 0:
                score += exact_matches * 0.5
        if score > 0:
            category_scores[category_code] = score
    if not category_scores:
        return None
    return max(category_scores.items(), key=lambda x: x[1])[0]