import re

def clean_text(text):
    if not text: return ""
    # Remove non-ascii but keep basic punctuation
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def extract_email(text):
    # Robust email regex
    match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
    return match.group(0) if match else None

def extract_phone(text):
    """
    Highly Improved Phone Extraction:
    Uses a 'Broad Capture & Verify' strategy.
    It catches sequences like:
    +1 234 567-890
    (123) 456 7890
    +91 98765 43210
    011-1234-5678
    """
    
    # 1. Broad Regex: Look for a sequence starting with +, (, or digit
    # followed by 8 to 20 chars of digits, spaces, dots, dashes, or parens.
    # We use non-capturing groups (?:...) to prevent findall from splitting results.
    pattern = r'(?:\+?(\d{1,3}))?[-. (]*(\d{3})[-. )]*(\d{3})[-. ]*(\d{4})(?: *x(\d+))?'
    
    # Alternative "Scanner" pattern: matches long chains of phone-like chars
    # Matches: +1 234 567-890, 123-456-7890, (123) 456-7890
    broad_pattern = r'\+?[\d\(\)][\d\s\-\.\(\)]{8,}\d'
    
    candidates = []
    
    # Scan text for anything looking like a phone number
    for match in re.finditer(broad_pattern, text):
        candidate = match.group(0).strip()
        
        # CLEANUP: Remove symbols to count actual digits
        digits_only = re.sub(r'\D', '', candidate)
        
        # VALIDATION LOGIC:
        # 1. Length must be 10-15 digits (Global standard)
        # 2. Shouldn't look like a date (e.g., 20230101)
        if 10 <= len(digits_only) <= 15:
            # Filter out common false positives like dates (YYYY-MM-DD)
            # If it starts with 19xx or 20xx and looks like a date, skip it
            if len(digits_only) == 8 and (digits_only.startswith('19') or digits_only.startswith('20')):
                continue
            
            candidates.append(candidate)

    # Return the first valid candidate found (usually at the top of resume)
    return candidates[0] if candidates else None


