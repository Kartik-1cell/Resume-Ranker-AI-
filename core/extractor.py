import re
import spacy
import random
import requests 

# Load the NLP model
try:
    nlp = spacy.load("en_core_web_sm")
except:
    import subprocess
    subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
    nlp = spacy.load("en_core_web_sm")

SECTIONS = {
    "education": ["education", "academic", "qualification", "degree", "university", "college"],
    "experience": ["experience", "work history", "internship", "employment", "professional experience", "work experience", "career history"],
    "skills": ["skills", "technologies", "competencies", "technical skills", "tech stack", "languages", "frameworks", "core competencies"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "capstone", "technical projects"],
    "achievements": ["achievements", "awards", "certifications", "honors", "accomplishments"]
}

SKILL_DB = {
    "python", "java", "c++", "cpp", "c", "c#", ".net", "sql", "mysql", "postgresql", "mongodb", "nosql",
    "html", "css", "javascript", "typescript", "react", "reactjs", "node", "nodejs", "flask", "django", "fastapi", 
    "php", "laravel", "ruby", "rails", "go", "golang", "rust",
    "machine learning", "ai", "artificial intelligence", "deep learning", "nlp", "computer vision",
    "opencv", "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy", "matplotlib", "seaborn",
    "hadoop", "spark", "kafka", "hive", "aws", "azure", "gcp", "docker", "kubernetes", "jenkins", "devops", 
    "git", "github", "gitlab", "linux", "unix", "ubuntu", "shell scripting", "bash",
    "excel", "power bi", "tableau", "looker", "salesforce", "sap",
    "communication", "teamwork", "leadership", "problem solving", "time management", "critical thinking",
    "agile", "scrum", "jira", "figma", "photoshop", "illustrator", "ui/ux"
}

FORBIDDEN_NAMES = {
    "resume", "curriculum", "vitae", "cv", "bio", "profile", "summary", "data", "name", "candidate", 
    "contact", "mobile", "email", "address", "phone", "career", "objective", "work", "experience", 
    "education", "skills", "projects", "references", "declaration", "system", "page", "login", 
    "developed", "application", "web", "website", "android", "ios", "student", "developer", "engineer"
}

INTERVIEW_QUESTIONS = {
    "python": [
        "What is the difference between a list and a tuple?",
        "Explain the difference between 'is' and '==' in Python.",
        "How does memory management work in Python?",
        "What are decorators and how do you use them?"
    ],
    "java": [
        "What is the difference between JDK, JRE, and JVM?",
        "Explain the concept of OOPs.",
        "What is the difference between an interface and an abstract class?",
        "How does Garbage Collection work in Java?"
    ],
    "sql": [
        "What is the difference between INNER JOIN and LEFT JOIN?",
        "Explain the difference between DELETE and TRUNCATE.",
        "What is normalization?",
        "Write a query to find the second highest salary."
    ],
    "machine learning": [
        "What is the difference between supervised and unsupervised learning?",
        "Explain the bias-variance tradeoff.",
        "What is overfitting and how can you prevent it?",
        "Explain the concept of a Confusion Matrix."
    ],
    "aws": [
        "What is the difference between S3 and EBS?",
        "Explain the concept of IAM roles.",
        "What is auto-scaling?",
        "Difference between EC2 and Lambda."
    ],
    "react": [
        "What is the Virtual DOM?",
        "Explain the difference between State and Props.",
        "What are React Hooks?",
        "Explain the lifecycle of a React component."
    ],
    "general": [
        "Tell me about a challenging project you worked on.",
        "Where do you see yourself in 5 years?",
        "What are your strengths and weaknesses?"
    ]
}

def get_github_stats(text):
    try:
        match = re.search(r'github\.com/([a-zA-Z0-9-]+)', text.lower())
        if not match: return None
        username = match.group(1)
        api_url = f"https://api.github.com/users/{username}"
        response = requests.get(api_url, timeout=3)
        if response.status_code == 200:
            data = response.json()
            return {
                'username': username,
                'repos': data.get('public_repos', 0),
                'followers': data.get('followers', 0),
                'url': data.get('html_url', f"https://github.com/{username}")
            }
    except: return None
    return None

