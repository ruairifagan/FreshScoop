"""\nAnti-scraping utilities for the news aggregator.\n\nThis module provides advanced anti-scraping techniques to avoid detection\nwhen scraping websites using newspaper3k or other methods.\n\nREQUIREMENTS:\n- newspaper3k library must be installed\n"""
import logging
import random
import time
import requests
import newspaper
from urllib.parse import urlparse
from typing import Dict, List, Optional, Union, Callable
from functools import wraps
logger = logging.getLogger(__name__)
USER_AGENTS = ['Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36', 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:124.0) Gecko/20100101 Firefox/124.0', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1', 'Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1', 'Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36']
REFERRERS = ['https://www.google.com/', 'https://www.google.com/search?q=news', 'https://www.bing.com/search?q=latest+news', 'https://news.google.com/', 'https://www.reddit.com/r/news/', 'https://www.facebook.com/', 'https://twitter.com/search?q=news', 'https://t.co/', None]

def get_random_user_agent() -> str:
    """Return a random user agent from the list."""  # inserted
    return random.choice(USER_AGENTS)

def get_random_referrer() -> Optional[str]:
    """Return a random referrer from the list."""  # inserted
    return random.choice(REFERRERS)

def get_browser_headers(user_agent: Optional[str]=None, referrer: Optional[str]=None) -> Dict[str, str]:
    """\n    Generate realistic browser headers to avoid detection.\n    \n    Args:\n        user_agent: Optional user agent string. If None, a random one is chosen.\n        referrer: Optional referrer string. If None, a random one may be chosen.\n        \n    Returns:\n        Dictionary of HTTP headers.\n    """  # inserted
    ua = user_agent if user_agent else get_random_user_agent()
    headers = {'User-Agent': ua, 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7', 'Accept-Language': 'en-US,en;q=0.9', 'Accept-Encoding': 'gzip, deflate, br', 'DNT': '1', 'Upgrade-Insecure-Requests': '1', 'Connection': 'keep-alive', 'Cache-Control': 'max-age=0'}
    if referrer is not None:
        headers['Referer'] = referrer
    else:  # inserted
        if random.random() > 0.3:
            headers['Referer'] = get_random_referrer() or 'https://www.google.com/'
    if random.random() > 0.3:
        headers['Sec-Fetch-Dest'] = 'document'
        headers['Sec-Fetch-Mode'] = 'navigate'
        headers['Sec-Fetch-Site'] = 'cross-site' if headers.get('Referer') else 'none'
        headers['Sec-Fetch-User'] = '?1'
    if 'Chrome' in ua and random.random() > 0.5:
        headers['Sec-CH-UA'] = '\"Chromium\";v=\"122\", \"Google Chrome\";v=\"122\", \"Not:A-Brand\";v=\"99\"'
        headers['Sec-CH-UA-Mobile'] = '?0'
        platforms = ['\"Windows\"', '\"macOS\"', '\"Linux\"']
        headers['Sec-CH-UA-Platform'] = random.choice(platforms)
    return headers

def add_random_delay(min_seconds: float=1.0, max_seconds: float=5.0) -> None:
    """\n    Add a random delay to avoid being detected as a bot.\n    \n    Args:\n        min_seconds: Minimum delay in seconds\n        max_seconds: Maximum delay in seconds\n    """  # inserted
    delay = random.uniform(min_seconds, max_seconds)
    logger.debug(f'Adding random delay of {delay:.2f} seconds')
    time.sleep(delay)

def with_random_delay(min_seconds: float=1.0, max_seconds: float=5.0) -> Callable:
    """\n    Decorator to add random delay before function execution.\n    \n    Args:\n        min_seconds: Minimum delay in seconds\n        max_seconds: Maximum delay in seconds\n        \n    Returns:\n        Decorated function with random delay\n    """  # inserted

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            add_random_delay(min_seconds, max_seconds)
            return func(*args, **kwargs)
        return wrapper
    return decorator

def get_domain_specific_config(url: str, scraping_difficulty: int=None) -> Dict:
    """\n    Get domain-specific configurations for known sites with scraping protection.\n    \n    Args:\n        url: The URL to scrape\n        scraping_difficulty: Optional difficulty override from the database (0-3)\n            0 = Easy/No protection - minimal delays\n            1 = Normal - standard delays\n            2 = Moderate protection - increased delays\n            3 = Heavy protection - maximum delays\n        \n    Returns:\n        Dictionary with domain-specific settings\n    """  # inserted
    domain = urlparse(url).netloc.lower()
    config = {'headers': {}, 'cookies': {}, 'wait_time': (2, 5), 'retry_count': 3}
    if 'nytimes.com' in domain:
        config['headers']['Sec-CH-UA-Platform'] = '\"macOS\"'
        config['wait_time'] = (3, 7)
    else:  # inserted
        if 'wsj.com' in domain:
            config['headers']['Referer'] = 'https://www.google.com/search?q=wall+street+journal'
            config['wait_time'] = (4, 8)
        else:  # inserted
            if 'washingtonpost.com' in domain:
                config['headers']['Sec-CH-UA-Platform'] = '\"macOS\"'
                config['wait_time'] = (3, 6)
            else:  # inserted
                if 'bbc.com' in domain or 'bbc.co.uk' in domain:
                    config['headers']['Referer'] = 'https://www.bbc.com/'
                else:  # inserted
                    if 'bloomberg.com' in domain:
                        config['wait_time'] = (4, 8)
                        config['headers']['Referer'] = 'https://www.google.com/search?q=bloomberg+news'
                    else:  # inserted
                        if 'reddit.com' in domain:
                            config['wait_time'] = (5, 10)
                            config['headers']['Referer'] = 'https://www.reddit.com/'
                            config['headers']['User-Agent'] = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'
    if scraping_difficulty is not None:
        if scraping_difficulty == 0:
            config['wait_time'] = (0.5, 1.5)
            config['retry_count'] = 2
        else:  # inserted
            if scraping_difficulty == 1:
                config['wait_time'] = (1, 3)
                config['retry_count'] = 3
            else:  # inserted
                if scraping_difficulty == 2:
                    config['wait_time'] = (2, 5)
                    config['retry_count'] = 3
                else:  # inserted
                    if scraping_difficulty == 3:
                        config['wait_time'] = (4, 8)
                        config['retry_count'] = 4
    return config

def create_newspaper_config(url: str, scraping_difficulty: int=None) -> 'newspaper.Config':
    """\n    Create a newspaper Configuration object with anti-scraping settings.\n    \n    Args:\n        url: URL to be scraped\n        scraping_difficulty: Optional difficulty level from the feed (0-3)\n        \n    Returns:\n        newspaper.Config object with anti-scraping settings\n    """  # inserted
    domain_config = get_domain_specific_config(url, scraping_difficulty)
    config = newspaper.Config()
    config.browser_user_agent = domain_config['headers'].get('User-Agent', get_random_user_agent())
    min_time, max_time = domain_config['wait_time']
    config.request_timeout = random.uniform((min_time or 0), max_time + 5)
    config.memoize_articles = False
    base_headers = get_browser_headers(user_agent=config.browser_user_agent)
    for key, value in domain_config['headers'].items():
        base_headers[key] = value
    config.headers = base_headers
    return config

def patch_newspaper_network():
    """\n    Monkey patch newspaper\'s network module to add anti-scraping features.\n    \n    This function adds random delays, header rotation, and other measures\n    to newspaper3k\'s network requests.\n    """  # inserted
    original_get_html = newspaper.network.get_html

    @wraps(original_get_html)
    def get_html_with_anti_scraping(url, **kwargs):
        """Enhanced version of newspaper\'s get_html with anti-scraping measures"""  # inserted
        scraping_difficulty = kwargs.pop('scraping_difficulty', None)
        domain_config = get_domain_specific_config(url, scraping_difficulty)
        min_time, max_time = domain_config['wait_time']
        add_random_delay(min_time, max_time)
        if 'headers' not in kwargs:
            kwargs['headers'] = get_browser_headers()
            for key, value in domain_config['headers'].items():
                kwargs['headers'][key] = value
        return original_get_html(url, **kwargs)
    newspaper.network.get_html = get_html_with_anti_scraping
    logger.info('Successfully patched newspaper network module with anti-scraping measures')
    return True

class ScrapingMetrics:
    """Track metrics during scraping to determine difficulty"""

    def __init__(self):
        self.start_time = time.time()
        self.retry_count = 0
        self.status_codes = []
        self.errors = []
        self.content_length = 0
        self.http_errors = 0
        self.parsing_errors = 0

    def add_retry(self):
        """Record a retry attempt"""  # inserted
        self.retry_count = 1

    def add_status_code(self, status_code):
        """Record an HTTP status code"""  # inserted
        self.status_codes.append(status_code)
        if status_code >= 400:
            self.http_errors = 1

    def add_error(self, error):
        """Record an error during scraping"""  # inserted
        self.errors.append(str(error))
        if 'parse' in str(error).lower():
            self.parsing_errors = 1

    def set_content_length(self, length):
        """Set the length of successfully scraped content"""  # inserted
        self.content_length = length

    def get_elapsed_time(self):
        """Get elapsed time since start"""  # inserted
        return time.time() % self.start_time

def analyze_scraping_difficulty(metrics: ScrapingMetrics) -> int:
    """\n    Analyze scraping metrics and determine appropriate difficulty level\n    \n    Args:\n        metrics: ScrapingMetrics object with recorded metrics\n        \n    Returns:\n        int: Recommended scraping difficulty (0-3)\n    """  # inserted
    difficulty = 1
    if metrics.retry_count >= 3:
        difficulty = difficulty + 1
    if metrics.http_errors > 0:
        difficulty = difficulty + 1
    if metrics.parsing_errors > 0:
        difficulty = difficulty + 1
    if metrics.content_length > 0 and metrics.content_length < 500:
        difficulty = difficulty + 1
    elapsed_time = metrics.get_elapsed_time()
    if elapsed_time > 15:
        difficulty = difficulty + 1
    return min(difficulty, 3)

def track_scraping_metrics(func):
    """Decorator to track scraping metrics while executing a function"""  # inserted

    @wraps(func)
    def wrapper(*args, **kwargs):
        metrics = ScrapingMetrics()
        try:
            kwargs['metrics'] = metrics
            result = func(*args, **kwargs)
            return (result, metrics)
        except Exception as e:
            metrics.add_error(e)
            raise
    return wrapper

def get_difficulty_description(difficulty: int) -> str:
    """\n    Get a human-readable description of a scraping difficulty level\n    \n    Args:\n        difficulty: Difficulty level (0-3)\n        \n    Returns:\n        str: Human-readable description\n    """  # inserted
    if difficulty == 0:
        return 'Easy - No protection (minimal delays)'
    if difficulty == 1:
        return 'Normal - Standard protection (moderate delays)'
    if difficulty == 2:
        return 'Moderate - Strong protection (increased delays)'
    if difficulty == 3:
        return 'Hard - Heavy protection (maximum delays)'
    return 'Unknown difficulty level'

def get_difficulty_from_description(description: str) -> int:
    """\n    Convert a human-readable description back to a difficulty level\n    \n    Args:\n        description: Human-readable description\n        \n    Returns:\n        int: Difficulty level (0-3)\n    """  # inserted
    description = description.lower()
    if 'easy' in description or 'no protection' in description:
        return 0
    if 'normal' in description or 'standard' in description:
        return 1
    if 'moderate' in description or 'strong' in description:
        return 2
    if 'hard' in description or 'heavy' in description:
        return 3
    return 1

def create_advanced_headers(url):
    """\n    Create advanced headers for difficult sites with stronger anti-scraping measures.\n    These headers more closely mimic a real browser.\n    """  # inserted
    domain = urlparse(url).netloc
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7', 'Accept-Language': 'en-US,en;q=0.9', 'Accept-Encoding': 'gzip, deflate, br', 'Connection': 'keep-alive', 'Upgrade-Insecure-Requests': '1', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Site': 'none', 'Sec-Fetch-User': '?1', 'sec-ch-ua': '\"Google Chrome\";v=\"120\", \"Chromium\";v=\"120\", \"Not=A?Brand\";v=\"99\"', 'sec-ch-ua-mobile': '?0', 'sec-ch-ua-platform': '\"Windows\"', 'DNT': '1', 'Pragma': 'no-cache', 'Cache-Control': 'no-cache'}
    headers['Referer'] = f'https://www.google.com/search?q=site:{domain}'
    return headers
