from flask import Flask, render_template, request, jsonify, send_file
import os
import json
import re
import pandas as pd
import io
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import make_msgid, formatdate
from openpyxl.utils import get_column_letter

from core.parser import parse_resume
from core.extractor import extract_all_details, extract_skills
from core.utils import extract_email, extract_phone
from core.scorer import calculate_score

app = Flask(__name__)
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

SENDER_EMAIL = "utkarsh915173@gmail.com"
SENDER_PASSWORD = "udhi mfpg tayu ypja".replace(" ", "") 

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/custom')
def custom_page():
    return render_template('custom.html')

def send_selection_email(candidate_email, candidate_name):
    if not candidate_email or candidate_email == "N/A":
        return False, "Invalid Email"

    try:
        print(f"🔄 Preparing email for {candidate_name} ({candidate_email})...")
        
        msg = MIMEMultipart()
        msg['From'] = f"Recruitment Team <{SENDER_EMAIL}>"
        msg['To'] = candidate_email
        msg['Subject'] = "Interview Invitation: ResumeRanker Selection"
        msg['Date'] = formatdate(localtime=True)
        msg['Message-ID'] = make_msgid()
        
        html_content = f"""
        <html>
          <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; border: 1px solid #ddd; padding: 20px; border-radius: 8px;">
              <h2 style="color: #2c3e50;">Interview Invitation</h2>
              <p>Dear <strong>{candidate_name}</strong>,</p>
              
              <p>We are pleased to inform you that after reviewing your profile, you have been <strong>shortlisted</strong> for the next round of interviews.</p>
              
              <p>Our HR team is currently scheduling the slots and will reach out to you shortly with the specific date and time.</p>
              
              <p>Please keep an eye on your inbox.</p>
              
              <br>
              <p style="font-size: 0.9em; color: #666;">
                Best regards,<br>
                <strong>The Recruitment Team</strong><br>
                <em>ResumeRanker AI</em>
              </p>
            </div>
          </body>
        </html>
        """
        
        msg.attach(MIMEText(html_content, 'html'))

        print("   Connecting to Gmail Server...")
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        
        print("   Logging in...")
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        
        print("   Sending message...")
        server.send_message(msg)
        server.quit()
        
        print(f"✅ Email sent successfully to {candidate_name}!")
        return True, "Success"
        
    except Exception as e:
        error_msg = str(e)
        print(f"❌ FAILED to send to {candidate_name}: {error_msg}")
        return False, error_msg

@app.route('/send_emails', methods=['POST'])
def send_emails_route():
    data = request.json.get('candidates', [])
    if not data:
        return jsonify({"status": "error", "message": "No candidates selected."})

    success_count = 0
    errors = []

    print(f"--- STARTING BATCH EMAIL SEND ({len(data)} candidates) ---")

    for candidate in data:
        status, message = send_selection_email(candidate['email'], candidate['name'])
        if status:
            success_count += 1
        else:
            errors.append(f"{candidate['name']}: {message}")
    
    print("--- BATCH EMAIL COMPLETE ---")

    if success_count == 0 and len(errors) > 0:
        return jsonify({"status": "error", "message": errors[0]})
    
    return jsonify({"status": "success", "sent_count": success_count, "errors": errors})

def process_files(files, custom_rules=None, jd_skills=None):
    results = []
    
    for file in files:
        if file.filename == '': continue
        
        file_path = os.path.join(UPLOAD_FOLDER, file.filename)
        file.save(file_path)

        try:
            resume_texts = parse_resume(file_path)
            
            for idx, raw_text in enumerate(resume_texts):
                if not raw_text.strip(): continue

                info = extract_all_details(raw_text)
                
                if info['name'] == "Unknown Candidate":
                    base_name = os.path.splitext(file.filename)[0]
                    clean_name = re.sub(r'(?i)[_ -]?(resume|cv|profile|updated|copy|\d+)+', '', base_name).strip()
                    if len(clean_name) > 2:
                        info['name'] = clean_name.title()

                email = extract_email(raw_text)
                phone = extract_phone(raw_text)
                
                score = calculate_score(info, custom_rules, jd_skills=jd_skills)
                
                display_filename = file.filename
                if len(resume_texts) > 1:
                    display_filename = f"{file.filename} (Candidate {idx+1})"

                results.append({
                    "rank": 0,
                    "filename": display_filename,
                    "name": info.get('name', 'Unknown'),
                    "email": email if email else "N/A",
                    "phone": phone if phone else "N/A",
                    "skills": info.get('skills', []),
                    "score": score,
                    "details": {
                        "internships": info.get('internship_count', 0),
                        "projects": info.get('project_count', 0),
                        "cgpa": info.get('cgpa', 0.0)
                    },
                    "project_list": info.get('project_list', []),
                    "internship_list": info.get('internship_list', []),
                    "summary": info.get('summary', "No summary available."),
                    "github_stats": info.get('github_stats', None),
                    # --- NEW: Pass LinkedIn Data ---
                    "linkedin_data": info.get('linkedin_data', None),
                    "full_text": info.get('full_text', ''),
                    "sections": info.get('sections', {})
                })

        except Exception as e:
            print(f"Error processing {file.filename}: {e}")
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)

    results.sort(key=lambda x: x['score'], reverse=True)
    return results