def get_linkedin_data(text):
    """
    DEEP SEARCH LinkedIn Extractor.
    Designed to handle PDF parsing errors where URLs are split across lines 
    or contain hidden whitespace.
    """
    try:
        # Step 1: Normalize text specifically for LinkedIn context
        # We remove newlines that might break a URL
        clean_text = text.replace('\n', '').replace('\r', '')
        
        # Step 2: Aggressive Regex to find the start of a profile
        # Matches: linkedin.com/in/ followed by a long string of valid ID characters
        # It greedily grabs up to 100 characters to ensure we don't cut off long IDs
        pattern = r'(?:https?://)?(?:www\.)?linkedin\.com/(?:in|pub|profile)/([a-zA-Z0-9\-\%\.\/]+)'
        
        matches = re.findall(pattern, clean_text, re.IGNORECASE)
        
        best_username = None
        longest_len = 0
        
        for username in matches:
            # Clean up trailing garbage often captured by greedy regex
            # e.g., "vikas-verma-123/edit" -> "vikas-verma-123"
            username = username.split('?')[0].strip('/')
            
            # Heuristic: Valid profiles are rarely just "linkedin" or "profile"
            if len(username) > 3 and "linkedin" not in username.lower():
                if len(username) > longest_len:
                    best_username = username
                    longest_len = len(username)
        
        if best_username:
            full_url = f"https://www.linkedin.com/in/{best_username}"
            return {
                'username': best_username,
                'url': full_url,
                'exists': True
            }
            
    except Exception as e:
        print(f"LinkedIn Extraction Error: {e}")
        return None
    return None

def extract_name(text):
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if not lines: return "Unknown Candidate"
    first_line = lines[0]
    clean_first = re.sub(r'[^a-zA-Z\s]', '', first_line).strip()
    words = clean_first.split()
    is_forbidden = any(w.lower() in FORBIDDEN_NAMES for w in words)
    if 2 <= len(words) <= 4 and clean_first.istitle() and not is_forbidden:
        return clean_first
    header_text = " ".join(lines[:10])
    doc = nlp(header_text)
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            clean_name = ent.text.strip().title()
            if (2 <= len(clean_name.split()) <= 4 and clean_name.lower() not in FORBIDDEN_NAMES and not any(char.isdigit() for char in clean_name)):
                return clean_name
    return "Unknown Candidate"

def extract_sections(text):
    text_lower = text.lower()
    indices = {}
    for sec, kws in SECTIONS.items():
        for kw in kws:
            patterns = [f"{kw}\n", f"{kw}:", f"{kw} "]
            idx = -1
            for p in patterns:
                idx = text_lower.find(p)
                if idx != -1: break
            if idx == -1: idx = text_lower.find(kw)
            if idx != -1:
                if sec not in indices or idx < indices[sec]: 
                    indices[sec] = idx
    sorted_idx = sorted(indices.items(), key=lambda x: x[1])
    data = {}
    for i in range(len(sorted_idx)):
        name, start = sorted_idx[i]
        end = sorted_idx[i+1][1] if i+1 < len(sorted_idx) else len(text)
        data[name] = text[start:end].strip()
    return data

def extract_skills(text):
    text_lower = text.lower()
    found_skills = set()
    for skill in SKILL_DB:
        if skill in ["c++", "c#", ".net"]:
            pattern = r'(?:^|[\s,.\(\)/])' + re.escape(skill) + r'(?:$|[\s,.\(\)/])'
            if re.search(pattern, text_lower):
                found_skills.add(skill)
        else:
            if re.search(r'\b' + re.escape(skill) + r'\b', text_lower):
                found_skills.add(skill)
    return list(found_skills)

