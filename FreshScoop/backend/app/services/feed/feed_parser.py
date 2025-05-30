"""
Feed parsing functionality with robust fallback mechanisms for problematic feeds.
This module provides various functions to parse different types of feeds,
with multiple fallback strategies to handle problematic or malformed feeds.
"""
import logging
import feedparser
import re
import xml.etree.ElementTree as ET
from typing import Dict, Any, Tuple, Optional
from urllib.parse import urlparse
import io
import warnings
import requests
import random
import time
import base64
import zlib
import gzip
from ..feed.anti_scraping import get_browser_headers, add_random_delay, get_domain_specific_config, analyze_scraping_difficulty, ScrapingMetrics
try:
    from bs4 import BeautifulSoup
    BEAUTIFUL_SOUP_AVAILABLE = True
except ImportError:
    BEAUTIFUL_SOUP_AVAILABLE = False
    warnings.warn('BeautifulSoup not available. Feed cleanup capabilities will be limited.')
logger = logging.getLogger(__name__)

def detect_binary_content(content):
    """
    Detect if content appears to be binary or obfuscated rather than valid XML/HTML.
    Returns True if the content seems to be binary/obfuscated.
    """
    xml_indicators = ['<?xml', '<rss', '<feed', '<html', '<!DOCTYPE']
    if any(indicator in content[:100].lower() for indicator in xml_indicators):
        return False
    unusual_char_count = 0
    sample_length = min(1000, len(content))
    sample = content[:sample_length]
    for char in sample:
        if ord(char) < 32 and char not in ['\n', '\r', '\t']:
            unusual_char_count += 1
        if ord(char) > 127:
            unusual_char_count += 1
    if unusual_char_count / sample_length > 0.15:
        logger.warning(f"Content appears to be binary or obfuscated: {unusual_char_count / sample_length:.2%} unusual characters")
        return True
    return False

def fetch_with_evasion(url, difficulty_level=2, metrics=None, feed_title=None):
    """
    Fetch content with appropriate anti-scraping evasion techniques based on difficulty level.
    
    Difficulty levels:
    0 - Easy/No protection (minimal delays)
    1 - Normal (standard delays)
    2 - Moderate protection (increased delays)
    3 - Heavy protection (maximum evasion techniques)
    
    Returns tuple of (content, success, recommended_difficulty)
    """
    logger.info(f'Fetching URL with evasion level {difficulty_level}: {url}')
    if metrics is None:
        metrics = ScrapingMetrics()
    metrics.start_time = time.time()
    domain_config = get_domain_specific_config(url, difficulty_level)
    min_time, max_time = domain_config['wait_time']
    add_random_delay(min_time, max_time)
    headers = get_browser_headers()
    headers['Accept'] = 'application/rss+xml, application/atom+xml, application/xml, text/xml, */*'
    if difficulty_level >= 2:
        headers.update({
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Referer': 'https://www.google.com/search?q=' + urlparse(url).netloc,
            'DNT': '1',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'cross-site',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0'
        })
    for key, value in domain_config['headers'].items():
        headers[key] = value
    try:
        import requests
        if difficulty_level >= 3:
            session = requests.Session()
            domain = urlparse(url).netloc
            main_url = f'https://{domain}'
            logger.info(f'Using advanced evasion: visiting main site first: {main_url}')
            try:
                main_response = session.get(main_url, headers=headers, timeout=20, allow_redirects=True)
                add_random_delay(1.5, 3.0)
                metrics.cookies_received = len(session.cookies) > 0
                response = session.get(url, headers=headers, timeout=20, allow_redirects=True)
            except Exception as e:
                logger.error(f'Error in advanced evasion sequence: {str(e)}')
                response = requests.get(url, headers=headers, timeout=15)
        else:
            response = requests.get(url, headers=headers, timeout=15)
        metrics.add_status_code(response.status_code)
        metrics.set_content_length(len(response.content))
        if 'content-type' in response.headers:
            logger.info(f"Content-Type: {response.headers['content-type']}")
        metrics.end_time = time.time()
        if response.status_code != 200:
            metrics.add_error(f'HTTP {response.status_code}')
            logger.error(f'Failed to fetch {url}: HTTP {response.status_code}')
            if response.status_code in [403, 429, 503]:
                recommended_difficulty = min(3, difficulty_level + 1)
                return (None, False, recommended_difficulty)
            return (None, False, difficulty_level)
        
        content = response.text
        if detect_binary_content(content):
            logger.warning('Detected binary/obfuscated content - anti-scraping measures likely in effect')
            metrics.add_error('Binary/obfuscated content detected')
            if difficulty_level >= 3:
                alt_url = None
                alt_content = None
                if 'thesun.co.uk' in url or 'metro.co.uk' in url:
                    url_variants = []
                    if '/feed/' in url:
                        url_variants.append(url.replace('/feed/', '/feed/atom/'))
                    elif '/feed/atom/' in url:
                        url_variants.append(url.replace('/feed/atom/', '/feed/rss/'))
                    
                    for variant in url_variants:
                        logger.info(f'Trying alternative feed URL: {variant}')
                        try:
                            add_random_delay(2.0, 4.0)
                            alt_response = session.get(variant, headers=headers, timeout=15, allow_redirects=True)
                            if alt_response.status_code == 200:
                                alt_content = alt_response.text
                                if not detect_binary_content(alt_content):
                                    logger.info('Alternative URL returned valid content')
                                    return (alt_content, True, difficulty_level)
                        except Exception as e:
                            logger.warning(f'Error fetching alternative URL: {str(e)}')
                return (None, False, 4)
            else:
                recommended_difficulty = min(3, difficulty_level + 1)
                return (None, False, recommended_difficulty)
        else:
            return (content, True, difficulty_level)
    except Exception as e:
        logger.error(f'Error fetching URL: {str(e)}')
        metrics.add_error(str(e))
        metrics.end_time = time.time()
        error_str = str(e).lower()
        if 'timeout' in error_str or 'connection' in error_str:
            recommended_difficulty = min(3, difficulty_level + 1)
        else:
            recommended_difficulty = difficulty_level
        return (None, False, recommended_difficulty)

