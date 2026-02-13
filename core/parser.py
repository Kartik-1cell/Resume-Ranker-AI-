import pdfplumber
import docx
import os
import pytesseract
from PIL import Image
from .utils import clean_text, extract_email, extract_phone

# Ensure Tesseract path is correct. 
# On Windows, leave as is. On Cloud/Linux, comment this out or use ENV vars.
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def read_docx(file_path):
    try:
        doc = docx.Document(file_path)
        text = " ".join([para.text for para in doc.paragraphs])
        return [clean_text(text)]
    except Exception as e:
        print(f"Error reading DOCX {file_path}: {e}")
        return []

def read_image(file_path):
    try:
        img = Image.open(file_path)
        text = pytesseract.image_to_string(img)
        return [clean_text(text)]
    except Exception as e:
        print(f"Error reading Image {file_path}: {e}")
        return []

def read_pdf_smart_split(file_path):
    """
    Intelligently splits a merged PDF.
    Efficiency Update: Only uses OCR if text extraction fails (len < 100 chars).
    """
    candidates = []
    current_text = ""
    
    try:
        with pdfplumber.open(file_path) as pdf:
            for i, page in enumerate(pdf.pages):
                # 1. Try Fast Text Extraction
                page_text = page.extract_text()
                
                # 2. Fallback to OCR if page looks empty (Image-based PDF)
                if not page_text or len(page_text.strip()) < 50:
                    try:
                        # Convert page to image for OCR
                        im = page.to_image(resolution=300)
                        page_text = pytesseract.image_to_string(im.original)
                    except:
                        page_text = ""

                page_text = clean_text(page_text)
                
                # 3. Splitting Logic (same as before)
                has_contact = extract_email(page_text) or extract_phone(page_text)
                
                if i == 0:
                    current_text = page_text
                elif has_contact:
                    if current_text: candidates.append(current_text)
                    current_text = page_text
                else:
                    current_text += " " + page_text
            
            if current_text: candidates.append(current_text)
            
    except Exception as e:
        print(f"Error reading PDF {file_path}: {e}")
        return []
    return candidates

def parse_resume(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.pdf':
        return read_pdf_smart_split(file_path)
    elif ext in ['.docx', '.doc']:
        return read_docx(file_path)
    elif ext in ['.jpg', '.jpeg', '.png']:
        return read_image(file_path)
    else:
        return []