@app.route('/analyze', methods=['POST'])
def analyze_resumes():
    if 'files' not in request.files: return jsonify({"error": "No files"}), 400
    
    files = request.files.getlist('files')
    jd_file = request.files.get('jd_file')
    
    jd_skills = []
    
    if jd_file and jd_file.filename != '':
        try:
            jd_path = os.path.join(UPLOAD_FOLDER, "temp_jd_" + jd_file.filename)
            jd_file.save(jd_path)
            
            jd_texts = parse_resume(jd_path)
            full_jd_text = " ".join(jd_texts)
            
            jd_skills = extract_skills(full_jd_text)
            print(f"🎯 Extracted JD Skills: {jd_skills}")
            
            os.remove(jd_path)
        except Exception as e:
            print(f"⚠️ Error processing JD: {e}")

    results = process_files(files, jd_skills=jd_skills)
    return jsonify({"status": "success", "data": results})

@app.route('/analyze_custom', methods=['POST'])
def analyze_custom_resumes():
    if 'files' not in request.files: return jsonify({"error": "No files"}), 400
    files = request.files.getlist('files')
    use_custom = request.form.get('use_custom') == 'true'
    requirements_json = request.form.get('requirements')
    custom_rules = json.loads(requirements_json) if use_custom and requirements_json else None
    results = process_files(files, custom_rules=custom_rules)
    return jsonify({"status": "success", "data": results})

@app.route('/export', methods=['POST'])
def export_results():
    try:
        data = request.json.get('data')
        if not data: return jsonify({"error": "No data"}), 400

        flat_data = []
        for entry in data:
            flat_data.append({
                "Rank": entry['rank'],
                "Score": entry['score'],
                "Name": entry['name'],
                "Email": entry['email'],
                "Phone": entry['phone'],
                "Top Skills": ", ".join(entry['skills'][:10]),
                "Internships": entry['details']['internships'],
                "Projects": entry['details']['projects'],
                "CGPA": entry['details']['cgpa'],
                "Filename": entry['filename'],
                "GitHub Repos": entry.get('github_stats', {}).get('repos', 0) if entry.get('github_stats') else 0,
                # --- NEW: Export LinkedIn URL ---
                "LinkedIn": entry.get('linkedin_data', {}).get('url', "N/A") if entry.get('linkedin_data') else "N/A"
            })

        df = pd.DataFrame(flat_data)
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Ranking Report')
            worksheet = writer.sheets['Ranking Report']
            for i, column in enumerate(df.columns):
                max_len = max(df[column].astype(str).map(len).max(), len(column)) + 2
                col_letter = get_column_letter(i + 1)
                worksheet.column_dimensions[col_letter].width = max_len

        output.seek(0)
        return send_file(output, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="Resume_Analysis_Report.xlsx")

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)






















# from flask import Flask, render_template, request, jsonify, send_file
# import os
# import json
# import re
# import pandas as pd
# import io
# import smtplib
# from email.mime.text import MIMEText
# from email.mime.multipart import MIMEMultipart
# from email.utils import make_msgid, formatdate
# from openpyxl.utils import get_column_letter

# from core.parser import parse_resume
# from core.extractor import extract_all_details, extract_skills
# from core.utils import extract_email, extract_phone
# from core.scorer import calculate_score

# app = Flask(__name__)
# UPLOAD_FOLDER = 'uploads'
# os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# SENDER_EMAIL = "utkarsh915173@gmail.com"
# SENDER_PASSWORD = "udhi mfpg tayu ypja".replace(" ", "") 

# @app.route('/')
# def index():
#     return render_template('index.html')

# @app.route('/custom')
# def custom_page():
#     return render_template('custom.html')