def extract_cgpa(text):
    patterns = [r'cgpa\s*[:=]?\s*(\d\.\d{1,2})', r'sgpa\s*[:=]?\s*(\d\.\d{1,2})', r'\b(\d\.\d{1,2})\s?/\s?10']
    for p in patterns:
        match = re.search(p, text.lower())
        if match:
            try:
                val = float(match.group(1))
                if val <= 10.0: return val
            except: continue
    return 0.0

def extract_smart_details(section_text):
    entries = []
    if not section_text: return entries
    lines = [line.strip() for line in section_text.split('\n') if len(line.strip()) > 3]
    link_pattern = r'(?:https?://)?(?:www\.)?github\.com/[\w-]+/?|https?://[\w\.-]+\.\w+'
    desc_indicators = ["developed", "created", "used", "utilized", "implemented", "designed", "responsible", "working", "technologies", "tech stack", "built", "analyzed", "managed", "collaborated", "performed", "lead", "led", "using"]

    for i, line in enumerate(lines):
        clean_lower = line.lower().strip(" -*•➢>")
        words = clean_lower.split()
        if not words: continue
        first_word = words[0]

        if first_word in desc_indicators: continue
        if re.search(r'\d{4}|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b', clean_lower):
            alpha_count = sum(c.isalpha() for c in clean_lower)
            if alpha_count < 5: continue

        link_match = re.search(link_pattern, line)
        link = link_match.group(0) if link_match else None
        title = None
        
        if link:
            potential_title = line.replace(link, "").strip(" -|:(),")
            if len(potential_title) < 3 and i > 0:
                prev_line = lines[i-1].strip(" -*•➢>")
                prev_first = prev_line.lower().split()[0] if prev_line else ""
                if len(prev_line.split()) < 10 and prev_first not in desc_indicators:
                    title = prev_line
                    entries = [e for e in entries if e['title'] != title]
            elif len(potential_title) > 3:
                title = potential_title
        else:
            clean_line = line.strip(" -*•➢>")
            word_count = len(clean_line.split())
            if 1 <= word_count < 10:
                stop_phrases = ["project", "projects", "academic", "personal", "key projects"]
                if clean_lower not in stop_phrases:
                    title = clean_line
                    link = "No link provided"

        if title:
            title = re.sub(r'\s{2,}', ' ', title).strip()
            if len(title) > 2 and not any(e['title'] == title for e in entries):
                entries.append({'title': title, 'link': link})
    return entries

def generate_questions(skills):
    questions = []
    for skill in skills:
        skill_lower = skill.lower()
        for key in INTERVIEW_QUESTIONS:
            if key in skill_lower and key != "general":
                questions.extend(INTERVIEW_QUESTIONS[key])
    selected = list(set(questions))
    random.shuffle(selected)
    final_questions = selected[:3]
    if len(final_questions) < 3:
        general = INTERVIEW_QUESTIONS["general"]
        random.shuffle(general)
        final_questions.extend(general[:3 - len(final_questions)])
    return final_questions

def extract_all_details(text, filename=""):
    sections = extract_sections(text)
    
    project_details = extract_smart_details(sections.get('projects', ''))
    internship_details = extract_smart_details(sections.get('experience', ''))
    
    p_count = max(len(project_details), text.lower().count('project'), text.lower().count('hackathon'))
    i_count = max(len(internship_details), text.lower().count('intern'), text.lower().count('trainee'))

    detected_name = extract_name(text)
    detected_skills = extract_skills(text)
    
    github_stats = get_github_stats(text)
    linkedin_data = get_linkedin_data(text)

    return {
        'name': detected_name,
        'full_text': text,
        'sections': sections,
        'skills': detected_skills,
        'cgpa': extract_cgpa(sections.get('education', text)),
        'internship_count': i_count,
        'project_count': p_count,
        'achievement_count': text.lower().count('award') + text.lower().count('certificate'),
        'project_list': project_details,
        'internship_list': internship_details,
        'interview_questions': generate_questions(detected_skills),
        'github_stats': github_stats,
        'linkedin_data': linkedin_data
    }























