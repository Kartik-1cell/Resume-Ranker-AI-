def calculate_score(data, custom_rules=None, jd_skills=None):
    """
    Calculates score based on:
    1. Base Metrics (Internships, Projects, CGPA)
    2. JD Relevance (If Job Description is provided) - HIGHEST PRIORITY
    3. Custom Rules (If manual keywords are typed)
    """
    score = 0
    
    # --- 1. BASE SCORING (Standard) ---
    # Internship: 10 pts each, max 20
    score += min(20, data.get('internship_count', 0) * 10)
    
    # Skills Quantity: 2 pts each, max 20 (Rewards versatility)
    score += min(20, len(data.get('skills', [])) * 2)
    
    # Projects: 5 pts each, max 15
    score += min(15, data.get('project_count', 0) * 5)
    
    # CGPA: Scaled to 10
    cgpa = data.get('cgpa', 0)
    if cgpa > 0:
        if cgpa <= 4.0: cgpa = (cgpa / 4.0) * 10 # Convert 4.0 scale to 10
        score += min(10, cgpa)
        
    # Achievements
    score += min(10, data.get('achievement_count', 0) * 5)
    
    # Formatting Bonuses
    text_lower = data['full_text'].lower()
    if 'linkedin.com' in text_lower or 'github.com' in text_lower: score += 3
    if 'master' in text_lower or 'phd' in text_lower: score += 3
    elif 'b.tech' in text_lower or 'bachelor' in text_lower: score += 2
    
    # --- 2. JD MATCHING LAYER (The Context Feature) ---
    if jd_skills and len(jd_skills) > 0:
        # Convert lists to sets for math operations
        resume_skills_set = set([s.lower() for s in data.get('skills', [])])
        jd_skills_set = set([s.lower() for s in jd_skills])
        
        # Calculate Overlap
        matches = resume_skills_set.intersection(jd_skills_set)
        
        if len(jd_skills_set) > 0:
            match_percentage = len(matches) / len(jd_skills_set)
            # JD Match is worth up to 40 Bonus Points
            # This pushes relevant candidates to the top immediately
            score += (match_percentage * 40)

    # --- 3. MANUAL CUSTOM RULES (Legacy Custom Mode) ---
    if custom_rules:
        required_skills = [s.strip().lower() for s in custom_rules.get('must_have_skills', '').split(',')]
        resume_skills = [s.lower() for s in data.get('skills', [])]
        
        matches = 0
        for req in required_skills:
            if req and (req in resume_skills or req in text_lower):
                matches += 1
        
        if len(required_skills) > 0:
            match_percentage = matches / len(required_skills)
            score += (match_percentage * 30)

    return min(100, round(score, 2))