def web_scrape_as_fallback(url, feed_title=None):
    """
    Fallback method to scrape the website directly when feed parsing fails.
    Used as a last resort when all other methods fail.
    
    Returns tuple of (feed content as XML, success)
    """
    logger.warning(f'Attempting direct web scraping for {url} as last resort')
    try:
        import requests
        domain = urlparse(url).netloc
        if '/feed' in url or '/rss' in url or '/atom' in url:
            web_url = f'https://{domain}'
        else:
            web_url = url
        logger.info(f'Scraping content from: {web_url}')
        headers = get_browser_headers()
        headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Referer': 'https://www.google.com/',
            'DNT': '1'
        })
        response = requests.get(web_url, headers=headers, timeout=20)
        if response.status_code != 200:
            logger.error(f'Failed to access website: HTTP {response.status_code}')
            return (None, False)
        
        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')
        articles = []
        selectors = ['a.article-title', 'a.headline', 'h3 a', '.article-card a', '.story-card a', '.headline a', 'article a', '.list-item a', '.story a', '.entry-title a', '.post-title a']
        for selector in selectors:
            for a in soup.select(selector):
                title = a.get_text().strip()
                link = a.get('href')
                if link and not link.startswith('http'):
                    domain_url = f'https://{domain}'
                    if link.startswith('/'):
                        link = domain_url + link
                    else:
                        link = domain_url + '/' + link
                if title and link and len(title) > 10 and not any(article['link'] == link for article in articles):
                    articles.append({'title': title, 'link': link})
                if len(articles) >= 20:
                    break
            if len(articles) >= 10:
                break
        
        if articles:
            logger.info(f'Successfully scraped {len(articles)} articles from website')
            feed_xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
            feed_xml += '<rss version="2.0">\n<channel>\n'
            feed_xml += f"<title>{feed_title or f'News from {domain}'}</title>\n"
            feed_xml += f'<link>https://{domain}</link>\n'
            feed_xml += f'<description>Latest news from {domain}</description>\n'
            for entry in articles:
                feed_xml += '<item>\n'
                feed_xml += f"<title><![CDATA[{entry['title']}]]></title>\n"
                feed_xml += f"<link>{entry['link']}</link>\n"
                feed_xml += f'<description><![CDATA[Article from {domain}]]></description>\n'
                feed_xml += '</item>\n'
            feed_xml += '</channel>\n</rss>'
            return (feed_xml, True)
        else:
            logger.error('Failed to extract any articles from website')
            return (None, False)
    except Exception as e:
        logger.error(f'Error in web scraping fallback: {str(e)}')
        return (None, False)