# import re
# import spacy
# import random
# import requests  # <--- NEW: For GitHub API

# # Load the NLP model
# try:
#     nlp = spacy.load("en_core_web_sm")
# except:
#     import subprocess
#     subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
#     nlp = spacy.load("en_core_web_sm")

# SECTIONS = {
#     "education": ["education", "academic", "qualification", "degree", "university", "college"],
#     "experience": ["experience", "work history", "internship", "employment", "professional experience", "work experience", "career history"],
#     "skills": ["skills", "technologies", "competencies", "technical skills", "tech stack", "languages", "frameworks", "core competencies"],
#     "projects": ["projects", "personal projects", "academic projects", "key projects", "capstone", "technical projects"],
#     "achievements": ["achievements", "awards", "certifications", "honors", "accomplishments"]
# }

# SKILL_DB = {
#     "python", "java", "c++", "cpp", "c", "c#", ".net", "sql", "mysql", "postgresql", "mongodb", "nosql",
#     "html", "css", "javascript", "typescript", "react", "reactjs", "node", "nodejs", "flask", "django", "fastapi", 
#     "php", "laravel", "ruby", "rails", "go", "golang", "rust",
#     "machine learning", "ai", "artificial intelligence", "deep learning", "nlp", "computer vision",
#     "opencv", "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy", "matplotlib", "seaborn",
#     "hadoop", "spark", "kafka", "hive", "aws", "azure", "gcp", "docker", "kubernetes", "jenkins", "devops", 
#     "git", "github", "gitlab", "linux", "unix", "ubuntu", "shell scripting", "bash",
#     "excel", "power bi", "tableau", "looker", "salesforce", "sap",
#     "communication", "teamwork", "leadership", "problem solving", "time management", "critical thinking",
#     "agile", "scrum", "jira", "figma", "photoshop", "illustrator", "ui/ux"
# }

# FORBIDDEN_NAMES = {
#     "resume", "curriculum", "vitae", "cv", "bio", "profile", "summary", "data", "name", "candidate", 
#     "contact", "mobile", "email", "address", "phone", "career", "objective", "work", "experience", 
#     "education", "skills", "projects", "references", "declaration", "system", "page", "login", 
#     "developed", "application", "web", "website", "android", "ios", "student", "developer", "engineer"
# }

# # Question Database for Interview Gen
# INTERVIEW_QUESTIONS = {
#     "python": [
#         "What is the difference between a list and a tuple?",
#         "Explain the difference between 'is' and '==' in Python.",
#         "How does memory management work in Python?",
#         "What are decorators and how do you use them?"
#     ],
#     "java": [
#         "What is the difference between JDK, JRE, and JVM?",
#         "Explain the concept of OOPs.",
#         "What is the difference between an interface and an abstract class?",
#         "How does Garbage Collection work in Java?"
#     ],
#     "sql": [
#         "What is the difference between INNER JOIN and LEFT JOIN?",
#         "Explain the difference between DELETE and TRUNCATE.",
#         "What is normalization?",
#         "Write a query to find the second highest salary."
#     ],
#     "machine learning": [
#         "What is the difference between supervised and unsupervised learning?",
#         "Explain the bias-variance tradeoff.",
#         "What is overfitting and how can you prevent it?",
#         "Explain the concept of a Confusion Matrix."
#     ],
#     "aws": [
#         "What is the difference between S3 and EBS?",
#         "Explain the concept of IAM roles.",
#         "What is auto-scaling?",
#         "Difference between EC2 and Lambda."
#     ],
#     "react": [
#         "What is the Virtual DOM?",
#         "Explain the difference between State and Props.",
#         "What are React Hooks?",
#         "Explain the lifecycle of a React component."
#     ],
#     "general": [
#         "Tell me about a challenging project you worked on.",
#         "Where do you see yourself in 5 years?",
#         "What are your strengths and weaknesses?"
#     ]
# }