# def send_selection_email(candidate_email, candidate_name):
#     if not candidate_email or candidate_email == "N/A":
#         return False, "Invalid Email"

#     try:
#         print(f"🔄 Preparing email for {candidate_name} ({candidate_email})...")
        
#         msg = MIMEMultipart()
#         msg['From'] = f"Recruitment Team <{SENDER_EMAIL}>"
#         msg['To'] = candidate_email
#         msg['Subject'] = "Interview Invitation: ResumeRanker Selection"
#         msg['Date'] = formatdate(localtime=True)
#         msg['Message-ID'] = make_msgid()
        
#         html_content = f"""
#         <html>
#           <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
#             <div style="max-width: 600px; margin: 0 auto; border: 1px solid #ddd; padding: 20px; border-radius: 8px;">
#               <h2 style="color: #2c3e50;">Interview Invitation</h2>
#               <p>Dear <strong>{candidate_name}</strong>,</p>
              
#               <p>We are pleased to inform you that after reviewing your profile, you have been <strong>shortlisted</strong> for the next round of interviews.</p>
              
#               <p>Our HR team is currently scheduling the slots and will reach out to you shortly with the specific date and time.</p>
              
#               <p>Please keep an eye on your inbox.</p>
              
#               <br>
#               <p style="font-size: 0.9em; color: #666;">
#                 Best regards,<br>
#                 <strong>The Recruitment Team</strong><br>
#                 <em>ResumeRanker AI</em>
#               </p>
#             </div>
#           </body>
#         </html>
#         """
        
#         msg.attach(MIMEText(html_content, 'html'))

#         print("   Connecting to Gmail Server...")
#         server = smtplib.SMTP('smtp.gmail.com', 587)
#         server.starttls()
        
#         print("   Logging in...")
#         server.login(SENDER_EMAIL, SENDER_PASSWORD)
        
#         print("   Sending message...")
#         server.send_message(msg)
#         server.quit()
        
#         print(f"✅ Email sent successfully to {candidate_name}!")
#         return True, "Success"
        
#     except Exception as e:
#         error_msg = str(e)
#         print(f"❌ FAILED to send to {candidate_name}: {error_msg}")
#         return False, error_msg

# @app.route('/send_emails', methods=['POST'])
# def send_emails_route():
#     data = request.json.get('candidates', [])
#     if not data:
#         return jsonify({"status": "error", "message": "No candidates selected."})

#     success_count = 0
#     errors = []

#     print(f"--- STARTING BATCH EMAIL SEND ({len(data)} candidates) ---")

#     for candidate in data:
#         status, message = send_selection_email(candidate['email'], candidate['name'])
#         if status:
#             success_count += 1
#         else:
#             errors.append(f"{candidate['name']}: {message}")
    
#     print("--- BATCH EMAIL COMPLETE ---")

#     if success_count == 0 and len(errors) > 0:
#         return jsonify({"status": "error", "message": errors[0]})
    
#     return jsonify({"status": "success", "sent_count": success_count, "errors": errors})

# def process_files(files, custom_rules=None, jd_skills=None):
#     results = []
    
#     for file in files:
#         if file.filename == '': continue
        
#         file_path = os.path.join(UPLOAD_FOLDER, file.filename)
#         file.save(file_path)

#         try:
#             resume_texts = parse_resume(file_path)
            
#             for idx, raw_text in enumerate(resume_texts):
#                 if not raw_text.strip(): continue

#                 info = extract_all_details(raw_text)
                
#                 if info['name'] == "Unknown Candidate":
#                     base_name = os.path.splitext(file.filename)[0]
#                     clean_name = re.sub(r'(?i)[_ -]?(resume|cv|profile|updated|copy|\d+)+', '', base_name).strip()
#                     if len(clean_name) > 2:
#                         info['name'] = clean_name.title()

#                 email = extract_email(raw_text)
#                 phone = extract_phone(raw_text)
                
#                 score = calculate_score(info, custom_rules, jd_skills=jd_skills)
                
#                 display_filename = file.filename
#                 if len(resume_texts) > 1:
#                     display_filename = f"{file.filename} (Candidate {idx+1})"