def clean_with_beautifulsoup(content):
    """
    Use BeautifulSoup with html5lib to clean and normalize XML/HTML content.
    This is especially effective for handling malformed feeds with mixed HTML/XML.
    
    Requires beautifulsoup4 package to be installed.
    Will attempt to use lxml for XML parsing, falling back to html5lib or default parser.
    """
    try:
        rss_start = content.find('<rss')
        xml_start = content.find('<?xml')
        feed_start = content.find('<feed')
        start_pos = 0
        if xml_start >= 0:
            start_pos = xml_start
        if rss_start >= 0 and (xml_start < 0 or rss_start < xml_start):
            start_pos = rss_start
        if feed_start >= 0 and (start_pos == 0 or feed_start < start_pos):
            start_pos = feed_start
        
        end_pos = content.rfind('</rss>')
        if end_pos <= 0:
            end_pos = content.rfind('</feed>')
        if end_pos > 0:
            end_pos = end_pos + 7
        else:
            end_pos = len(content)
        
        if start_pos > 0 or end_pos < len(content):
            logger.info(f'Extracting feed content from positions {start_pos} to {end_pos}')
            content = content[start_pos:end_pos]
        
        if not content.startswith('<?xml'):
            content = '<?xml version="1.0" encoding="UTF-8"?>\n' + content
        
        parser = None
        parser_name = None
        try:
            import lxml
            parser = 'lxml-xml'
            parser_name = 'lxml XML'
            logger.info('Using lxml XML parser for BeautifulSoup')
        except ImportError:
            try:
                import html5lib
                parser = 'html5lib'
                parser_name = 'html5lib'
                logger.info('lxml not available, using html5lib parser')
                from bs4 import XMLParsedAsHTMLWarning
                import warnings
                warnings.filterwarnings('ignore', category=XMLParsedAsHTMLWarning)
            except ImportError:
                parser = 'html.parser'
                parser_name = 'default HTML'
                logger.info('lxml and html5lib not available, using default parser')
                from bs4 import XMLParsedAsHTMLWarning
                import warnings
                warnings.filterwarnings('ignore', category=XMLParsedAsHTMLWarning)
        
        logger.info(f'Parsing feed with {parser_name} parser')
        soup = BeautifulSoup(content, parser)
        rss_element = soup.find('rss')
        if not rss_element:
            rss_element = soup.find('feed')
        
        if rss_element:
            logger.info(f"Found {'RSS' if rss_element.name == 'rss' else 'Atom'} element, extracting cleaned XML")
            cleaned_content = str(rss_element)
            if not cleaned_content.startswith('<?xml'):
                cleaned_content = '<?xml version="1.0" encoding="UTF-8"?>\n' + cleaned_content
            return cleaned_content
        
        logger.warning('No RSS/Atom element found, attempting to reconstruct feed structure')
        channel_element = soup.find('channel')
        if channel_element:
            items = channel_element.find_all('item')
            if items:
                logger.info(f'Found channel with {len(items)} items, reconstructing RSS structure')
                cleaned_content = '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n'
                cleaned_content += str(channel_element)
                cleaned_content += '\n</rss>'
                return cleaned_content
        
        logger.warning('Could not reconstruct feed, returning sanitized whole soup')
        cleaned_content = str(soup)
        if ('<rss' in cleaned_content or '<feed' in cleaned_content) and not cleaned_content.startswith('<?xml'):
            cleaned_content = '<?xml version="1.0" encoding="UTF-8"?>\n' + cleaned_content
        return cleaned_content
    except Exception as e:
        logger.error(f'Error using BeautifulSoup for cleanup: {str(e)}')
        return content

