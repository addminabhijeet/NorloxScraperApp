import os, json, re, time
import google.generativeai as genai

gemini_model = None

def load_config():
    config = "config.json"
    if not os.path.exists(config):
        raise FileNotFoundError("❌ config.json not found. Please set API key.")
    with open(config, "r") as f:
        return json.load(f)

def load_api_key():
    data = load_config()
    key = data.get("gemini_api_key")
    if not key:
        raise ValueError("❌ API key missing in config.json.")
    return key

def configure_gemini():
    global gemini_model
    if gemini_model is None:
        key = load_api_key()
        genai.configure(api_key=key)
        gemini_model = genai.GenerativeModel("models/gemini-2.5-flash-lite-preview-06-17")

def classify_with_gemini(text, retries=3):
    configure_gemini()
    prompt = f"""
You are a helpful assistant that restructures job descriptions.

Categorize the following job description into exactly these 4 sections:
1. Qualifications
2. Responsibilities
3. Skills and Qualifications
4. Certifications

Never leave any section blank. Infer missing info based on typical job roles.

Return valid JSON: {{"qualifications": [...], "responsibilities": [...], "skills_and_qual": [...], "certifications": [...]}}

Job Description:
\"\"\"{text}\"\"\"
"""
    for attempt in range(retries):
        try:
            resp = gemini_model.generate_content(prompt)
            raw = getattr(resp, "text", None) or resp.candidates[0].content.parts[0].text
            raw = re.sub(r"^```(?:json)?", "", raw).strip("`")
            return json.loads(raw), raw
        except Exception as e:
            print(f"⚠️ Gemini attempt {attempt+1} failed: {e}")
            time.sleep(5 * (attempt + 1))
    return {"qualifications": [], "responsibilities": [], "skills_and_qual": [], "certifications": []}, ""