#                 results.append({
#                     "rank": 0,
#                     "filename": display_filename,
#                     "name": info.get('name', 'Unknown'),
#                     "email": email if email else "N/A",
#                     "phone": phone if phone else "N/A",
#                     "skills": info.get('skills', []),
#                     "score": score,
#                     "details": {
#                         "internships": info.get('internship_count', 0),
#                         "projects": info.get('project_count', 0),
#                         "cgpa": info.get('cgpa', 0.0)
#                     },
#                     "project_list": info.get('project_list', []),
#                     "internship_list": info.get('internship_list', []),
#                     "summary": info.get('summary', "No summary available."),
#                     "github_stats": info.get('github_stats', None),
#                     "full_text": info.get('full_text', ''),
#                     # --- NEW: Pass structured sections for Tabular View ---
#                     "sections": info.get('sections', {})
#                 })

#         except Exception as e:
#             print(f"Error processing {file.filename}: {e}")
#         finally:
#             if os.path.exists(file_path):
#                 os.remove(file_path)

#     results.sort(key=lambda x: x['score'], reverse=True)
#     return results

# @app.route('/analyze', methods=['POST'])
# def analyze_resumes():
#     if 'files' not in request.files: return jsonify({"error": "No files"}), 400
    
#     files = request.files.getlist('files')
#     jd_file = request.files.get('jd_file')
    
#     jd_skills = []
    
#     if jd_file and jd_file.filename != '':
#         try:
#             jd_path = os.path.join(UPLOAD_FOLDER, "temp_jd_" + jd_file.filename)
#             jd_file.save(jd_path)
            
#             jd_texts = parse_resume(jd_path)
#             full_jd_text = " ".join(jd_texts)
            
#             jd_skills = extract_skills(full_jd_text)
#             print(f"🎯 Extracted JD Skills: {jd_skills}")
            
#             os.remove(jd_path)
#         except Exception as e:
#             print(f"⚠️ Error processing JD: {e}")

#     results = process_files(files, jd_skills=jd_skills)
#     return jsonify({"status": "success", "data": results})

# @app.route('/analyze_custom', methods=['POST'])
# def analyze_custom_resumes():
#     if 'files' not in request.files: return jsonify({"error": "No files"}), 400
#     files = request.files.getlist('files')
#     use_custom = request.form.get('use_custom') == 'true'
#     requirements_json = request.form.get('requirements')
#     custom_rules = json.loads(requirements_json) if use_custom and requirements_json else None
#     results = process_files(files, custom_rules=custom_rules)
#     return jsonify({"status": "success", "data": results})

# @app.route('/export', methods=['POST'])
# def export_results():
#     try:
#         data = request.json.get('data')
#         if not data: return jsonify({"error": "No data"}), 400

#         flat_data = []
#         for entry in data:
#             flat_data.append({
#                 "Rank": entry['rank'],
#                 "Score": entry['score'],
#                 "Name": entry['name'],
#                 "Email": entry['email'],
#                 "Phone": entry['phone'],
#                 "Top Skills": ", ".join(entry['skills'][:10]),
#                 "Internships": entry['details']['internships'],
#                 "Projects": entry['details']['projects'],
#                 "CGPA": entry['details']['cgpa'],
#                 "Filename": entry['filename'],
#                 "GitHub Repos": entry.get('github_stats', {}).get('repos', 0) if entry.get('github_stats') else 0
#             })

#         df = pd.DataFrame(flat_data)
#         output = io.BytesIO()
#         with pd.ExcelWriter(output, engine='openpyxl') as writer:
#             df.to_excel(writer, index=False, sheet_name='Ranking Report')
#             worksheet = writer.sheets['Ranking Report']
#             for i, column in enumerate(df.columns):
#                 max_len = max(df[column].astype(str).map(len).max(), len(column)) + 2
#                 col_letter = get_column_letter(i + 1)
#                 worksheet.column_dimensions[col_letter].width = max_len

#         output.seek(0)
#         return send_file(output, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="Resume_Analysis_Report.xlsx")

#     except Exception as e:
#         return jsonify({"error": str(e)}), 500

# if __name__ == '__main__':
#     app.run(debug=True, port=5000)

























# # from flask import Flask, render_template, request, jsonify, send_file
# # import os
# # import json
# # import re
# # import pandas as pd
# # import io
# # import smtplib
# # from email.mime.text import MIMEText
# # from email.mime.multipart import MIMEMultipart
# # from email.utils import make_msgid, formatdate
# # from openpyxl.utils import get_column_letter

# # from core.parser import parse_resume
# # from core.extractor import extract_all_details, extract_skills
# # from core.utils import extract_email, extract_phone
# # from core.scorer import calculate_score

