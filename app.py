import json
import os
from urllib.parse import quote_plus
from flask import Flask, render_template, request, redirect, url_for
from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader

load_dotenv()

app = Flask(__name__)
JOBS_FILE = "jobs.json"

client = OpenAI(
    api_key=os.getenv("API_KEY"),
    base_url="https://api.deepseek.com"
)

def load_jobs():
    if not os.path.exists(JOBS_FILE):
        return []
    with open(JOBS_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def save_jobs(jobs):
    with open(JOBS_FILE, "w", encoding="utf-8") as f:
        json.dump(jobs, f, indent=2)

def extract_text_from_pdf(file_storage):
    reader = PdfReader(file_storage)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text.strip()

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/employer", methods=["GET", "POST"])
def employer():
    jobs = load_jobs()
    if request.method == "POST":
        new_job = {
            "title": request.form.get("title", "").strip(),
            "company": request.form.get("company", "").strip(),
            "location": request.form.get("location", "").strip(),
            "skills": request.form.get("skills", "").strip(),
            "description": request.form.get("description", "").strip(),
        }
        if new_job["title"] and new_job["company"]:
            jobs.insert(0, new_job)
            save_jobs(jobs)
        return redirect(url_for("employer"))
    return render_template("employer.html", jobs=jobs)

@app.route("/employee", methods=["GET", "POST"])
def employee():
    results = None
    search_links = []
    error = None

    if request.method == "POST":
        uploaded_file = request.files.get("resume")
        if not uploaded_file or uploaded_file.filename == "":
            error = "Please upload a PDF resume."
        else:
            resume_text = extract_text_from_pdf(uploaded_file)
            if not resume_text:
                error = "Could not extract text from this PDF. Please upload a text-based PDF."
            else:
                jobs = load_jobs()
                jobs_text = json.dumps(jobs, indent=2) if jobs else "No employer jobs posted yet."

                prompt = f"""
You are a career coach and AI job-matching engine.
Compare the candidate's resume against the Employer Job Listings below, and also suggest external job roles to search for on LinkedIn, Indeed, and Merojob.

Respond strictly in valid JSON with this structure:
{{
  "employer_matches": [
    {{"title": "...", "company": "...", "match_reason": "...", "fit_score": "e.g. 85%"}}
  ],
  "external_keywords": ["keyword 1", "keyword 2", "keyword 3"],
  "strengths": ["strength 1", "strength 2"],
  "improvements": ["tip 1", "tip 2"]
}}

Employer Job Listings:
{jobs_text}

Candidate Resume:
{resume_text}
"""
                try:
                    response = client.chat.completions.create(
                        model="deepseek-flash",
                        messages=[{"role": "user", "content": prompt}],
                        response_format={"type": "json_object"},
                        temperature=0.3
                    )
                    results = json.loads(response.choices[0].message.content)

                    for kw in results.get("external_keywords", [])[:3]:
                        q = quote_plus(kw)
                        search_links.append({
                            "keyword": kw,
                            "linkedin": f"https://www.linkedin.com/jobs/search/?keywords={q}",
                            "indeed": f"https://www.indeed.com/jobs?q={q}",
                            "merojob": f"https://merojob.com/search/?q={q}"
                        })
                except Exception as e:
                    error = f"API Error: {e}"

    return render_template("employee.html", results=results, search_links=search_links, error=error)

if __name__ == "__main__":
    app.run(debug=True)