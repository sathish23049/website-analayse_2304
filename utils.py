"""
Utility functions for comprehensive website analysis and company profiling
"""
import re
import json
from typing import Dict, List, Tuple
from bs4 import BeautifulSoup
from urllib.parse import urlparse

# Technology detection patterns
TECH_PATTERNS = {
    'frontend': {
        'React': [r'react', r'_react', r'React\.', r'ReactDOM'],
        'Angular': [r'angular', r'ng-', r'@angular'],
        'Vue': [r'vue\.js', r'Vue\.', r'__vue__'],
        'jQuery': [r'jquery', r'\$\('],
        'Bootstrap': [r'bootstrap', r'btn-'],
        'Tailwind': [r'tailwind', r'tw-'],
    },
    'backend': {
        'Node.js': [r'node', r'express', r'npm'],
        'Python': [r'django', r'flask', r'python'],
        'PHP': [r'php', r'\.php'],
        'Java': [r'java', r'spring', r'\.jsp'],
        '.NET': [r'\.net', r'aspx', r'asp\.net'],
        'Ruby': [r'ruby', r'rails'],
    },
    'cloud': {
        'AWS': [r'amazonaws', r'aws', r'cloudfront'],
        'Azure': [r'azure', r'microsoft\.com'],
        'Google Cloud': [r'googleapis', r'gcp', r'google cloud'],
        'Cloudflare': [r'cloudflare', r'cf-'],
        'Vercel': [r'vercel'],
        'Netlify': [r'netlify'],
    },
    'cms': {
        'WordPress': [r'wp-content', r'wordpress', r'wp-includes'],
        'Drupal': [r'drupal', r'sites/default'],
        'Joomla': [r'joomla', r'com_content'],
        'Shopify': [r'shopify', r'myshopify'],
        'Wix': [r'wix\.com', r'wixstatic'],
        'Squarespace': [r'squarespace'],
    },
    'security': {
        'SSL/HTTPS': [r'https://'],
        'Cloudflare WAF': [r'cloudflare'],
        'reCAPTCHA': [r'recaptcha', r'google\.com/recaptcha'],
        'Content Security Policy': [r'content-security-policy'],
    }
}

CMS_INDICATORS = {
    'WordPress': ['wp-content', 'wp-includes', 'wp-json'],
    'Drupal': ['drupal', 'sites/all', 'sites/default'],
    'Joomla': ['joomla', 'com_content', 'option=com_'],
    'Shopify': ['shopify', 'myshopify', 'cdn.shopify'],
    'Wix': ['wix.com', 'wixstatic'],
    'Squarespace': ['squarespace', 'sqsp.com'],
    'Magento': ['magento', 'mage/cookies'],
    'PrestaShop': ['prestashop'],
}

def detect_technologies(html_content: str, url: str, headers: dict = None) -> Dict[str, List[str]]:
    """
    Detect technologies used in the website
    
    Args:
        html_content: HTML content of the website
        url: Website URL
        headers: HTTP response headers
    
    Returns:
        Dictionary with detected technologies by category
    """
    detected = {
        'frontend': [],
        'backend': [],
        'cloud': [],
        'cms': [],
        'security': [],
        'other': []
    }
    
    # Convert to lowercase for case-insensitive matching
    content_lower = html_content.lower()
    
    # Check URL for HTTPS
    if url.startswith('https://'):
        detected['security'].append('SSL/HTTPS')
    
    # Detect technologies using patterns
    for category, techs in TECH_PATTERNS.items():
        for tech_name, patterns in techs.items():
            for pattern in patterns:
                if re.search(pattern, content_lower, re.IGNORECASE):
                    if tech_name not in detected[category]:
                        detected[category].append(tech_name)
                    break
    
    # Check headers for additional info
    if headers:
        server = headers.get('Server', headers.get('server', ''))
        if server:
            if 'nginx' in server.lower():
                detected['backend'].append('Nginx')
            elif 'apache' in server.lower():
                detected['backend'].append('Apache')
            elif 'cloudflare' in server.lower():
                detected['cloud'].append('Cloudflare')
        
        # Check for security headers
        security_headers = [
            'Strict-Transport-Security',
            'Content-Security-Policy',
            'X-Frame-Options',
            'X-Content-Type-Options'
        ]
        for header in security_headers:
            if header in headers or header.lower() in headers:
                detected['security'].append(header)
    
    # Remove duplicates
    for category in detected:
        detected[category] = list(set(detected[category]))
    
    return detected