# # app = Flask(__name__)
# # UPLOAD_FOLDER = 'uploads'
# # os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# # SENDER_EMAIL = "utkarsh915173@gmail.com"
# # SENDER_PASSWORD = "udhi mfpg tayu ypja".replace(" ", "") 

# # @app.route('/')
# # def index():
# #     return render_template('index.html')

# # @app.route('/custom')
# # def custom_page():
# #     return render_template('custom.html')

# # def send_selection_email(candidate_email, candidate_name):
# #     if not candidate_email or candidate_email == "N/A":
# #         return False, "Invalid Email"

# #     try:
# #         print(f"🔄 Preparing email for {candidate_name} ({candidate_email})...")
        
# #         msg = MIMEMultipart()
# #         msg['From'] = f"Recruitment Team <{SENDER_EMAIL}>"
# #         msg['To'] = candidate_email
# #         msg['Subject'] = "Interview Invitation: ResumeRanker Selection"
# #         msg['Date'] = formatdate(localtime=True)
# #         msg['Message-ID'] = make_msgid()
        
# #         html_content = f"""
# #         <html>
# #           <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
# #             <div style="max-width: 600px; margin: 0 auto; border: 1px solid #ddd; padding: 20px; border-radius: 8px;">
# #               <h2 style="color: #2c3e50;">Interview Invitation</h2>
# #               <p>Dear <strong>{candidate_name}</strong>,</p>
              
# #               <p>We are pleased to inform you that after reviewing your profile, you have been <strong>shortlisted</strong> for the next round of interviews.</p>
              
# #               <p>Our HR team is currently scheduling the slots and will reach out to you shortly with the specific date and time.</p>
              
# #               <p>Please keep an eye on your inbox.</p>
              
# #               <br>
# #               <p style="font-size: 0.9em; color: #666;">
# #                 Best regards,<br>
# #                 <strong>The Recruitment Team</strong><br>
# #                 <em>ResumeRanker AI</em>
# #               </p>
# #             </div>
# #           </body>
# #         </html>
# #         """
        
# #         msg.attach(MIMEText(html_content, 'html'))

# #         print("   Connecting to Gmail Server...")
# #         server = smtplib.SMTP('smtp.gmail.com', 587)
# #         server.starttls()
        
# #         print("   Logging in...")
# #         server.login(SENDER_EMAIL, SENDER_PASSWORD)
        
# #         print("   Sending message...")
# #         server.send_message(msg)
# #         server.quit()
        
# #         print(f"✅ Email sent successfully to {candidate_name}!")
# #         return True, "Success"
        
# #     except Exception as e:
# #         error_msg = str(e)
# #         print(f"❌ FAILED to send to {candidate_name}: {error_msg}")
# #         return False, error_msg

# # @app.route('/send_emails', methods=['POST'])
# # def send_emails_route():
# #     data = request.json.get('candidates', [])
# #     if not data:
# #         return jsonify({"status": "error", "message": "No candidates selected."})

# #     success_count = 0
# #     errors = []

# #     print(f"--- STARTING BATCH EMAIL SEND ({len(data)} candidates) ---")

# #     for candidate in data:
# #         status, message = send_selection_email(candidate['email'], candidate['name'])
# #         if status:
# #             success_count += 1
# #         else:
# #             errors.append(f"{candidate['name']}: {message}")
    
# #     print("--- BATCH EMAIL COMPLETE ---")

# #     if success_count == 0 and len(errors) > 0:
# #         return jsonify({"status": "error", "message": errors[0]})
    
# #     return jsonify({"status": "success", "sent_count": success_count, "errors": errors})

# # def process_files(files, custom_rules=None, jd_skills=None):
# #     results = []
    
# #     for file in files:
# #         if file.filename == '': continue
        
# #         file_path = os.path.join(UPLOAD_FOLDER, file.filename)
# #         file.save(file_path)

# #         try:
# #             resume_texts = parse_resume(file_path)
            
# #             for idx, raw_text in enumerate(resume_texts):
# #                 if not raw_text.strip(): continue

# #                 info = extract_all_details(raw_text)
                
# #                 if info['name'] == "Unknown Candidate":
# #                     base_name = os.path.splitext(file.filename)[0]
# #                     clean_name = re.sub(r'(?i)[_ -]?(resume|cv|profile|updated|copy|\d+)+', '', base_name).strip()
# #                     if len(clean_name) > 2:
# #                         info['name'] = clean_name.title()

# #                 email = extract_email(raw_text)
# #                 phone = extract_phone(raw_text)
                
# #                 score = calculate_score(info, custom_rules, jd_skills=jd_skills)
                
