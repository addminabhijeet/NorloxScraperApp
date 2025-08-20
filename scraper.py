import os
import re
import time
from docx import Document
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from xml.sax.saxutils import escape
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import shared
from classifier import classify_with_gemini

# === Normalize Experience Years ===
def normalize_experience(text):
    return re.sub(r'\b([2-9]|[1-9][0-9])\+?\s*years?\b',
                  lambda m: '1+ years' if '+' in m.group() else '1 years',
                  text, flags=re.IGNORECASE)

# === Web Driver Setup ===
def setup_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--log-level=3")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])

    driver_path = ChromeDriverManager().install()
    if not driver_path.endswith(".exe"):
        driver_path = os.path.join(os.path.dirname(driver_path), "chromedriver.exe")

    print(f"✅ Using ChromeDriver at: {driver_path}")
    return webdriver.Chrome(service=Service(driver_path), options=options)

# === Auto Scroll ===
def scroll_page(driver, times=3, pause=1):
    for _ in range(times):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause)

# === Extract Job Links ===
def extract_job_links(driver):
    elems = driver.find_elements(By.XPATH, "//a[contains(@href, '/job-detail/')]")
    return list({e.get_attribute("href") for e in elems if e.get_attribute("href")})

# === Get Job Description ===
def get_job_description(driver, url):
    try:
        driver.get(url)
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        body_text = driver.find_element(By.TAG_NAME, "body").text
        return normalize_experience(body_text)
    except Exception as e:
        return f"(Failed: {e})"

# === Detect Headings ===
def get_bold_prefix(text):
    prefixes = [
        "Requirement –", "Job Role:", "Skills:", "Work Location:",
        "Qualifications:", "Responsibilities:", "Skills and Qualifications:", "Certifications:"
    ]
    for p in prefixes:
        if text.startswith(p):
            return p
    return None

# === Save to PDF ===
def save_lines_to_pdf(lines, filename):
    doc = SimpleDocTemplate(filename, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    style = getSampleStyleSheet()["Normal"]
    style.fontName = "Helvetica"
    style.fontSize = 11
    style.leading = 14
    style.alignment = TA_LEFT

    elems = []
    for text, bold in lines:
        clean = text.strip("•* ")
        if not clean:
            elems.append(Spacer(1, 8))
            continue
        prefix = get_bold_prefix(text)
        if bold or clean.endswith(":"):
            if prefix:
                rest = clean[len(prefix):].strip()
                content = f"<b>{escape(prefix)}</b> {escape(rest)}"
            else:
                content = f"<b>{escape(clean)}</b>"
        else:
            content = f"• {escape(clean)}"
        elems.append(Paragraph(content.replace("\n", "<br/>"), style))
        elems.append(Spacer(1, 4))
    doc.build(elems)

# === Extract Info for Formatting ===
def extract_job_role_and_location(text):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().lower() == "options" and i + 1 < len(lines):
            return lines[i + 1].split(",")[0].strip(), "Remote"
    return "N/A", "Remote"

def extract_skills(text):
    lines = text.splitlines()
    skills = []
    capture = False
    for line in lines:
        line = line.strip()
        if re.fullmatch(r"Skills", line, re.IGNORECASE):
            capture = True
            continue
        if capture:
            if re.search(r"(Show\s+Less|Job\s+Details)", line, re.IGNORECASE):
                break
            if re.match(r"Show\s+\d+\s+more", line, re.IGNORECASE):
                continue
            if line:
                skills.append(line)
    return skills

# === Format PDF + DOCX Block ===
def format_job_block(text, number, docx):
    normalized_text = normalize_experience(text)
    job_role, location = extract_job_role_and_location(normalized_text)
    skills = extract_skills(normalized_text)
    lines, json_data = [], {}

    classified, _ = classify_with_gemini(normalized_text)

    def section(title, items):
        items = [normalize_experience(i) for i in (items or [])]
        seg = [(title, True), ("", False)]
        seg += [(f"• {item}", False) for item in items] if items else [("• N/A", False)]
        seg += [("", False)]
        return seg

    # === Static Sections ===
    lines += [(f"Requirement – {number}", True), ("", False)]
    lines += [(f"Job Role: {job_role}", True), ("", False)]
    lines += [("Skills:", True), ("", False)]
    lines += [(f"• {s}", False) for s in skills] if skills else [("• N/A", False)]
    lines += [("", False)]
    lines += [(f"Work Location: {location}", True), ("", False)]

    # === AI-Classified Sections ===
    lines += section("Qualifications:", classified.get("qualifications"))
    lines += section("Responsibilities:", classified.get("responsibilities"))
    lines += section("Skills and Qualifications:", classified.get("skills_and_qual"))
    lines += section("Certifications:", classified.get("certifications"))

    # === Write to DOCX ===
    for t, b in lines:
        p = docx.add_paragraph()
        run = p.add_run(t)
        run.bold = b

    return lines, classified