def detect_cms(html_content: str, headers: dict = None) -> Tuple[str, float]:
    """
    Detect Content Management System
    
    Returns:
        Tuple of (CMS name, confidence score 0-1)
    """
    content_lower = html_content.lower()
    scores = {}
    
    for cms_name, indicators in CMS_INDICATORS.items():
        score = 0
        for indicator in indicators:
            if indicator.lower() in content_lower:
                score += 1
        if score > 0:
            scores[cms_name] = score / len(indicators)
    
    if scores:
        best_cms = max(scores, key=scores.get)
        return best_cms, scores[best_cms]
    
    return "Unknown", 0.0

def detect_hosting(headers: dict, html_content: str = "") -> str:
    """
    Detect hosting provider from headers and content
    """
    if not headers:
        return "Unknown"
    
    # Check common hosting indicators
    server = headers.get('Server', headers.get('server', '')).lower()
    via = headers.get('Via', headers.get('via', '')).lower()
    x_powered_by = headers.get('X-Powered-By', headers.get('x-powered-by', '')).lower()
    
    hosting_indicators = {
        'AWS': ['amazonaws', 'cloudfront', 'aws'],
        'Azure': ['azure', 'microsoft'],
        'Google Cloud': ['google', 'gcp'],
        'Cloudflare': ['cloudflare'],
        'Vercel': ['vercel'],
        'Netlify': ['netlify'],
        'DigitalOcean': ['digitalocean'],
        'Heroku': ['heroku'],
        'GoDaddy': ['godaddy'],
    }
    
    all_headers = f"{server} {via} {x_powered_by}".lower()
    
    for provider, indicators in hosting_indicators.items():
        for indicator in indicators:
            if indicator in all_headers:
                return provider
    
    return "Unknown"

def analyze_security(url: str, headers: dict, html_content: str) -> Dict[str, any]:
    """
    Perform security analysis
    
    Returns:
        Dictionary with security assessment
    """
    security_analysis = {
        'https_enabled': url.startswith('https://'),
        'security_headers': [],
        'missing_headers': [],
        'score': 0,
        'issues': [],
        'recommendations': []
    }
    
    # Check important security headers
    important_headers = {
        'Strict-Transport-Security': 'HSTS not enabled - vulnerable to downgrade attacks',
        'Content-Security-Policy': 'CSP not configured - vulnerable to XSS attacks',
        'X-Frame-Options': 'Clickjacking protection missing',
        'X-Content-Type-Options': 'MIME-sniffing protection missing',
        'X-XSS-Protection': 'XSS protection header missing',
    }
    
    for header, issue in important_headers.items():
        if header in headers or header.lower() in headers:
            security_analysis['security_headers'].append(header)
            security_analysis['score'] += 2
        else:
            security_analysis['missing_headers'].append(header)
            security_analysis['issues'].append(issue)
    
    # Check HTTPS
    if security_analysis['https_enabled']:
        security_analysis['score'] += 2
    else:
        security_analysis['issues'].append('Website not using HTTPS - data transmitted insecurely')
        security_analysis['recommendations'].append('Implement SSL/TLS certificate immediately')
    
    # Normalize score to 0-10
    security_analysis['score'] = min(10, security_analysis['score'])
    
    # Add recommendations
    if security_analysis['missing_headers']:
        security_analysis['recommendations'].append('Implement missing security headers')
    if 'Cloudflare' not in str(headers):
        security_analysis['recommendations'].append('Consider using Cloudflare WAF for DDoS protection')
    
    return security_analysis