# #                 display_filename = file.filename
# #                 if len(resume_texts) > 1:
# #                     display_filename = f"{file.filename} (Candidate {idx+1})"

# #                 results.append({
# #                     "rank": 0,
# #                     "filename": display_filename,
# #                     "name": info.get('name', 'Unknown'),
# #                     "email": email if email else "N/A",
# #                     "phone": phone if phone else "N/A",
# #                     "skills": info.get('skills', []),
# #                     "score": score,
# #                     "details": {
# #                         "internships": info.get('internship_count', 0),
# #                         "projects": info.get('project_count', 0),
# #                         "cgpa": info.get('cgpa', 0.0)
# #                     },
# #                     "project_list": info.get('project_list', []),
# #                     "internship_list": info.get('internship_list', []),
# #                     "summary": info.get('summary', "No summary available."),
# #                     # --- NEW: PASS GITHUB STATS ---
# #                     "github_stats": info.get('github_stats', None)
# #                 })

# #         except Exception as e:
# #             print(f"Error processing {file.filename}: {e}")
# #         finally:
# #             if os.path.exists(file_path):
# #                 os.remove(file_path)

# #     results.sort(key=lambda x: x['score'], reverse=True)
# #     return results

# # @app.route('/analyze', methods=['POST'])
# # def analyze_resumes():
# #     if 'files' not in request.files: return jsonify({"error": "No files"}), 400
    
# #     files = request.files.getlist('files')
# #     jd_file = request.files.get('jd_file')
    
# #     jd_skills = []
    
# #     if jd_file and jd_file.filename != '':
# #         try:
# #             jd_path = os.path.join(UPLOAD_FOLDER, "temp_jd_" + jd_file.filename)
# #             jd_file.save(jd_path)
            
# #             jd_texts = parse_resume(jd_path)
# #             full_jd_text = " ".join(jd_texts)
            
# #             jd_skills = extract_skills(full_jd_text)
# #             print(f"🎯 Extracted JD Skills: {jd_skills}")
            
# #             os.remove(jd_path)
# #         except Exception as e:
# #             print(f"⚠️ Error processing JD: {e}")

# #     results = process_files(files, jd_skills=jd_skills)
# #     return jsonify({"status": "success", "data": results})

# # @app.route('/analyze_custom', methods=['POST'])
# # def analyze_custom_resumes():
# #     if 'files' not in request.files: return jsonify({"error": "No files"}), 400
# #     files = request.files.getlist('files')
# #     use_custom = request.form.get('use_custom') == 'true'
# #     requirements_json = request.form.get('requirements')
# #     custom_rules = json.loads(requirements_json) if use_custom and requirements_json else None
# #     results = process_files(files, custom_rules=custom_rules)
# #     return jsonify({"status": "success", "data": results})

# # @app.route('/export', methods=['POST'])
# # def export_results():
# #     try:
# #         data = request.json.get('data')
# #         if not data: return jsonify({"error": "No data"}), 400

# #         flat_data = []
# #         for entry in data:
# #             flat_data.append({
# #                 "Rank": entry['rank'],
# #                 "Score": entry['score'],
# #                 "Name": entry['name'],
# #                 "Email": entry['email'],
# #                 "Phone": entry['phone'],
# #                 "Top Skills": ", ".join(entry['skills'][:10]),
# #                 "Internships": entry['details']['internships'],
# #                 "Projects": entry['details']['projects'],
# #                 "CGPA": entry['details']['cgpa'],
# #                 "Filename": entry['filename'],
# #                 "GitHub Repos": entry.get('github_stats', {}).get('repos', 0) if entry.get('github_stats') else 0
# #             })

# #         df = pd.DataFrame(flat_data)
# #         output = io.BytesIO()
# #         with pd.ExcelWriter(output, engine='openpyxl') as writer:
# #             df.to_excel(writer, index=False, sheet_name='Ranking Report')
# #             worksheet = writer.sheets['Ranking Report']
# #             for i, column in enumerate(df.columns):
# #                 max_len = max(df[column].astype(str).map(len).max(), len(column)) + 2
# #                 col_letter = get_column_letter(i + 1)
# #                 worksheet.column_dimensions[col_letter].width = max_len

# #         output.seek(0)
# #         return send_file(output, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name="Resume_Analysis_Report.xlsx")

# #     except Exception as e:
# #         return jsonify({"error": str(e)}), 500

# # if __name__ == '__main__':
# #     app.run(debug=True, port=5000)