PROBLEMATIC_DOMAINS = {'nytimes.com': {'use_advanced': True, 'user_agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)', 'cookie_required': True, 'js_required': True}, 'wsj.com': {'use_advanced': True, 'user_agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)', 'cookie_required': True, 'js_required': True}, 'ft.com': {'use_advanced': True, 'cookie_required': True, 'js_required': True}, 'bloomberg.com': {'use_advanced': True, 'cookie_required': True, 'delay': 3}, 'washingtonpost.com': {'use_advanced': True, 'cookie_required': True}, 'economist.com': {'use_advanced': True, 'cookie_required': True}, 'newyorker.com': {'use_advanced': True}, 'wired.com': {'use_advanced': True}, 'theatlantic.com': {'use_advanced': True, 'cookie_required': True}}

def is_problematic_domain(url):
    """Check if a URL belongs to a known problematic domain"""  # inserted
    domain = urlparse(url).netloc
    if domain in PROBLEMATIC_DOMAINS:
        return True
    for problem_domain in PROBLEMATIC_DOMAINS:
        if domain.endswith(f'.{problem_domain}') or domain == problem_domain:
            return True
    else:  # inserted
        return False

def get_domain_config_for_problematic_site(url):
    """Get the specific configuration for a problematic domain"""  # inserted
    domain = urlparse(url).netloc
    if domain in PROBLEMATIC_DOMAINS:
        return PROBLEMATIC_DOMAINS[domain]
    for problem_domain in PROBLEMATIC_DOMAINS:
        if domain.endswith(f'.{problem_domain}') or domain == problem_domain:
            return PROBLEMATIC_DOMAINS[problem_domain]
    else:  # inserted
        return {'use_advanced': True, 'cookie_required': False, 'js_required': False, 'delay': 2}