def basic_xml_cleanup(content):
    """
    Perform basic XML cleanup for common issues that BeautifulSoup might miss.
    This is a simplified version of the previous cleanup methods.
    """
    content = content.lstrip('﻿')
    content = content.lstrip()
    if content and not content.startswith('<?xml') and '<?xml' in content:
        xml_pos = content.find('<?xml')
        if xml_pos > 0:
            content = content[xml_pos:]
    content = re.sub('&(?!(amp;|lt;|gt;|quot;|apos;|#\\d+;|#x[0-9a-fA-F]+;))', '&amp;', content)
    content = re.sub('&amp;amp;', '&amp;', content)
    content = re.sub('\\[/?caption\\]', '', content)
    content = re.sub('(=\"[^\"]*?)&#\\d+;([^\"]*?\")', '\\1&\\2', content)
    rss_start = content.find('<rss')
    if rss_start >= 0:
        rss_end = content.find('>', rss_start)
        if rss_end > 0 and ('\n' in content[rss_start:rss_end] or '\r' in content[rss_start:rss_end]):
            rss_part = content[rss_start:rss_end]
            version_match = re.search('version=\"([^\"]*)\"', rss_part)
            version = version_match.group(1) if version_match else '2.0'
            xmlns_list = re.findall('xmlns:[a-z]+=\"[^\"]+\"', rss_part)
            clean_rss = f"<rss version=\"{version}\" {' '.join(xmlns_list)}>"
            content = content[:rss_start] + clean_rss + content[rss_end+1:]
    cdata_open_count = content.count('<![CDATA[')
    cdata_close_count = content.count(']]>')
    if cdata_open_count > cdata_close_count:
        logger.info(f"Fixing {cdata_open_count - cdata_close_count} unclosed CDATA sections")
        content = content + ']]>' * (cdata_open_count - cdata_close_count)
    return content