# # --- NEW: GitHub API Stats Fetcher ---
# def get_github_stats(text):
#     """
#     Finds a GitHub link and fetches real stats using the public API.
#     Returns: {'repos': 12, 'followers': 5} or None
#     """
#     try:
#         # Regex to find github username from link
#         match = re.search(r'github\.com/([a-zA-Z0-9-]+)', text.lower())
#         if not match:
#             return None
            
#         username = match.group(1)
#         api_url = f"https://api.github.com/users/{username}"
        
#         # Call GitHub API (Timeout to prevent hanging)
#         response = requests.get(api_url, timeout=3)
        
#         if response.status_code == 200:
#             data = response.json()
#             return {
#                 'username': username,
#                 'repos': data.get('public_repos', 0),
#                 'followers': data.get('followers', 0),
#                 'url': data.get('html_url', f"https://github.com/{username}")
#             }
#     except Exception as e:
#         # Silently fail if API is down or rate limited
#         return None
#     return None

# def extract_name(text):
#     lines = [line.strip() for line in text.split('\n') if line.strip()]
#     if not lines: return "Unknown Candidate"

#     first_line = lines[0]
#     clean_first = re.sub(r'[^a-zA-Z\s]', '', first_line).strip()
#     words = clean_first.split()
    
#     is_forbidden = any(w.lower() in FORBIDDEN_NAMES for w in words)
#     if 2 <= len(words) <= 4 and clean_first.istitle() and not is_forbidden:
#         return clean_first

#     header_text = " ".join(lines[:10])
#     doc = nlp(header_text)
#     for ent in doc.ents:
#         if ent.label_ == "PERSON":
#             clean_name = ent.text.strip().title()
#             if (2 <= len(clean_name.split()) <= 4 and 
#                 clean_name.lower() not in FORBIDDEN_NAMES and 
#                 not any(char.isdigit() for char in clean_name)):
#                 return clean_name

#     return "Unknown Candidate"

# def extract_sections(text):
#     text_lower = text.lower()
#     indices = {}
    
#     for sec, kws in SECTIONS.items():
#         for kw in kws:
#             patterns = [f"{kw}\n", f"{kw}:", f"{kw} "]
#             idx = -1
#             for p in patterns:
#                 idx = text_lower.find(p)
#                 if idx != -1: break
            
#             if idx == -1: idx = text_lower.find(kw)
            
#             if idx != -1:
#                 if sec not in indices or idx < indices[sec]: 
#                     indices[sec] = idx
    
#     sorted_idx = sorted(indices.items(), key=lambda x: x[1])
#     data = {}
    
#     for i in range(len(sorted_idx)):
#         name, start = sorted_idx[i]
#         end = sorted_idx[i+1][1] if i+1 < len(sorted_idx) else len(text)
#         data[name] = text[start:end].strip()
        
#     return data

# def extract_skills(text):
#     text_lower = text.lower()
#     found_skills = set()
    
#     for skill in SKILL_DB:
#         if skill in ["c++", "c#", ".net"]:
#             pattern = r'(?:^|[\s,.\(\)/])' + re.escape(skill) + r'(?:$|[\s,.\(\)/])'
#             if re.search(pattern, text_lower):
#                 found_skills.add(skill)
#         else:
#             if re.search(r'\b' + re.escape(skill) + r'\b', text_lower):
#                 found_skills.add(skill)
            
#     return list(found_skills)

# def extract_cgpa(text):
#     patterns = [
#         r'cgpa\s*[:=]?\s*(\d\.\d{1,2})',
#         r'sgpa\s*[:=]?\s*(\d\.\d{1,2})',
#         r'\b(\d\.\d{1,2})\s?/\s?10'
#     ]
#     for p in patterns:
#         match = re.search(p, text.lower())
#         if match:
#             try:
#                 val = float(match.group(1))
#                 if val <= 10.0: return val
#             except: continue
#     return 0.0