def calculate_performance_score(html_content: str) -> Tuple[int, List[str]]:
    """
    Calculate basic performance score based on HTML analysis
    
    Returns:
        Tuple of (score 0-10, list of issues)
    """
    score = 10
    issues = []
    
    # Check HTML size
    html_size_kb = len(html_content) / 1024
    if html_size_kb > 500:
        score -= 2
        issues.append(f'Large HTML size ({html_size_kb:.1f}KB) - consider code splitting')
    
    # Count external resources
    soup = BeautifulSoup(html_content, 'html.parser')
    
    scripts = soup.find_all('script', src=True)
    if len(scripts) > 20:
        score -= 1
        issues.append(f'Too many external scripts ({len(scripts)}) - consider bundling')
    
    stylesheets = soup.find_all('link', rel='stylesheet')
    if len(stylesheets) > 10:
        score -= 1
        issues.append(f'Too many stylesheets ({len(stylesheets)}) - consider combining')
    
    images = soup.find_all('img')
    if len(images) > 50:
        score -= 1
        issues.append(f'Many images ({len(images)}) - ensure optimization and lazy loading')
    
    # Check for modern optimization techniques
    if 'async' not in html_content.lower() and 'defer' not in html_content.lower():
        score -= 1
        issues.append('No async/defer attributes found - scripts may block rendering')
    
    return max(0, score), issues

def extract_company_info(html_content: str, url: str) -> Dict[str, str]:
    """
    Extract company information from website
    """
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Try to get company name from title or meta
    company_name = "Unknown"
    title = soup.find('title')
    if title:
        company_name = title.get_text().split('|')[0].split('-')[0].strip()
    
    # Get domain as fallback
    domain = urlparse(url).netloc.replace('www.', '')
    
    # Try to get description
    description = ""
    meta_desc = soup.find('meta', attrs={'name': 'description'}) or soup.find('meta', attrs={'property': 'og:description'})
    if meta_desc:
        description = meta_desc.get('content', '')
    
    return {
        'company_name': company_name or domain,
        'domain': domain,
        'description': description[:200] if description else "No description available"
    }

def format_json_output(website: str, analysis_data: Dict) -> Dict:
    """
    Format analysis data into required JSON structure
    """
    return {
        "company_name": analysis_data.get('company_name', 'Unknown'),
        "company_url": website,
        "technologies_found": analysis_data.get('technologies_found', []),
        "technologies_missing_or_outdated": analysis_data.get('technologies_missing', []),
        "security_analysis": analysis_data.get('security_summary', ''),
        "pros": analysis_data.get('pros', []),
        "cons": analysis_data.get('cons', []),
        "suggestions": analysis_data.get('suggestions', []),
        "mitigation_plan": analysis_data.get('mitigation_plan', ''),
        "overall_score": analysis_data.get('overall_score', '0/10'),
        "contact_email_found": analysis_data.get('contact_email', ''),
        "auto_email_status": analysis_data.get('email_status', 'Not sent'),
        "manual_email_text": analysis_data.get('email_draft', '')
    }

def extract_pros_cons(analysis_text: str) -> Tuple[List[str], List[str]]:
    """
    Extract pros and cons from LLM analysis text
    """
    pros = []
    cons = []
    
    # Try to find pros/cons sections
    pros_match = re.search(r'(?:Pros|Strengths|Advantages):?\s*\n(.*?)(?:\n\n|Cons|Weaknesses|$)', analysis_text, re.DOTALL | re.IGNORECASE)
    cons_match = re.search(r'(?:Cons|Weaknesses|Disadvantages):?\s*\n(.*?)(?:\n\n|$)', analysis_text, re.DOTALL | re.IGNORECASE)
    
    if pros_match:
        pros_text = pros_match.group(1)
        pros = [p.strip('- ').strip() for p in pros_text.split('\n') if p.strip() and p.strip().startswith('-')]
    
    if cons_match:
        cons_text = cons_match.group(1)
        cons = [c.strip('- ').strip() for c in cons_text.split('\n') if c.strip() and c.strip().startswith('-')]
    
    return pros, cons