def parse_feed_with_fallbacks(content, url, feed_title=None, current_difficulty=2) -> Tuple[Dict[str, Any], Optional[str], Optional[int]]:
    """
    Parse feed content with progressive fallback mechanisms.
    
    Args:
        content: The feed content to parse
        url: The URL of the feed
        feed_title: Optional title of the feed
        current_difficulty: Current scraping difficulty level (0-3)
        
    Returns:
        Tuple of (parsed_feed, error_message, recommended_difficulty_level)
        If parsing succeeds, error_message will be None
        If parsing fails, parsed_feed will be None and error_message will contain the error
        recommended_difficulty_level will be None if no change is needed, otherwise the new level
    """
    logger.info(f'Parsing feed from {url} with fallback mechanisms (difficulty: {current_difficulty})')
    metrics = ScrapingMetrics()
    metrics.start_time = time.time()
    domain = urlparse(url).netloc
    logger.info(f'Processing feed from domain: {domain}')
    
    # Check if content is binary/obfuscated and try to handle it
    if detect_binary_content(content):
        logger.warning('Detected binary or obfuscated content - likely anti-scraping measures')
        metrics.add_error('Binary/obfuscated content detected')
        new_difficulty = min(3, current_difficulty + 1)
        logger.info(f'Attempting fetch with higher difficulty level: {new_difficulty}')
        new_content, success, recommended_difficulty = fetch_with_evasion(url, difficulty_level=new_difficulty, metrics=metrics, feed_title=feed_title)
        if success and new_content:
            logger.info(f'Successfully retrieved content with difficulty level {new_difficulty}')
            content = new_content
            if recommended_difficulty != current_difficulty:
                logger.info(f'Recommending new difficulty level: {recommended_difficulty}')
        else:
            if current_difficulty >= 3 or recommended_difficulty > 3:
                logger.warning('Even maximum evasion failed, attempting direct web scraping')
                scraped_content, scraping_success = web_scrape_as_fallback(url, feed_title)
                if scraping_success and scraped_content:
                    logger.info('Successfully created feed from web scraping')
                    content = scraped_content
                    recommended_difficulty = 3
                else:
                    logger.error('All retrieval methods failed')
                    return (None, 'Failed to retrieve valid feed content - site may be blocking access', 3)
            else:
                return (None, 'Failed to retrieve valid feed content - recommend increasing evasion level', recommended_difficulty)
    
    # Try using BeautifulSoup for cleaning and parsing
    try:
        logger.info('Using BeautifulSoup for feed cleaning')
        bs_cleaned_content = clean_with_beautifulsoup(content)
        bs_parsed_feed = feedparser.parse(bs_cleaned_content)
        if not (hasattr(bs_parsed_feed, 'bozo') and bs_parsed_feed.bozo) and hasattr(bs_parsed_feed, 'entries') and len(bs_parsed_feed.entries) > 0:
            logger.info(f'BeautifulSoup preprocessing successful, found {len(bs_parsed_feed.entries)} entries')
            if 'recommended_difficulty' in locals() and recommended_difficulty != current_difficulty:
                return (bs_parsed_feed, None, recommended_difficulty)
            return (bs_parsed_feed, None, None)
        else:
            logger.warning('BeautifulSoup preprocessing didn\'t produce a valid feed')
            error_message = str(bs_parsed_feed.bozo_exception) if hasattr(bs_parsed_feed, 'bozo_exception') else 'Unknown parsing error'
            logger.warning(f'Error from feedparser: {error_message}')
    except Exception as e:
        logger.error(f'Error during BeautifulSoup processing: {str(e)}')
    
    # Try basic XML cleanup
    logger.info('Trying basic XML cleanup')
    cleaned_content = basic_xml_cleanup(content)
    parsed_feed = feedparser.parse(cleaned_content)
    if (not hasattr(parsed_feed, 'bozo') or not parsed_feed.bozo) and hasattr(parsed_feed, 'entries') and len(parsed_feed.entries) > 0:
        logger.info(f'Basic XML cleanup successful, found {len(parsed_feed.entries)} entries')
        if 'recommended_difficulty' in locals() and recommended_difficulty != current_difficulty:
            return (parsed_feed, None, recommended_difficulty)
        return (parsed_feed, None, None)
    
    # Try with sanitize_html=False
    logger.warning('Basic XML cleanup failed, trying with sanitize_html=False')
    parsed_feed = feedparser.parse(cleaned_content, sanitize_html=False)
    if (not hasattr(parsed_feed, 'bozo') or not parsed_feed.bozo) and hasattr(parsed_feed, 'entries') and len(parsed_feed.entries) > 0:
        logger.info(f'Parsing with sanitize_html=False successful, found {len(parsed_feed.entries)} entries')
        if 'recommended_difficulty' in locals() and recommended_difficulty != current_difficulty:
            return (parsed_feed, None, recommended_difficulty)
        return (parsed_feed, None, None)
    
    # Try manual XML parsing
    logger.warning('Standard parsing options failed, trying manual XML parsing')
    try:
        manual_result = manual_feed_parsing(cleaned_content)
        if manual_result and 'entries' in manual_result and manual_result['entries']:
            logger.info(f"Manual parsing successful, found {len(manual_result['entries'])} entries")
            if 'recommended_difficulty' in locals() and recommended_difficulty != current_difficulty:
                return (manual_result, None, recommended_difficulty)
            return (manual_result, None, None)
    except Exception as e:
        logger.warning(f'Manual XML parsing failed: {str(e)}')
    
    # Try regex-based parsing
    logger.warning('Manual XML parsing failed, trying regex-based parsing')
    try:
        regex_result = regex_feed_parsing(content)
        if regex_result and 'entries' in regex_result and regex_result['entries']:
            logger.info(f"Regex parsing successful, found {len(regex_result['entries'])} entries")
            if 'recommended_difficulty' in locals() and recommended_difficulty != current_difficulty:
                return (regex_result, None, recommended_difficulty)
            return (regex_result, None, None)
    except Exception as e:
        logger.warning(f'Regex-based parsing failed: {str(e)}')
    
    # Try web scraping as last resort
    scraping_success = False
    if ('scraped_content' not in locals() or not scraping_success) and ('thesun.co.uk' in url or 'metro.co.uk' in url or detect_binary_content(content)):
        logger.warning('All standard parsing methods failed, attempting web scraping as last resort')
        scraped_content, scraping_success = web_scrape_as_fallback(url, feed_title)
        if scraping_success and scraped_content:
            logger.info('Successfully created feed from web scraping')
            scraped_feed = feedparser.parse(scraped_content)
            if (not hasattr(scraped_feed, 'bozo') or not scraped_feed.bozo) and hasattr(scraped_feed, 'entries') and len(scraped_feed.entries) > 0:
                logger.info(f'Web scraping fallback successful, found {len(scraped_feed.entries)} entries')
                return (scraped_feed, None, 3)
    
    # Try brute-force extraction as final resort
    logger.warning('All parsing methods failed. Attempting brute-force extraction of feed-like content')
    feed_indicators = ['<rss', '<feed', '<channel', '<item>', '<entry>']
    is_feed_like = any(indicator in content.lower() for indicator in feed_indicators)
    if is_feed_like:
        titles = re.findall('<title[^>]*>(.*?)</title>', content, re.DOTALL + re.IGNORECASE)
        links = re.findall('<link[^>]*?(?:href=\"([^\"]+)\"[^>]*?|>(.*?)</link>)', content, re.DOTALL + re.IGNORECASE)
        processed_links = []
        for link in links:
            if link[0]:
                processed_links.append(link[0])
            elif link[1]:
                processed_links.append(link[1])
        
        if titles or processed_links:
            title = feed_title or (titles[0].strip() if titles else domain)
            feed = {'feed': {'title': title}, 'entries': []}
            if not titles and not processed_links:
                feed['entries'].append({'title': f'Content from {domain}', 'link': url})
            
            max_entries = max(len(titles), len(processed_links))
            for i in range(max_entries):
                entry = {}
                if i < len(titles):
                    title_text = titles[i].strip()
                    title_text = re.sub('<!\\[CDATA\\[(.*?)\\]\\]>', '\\1', title_text)
                    entry['title'] = title_text
                else:
                    entry['title'] = f'Entry {i + 1}'
                
                if i < len(processed_links):
                    entry['link'] = processed_links[i].strip()
                else:
                    entry['link'] = url
                
                if entry:
                    feed['entries'].append(entry)
            
            logger.info(f"Created fallback feed structure with {len(feed['entries'])} entries")
            if 'recommended_difficulty' in locals() and recommended_difficulty != current_difficulty:
                return (feed, None, recommended_difficulty)
            return (feed, None, None)
    
    # Everything failed
    logger.error('All parsing methods failed')
    error_message = str(parsed_feed.bozo_exception) if hasattr(parsed_feed, 'bozo_exception') else 'Unknown parsing error'
    if current_difficulty < 3:
        logger.info(f'Recommending increased scraping difficulty from {current_difficulty} to {current_difficulty + 1}')
        return (None, f'Failed to parse feed: {error_message}', current_difficulty + 1)
    return (None, f'Failed to parse feed: {error_message}', None)