# def extract_smart_details(section_text):
#     entries = []
#     if not section_text: return entries
    
#     lines = [line.strip() for line in section_text.split('\n') if len(line.strip()) > 3]
    
#     link_pattern = r'(?:https?://)?(?:www\.)?github\.com/[\w-]+/?|https?://[\w\.-]+\.\w+'
    
#     desc_indicators = [
#         "developed", "created", "used", "utilized", "implemented", "designed", 
#         "responsible", "working", "technologies", "tech stack", "built", 
#         "analyzed", "managed", "collaborated", "performed", "lead", "led", "using"
#     ]

#     for i, line in enumerate(lines):
#         clean_lower = line.lower().strip(" -*•➢>")
#         words = clean_lower.split()
#         if not words: continue
#         first_word = words[0]

#         if first_word in desc_indicators:
#             continue
            
#         if re.search(r'\d{4}|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b', clean_lower):
#             alpha_count = sum(c.isalpha() for c in clean_lower)
#             if alpha_count < 5: continue

#         link_match = re.search(link_pattern, line)
#         link = link_match.group(0) if link_match else None
        
#         title = None
        
#         if link:
#             potential_title = line.replace(link, "").strip(" -|:(),")
#             if len(potential_title) < 3 and i > 0:
#                 prev_line = lines[i-1].strip(" -*•➢>")
#                 prev_first = prev_line.lower().split()[0] if prev_line else ""
#                 if len(prev_line.split()) < 10 and prev_first not in desc_indicators:
#                     title = prev_line
#                     entries = [e for e in entries if e['title'] != title]
#             elif len(potential_title) > 3:
#                 title = potential_title

#         else:
#             clean_line = line.strip(" -*•➢>")
#             word_count = len(clean_line.split())
#             if 1 <= word_count < 10:
#                 stop_phrases = ["project", "projects", "academic", "personal", "key projects"]
#                 if clean_lower not in stop_phrases:
#                     title = clean_line
#                     link = "No link provided"

#         if title:
#             title = re.sub(r'\s{2,}', ' ', title).strip()
#             if len(title) > 2 and not any(e['title'] == title for e in entries):
#                 entries.append({'title': title, 'link': link})
            
#     return entries

# def generate_questions(skills):
#     questions = []
#     for skill in skills:
#         skill_lower = skill.lower()
#         for key in INTERVIEW_QUESTIONS:
#             if key in skill_lower and key != "general":
#                 questions.extend(INTERVIEW_QUESTIONS[key])
                
#     selected = list(set(questions))
#     random.shuffle(selected)
#     final_questions = selected[:3]
    
#     if len(final_questions) < 3:
#         general = INTERVIEW_QUESTIONS["general"]
#         random.shuffle(general)
#         final_questions.extend(general[:3 - len(final_questions)])
        
#     return final_questions

# def extract_all_details(text, filename=""):
#     sections = extract_sections(text)
    
#     project_details = extract_smart_details(sections.get('projects', ''))
#     internship_details = extract_smart_details(sections.get('experience', ''))
    
#     p_count = max(len(project_details), text.lower().count('project'), text.lower().count('hackathon'))
#     i_count = max(len(internship_details), text.lower().count('intern'), text.lower().count('trainee'))

#     detected_name = extract_name(text)
#     detected_skills = extract_skills(text)
    
#     # --- NEW: Get GitHub Stats ---
#     github_stats = get_github_stats(text)

#     return {
#         'name': detected_name,
#         'full_text': text,
#         'sections': sections,
#         'skills': detected_skills,
#         'cgpa': extract_cgpa(sections.get('education', text)),
#         'internship_count': i_count,
#         'project_count': p_count,
#         'achievement_count': text.lower().count('award') + text.lower().count('certificate'),
#         'project_list': project_details,
#         'internship_list': internship_details,
#         'interview_questions': generate_questions(detected_skills),
#         'github_stats': github_stats  # <--- Pass to result
#     }