def manual_feed_parsing(content):
    """Manually extract feed entries when feedparser fails."""
    logger.info('Attempting manual feed parsing')
    try:
        root = ET.fromstring(content)
        if root.tag == 'rss' or root.find('./channel') is not None:
            logger.info('Detected RSS format, manually extracting entries')
            channel = root.find('./channel') if root.tag == 'rss' else root
            items = channel.findall('./item') if channel is not None else []
            feed = {'entries': []}
            for item in items:
                entry = {}
                for field in ['title', 'link', 'description', 'pubDate']:
                    field_elem = item.find(f'./{field}')
                    if field_elem is not None and field_elem.text:
                        entry[field] = field_elem.text
                if entry:
                    feed['entries'].append(entry)
            if feed['entries']:
                logger.info(f"Manually extracted {len(feed['entries'])} entries from RSS feed")
                return feed
        elif root.tag.endswith('feed'):
            logger.info('Detected Atom format, manually extracting entries')
            entries = root.findall('./entry')
            feed = {'entries': []}
            for entry_elem in entries:
                entry = {}
                title_elem = entry_elem.find('./title')
                if title_elem is not None and title_elem.text:
                    entry['title'] = title_elem.text
                link_elem = entry_elem.find('./link[@rel=\'alternate\']')
                if link_elem is not None and 'href' in link_elem.attrib:
                    entry['link'] = link_elem.attrib['href']
                content_elem = entry_elem.find('./content')
                if content_elem is not None and content_elem.text:
                    entry['description'] = content_elem.text
                if entry:
                    feed['entries'].append(entry)
            if feed['entries']:
                logger.info(f"Manually extracted {len(feed['entries'])} entries from Atom feed")
                return feed
    except Exception as e:
        logger.error(f'Error in manual feed parsing: {str(e)}')
    logger.error('Manual feed parsing failed')
    return None

def regex_feed_parsing(content):
    """Use regex to extract feed entries when XML parsing completely fails."""
    logger.info('Attempting regex-based feed parsing')
    try:
        if '<item>' in content and ('<title>' in content or '<link>' in content):
            logger.info('Found item tags, attempting regex-based extraction')
            items = re.findall('<item[^>]*>(.*?)</item>', content, re.DOTALL + re.IGNORECASE)
            if not items:
                logger.info('Standard item extraction failed, trying more permissive patterns')
                items = re.findall('<item[^>]*>(.+?)(?=<item[^>]*>|</channel>|$)', content, re.DOTALL + re.IGNORECASE)
            if not items and '<item' in content:
                logger.info('Permissive item extraction failed, trying positional extraction')
                start_idx = 0
                items = []
                while True:
                    item_start = content.find('<item', start_idx)
                    if item_start == -1:
                        break
                    item_end = content.find('</item>', item_start)
                    if item_end == -1:
                        next_item = content.find('<item', item_start + 5)
                        if next_item == -1:
                            item_end = len(content)
                        else:
                            item_end = next_item
                    else:
                        item_end = item_end + 7
                    items.append(content[item_start:item_end])
                    start_idx = item_end
            
            if items:
                feed = {'entries': []}
                for item in items:
                    entry = {}
                    title_match = re.search('<title[^>]*>(.*?)</title>', item, re.DOTALL + re.IGNORECASE)
                    if title_match:
                        entry['title'] = title_match.group(1).strip()
                    
                    link_match = re.search('<link[^>]*>(.*?)</link>', item, re.DOTALL + re.IGNORECASE)
                    if link_match:
                        entry['link'] = link_match.group(1).strip()
                    else:
                        link_match = re.search('<link[^>]*href=\"([^\"]+)\"', item, re.DOTALL + re.IGNORECASE)
                        if link_match:
                            entry['link'] = link_match.group(1).strip()
                    
                    desc_match = re.search('<description[^>]*>(.*?)</description>', item, re.DOTALL + re.IGNORECASE)
                    if desc_match:
                        entry['description'] = desc_match.group(1).strip()
                    
                    if 'title' in entry or 'link' in entry:
                        feed['entries'].append(entry)
                
                if feed['entries']:
                    logger.info(f"Regex-based extraction successful, found {len(feed['entries'])} entries")
                    return feed
    except Exception as e:
        logger.error(f'Error in regex-based extraction: {str(e)}')
    
    try:
        logger.info('Attempting last-resort extraction of any title/link pairs')
        titles = re.findall('<title[^>]*>(.*?)</title>', content, re.DOTALL + re.IGNORECASE)
        links = re.findall('<link[^>]*>(.*?)</link>', content, re.DOTALL + re.IGNORECASE)
        if titles or links:
            feed = {'entries': []}
            max_entries = max(len(titles), len(links))
            for i in range(max_entries):
                entry = {}
                if i < len(titles):
                    entry['title'] = titles[i].strip()
                else:
                    entry['title'] = f'Entry {i + 1}'
                if i < len(links):
                    entry['link'] = links[i].strip()
                if entry:
                    feed['entries'].append(entry)
            if feed['entries']:
                logger.info(f"Last-resort extraction successful, found {len(feed['entries'])} entries")
                return feed
    except Exception as e:
        logger.error(f'Error in last-resort extraction: {str(e)}')
    
    return None