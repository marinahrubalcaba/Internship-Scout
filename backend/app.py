import os
import json
import requests
from dotenv import load_dotenv
from openai import OpenAI
from flask import Flask, request, jsonify
from flask_cors import CORS
import re
import time

# load api keys from .env 
load_dotenv()

# initlialize Flask
app = Flask(__name__)
CORS(app)

# initialize NRP API client and set model
api_key = os.environ.get("NRP_API_KEY", "")
client = OpenAI(
    api_key=api_key,
    base_url="https://ellm.nrp-nautilus.io/v1",
    timeout=30.0
)
title_model = "qwen3-small"
rank_model = "qwen3-small" # if ranking is too slow switch to "qwen3-mini" or "deepseek-v4-flash" or "gpt-oss"

#function to clean the raw JSON input
def clean_json(raw_json):
    text = (raw_json or "").strip()
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    return json.loads(text)

max_jobs = 10
max_description_length = 300

#first prompt to generate 3 internship job titles based on the user's major and interests
def generate_jobs(major, interests):
    system_prompt = (
        "You are an internship scout finding internship job titles for a student.\n"
        "Generate a list of internship job titles based on the student's major and interests.\n"
        "Output the job titles in raw JSON ONLY."
        "Use ONLY the format: [\"job title 1\", \"job title 2\", \"job title 3\"]"
        "Use short, common internship titles suitable for a job search. Avoid combining every interest into each title or adding descriptive subtitles.\n"
    )

    user_prompt = (
        f"Student majoring in {major} with interests in {', '.join(interests)}." 
        f"Generate 3 internship job titles that align with the student's major and interests."
    )

    response = client.chat.completions.create(
        model=title_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.0,
    )

    jobs = clean_json(response.choices[0].message.content)
    return jobs

# Get internship postings from SerpAPI using the job titles from the first AI prompt.
def fetch_internships(job_titles, location=""):
    serpapi_key = os.getenv("SERPAPI_API_KEY")
    if not serpapi_key:
        raise RuntimeError("SERPAPI_API_KEY is missing from .env.")

    internships = []
    seen_jobs = set()

    for job_title in job_titles:
        search_params = {
            "engine": "google_jobs",
            "q": job_title,
            "api_key": serpapi_key,
        }

        if location:
            search_params["location"] = location

        try:
            response = requests.get(
                "https://serpapi.com/search.json",
                params =search_params,
                timeout=60,
            )
        except requests.RequestException as e:
            raise RuntimeError(
                f"SerpAPI request failed: {type(e).__name__}"
            )from None

        if response.status_code != 200:
            raise RuntimeError(
                    f"SerpAPI search failed with status {response.status_code}: "
                    f"{response.json().get('error', 'No details returned')}"     
                      )

        search_data = response.json()
        print("SEARCH TERM:", job_title)
        print("SERPAPI ERROR:", search_data.get("error"))
        print("JOBS RETURNED:", len(search_data.get("jobs_results", [])))

        for job in search_data.get("jobs_results", []):
            apply_options = job.get("apply_options") or []
            link = apply_options[0].get("link") if apply_options else None

            job_key = job.get("job_id") or link
            if job_key:
                if job_key in seen_jobs:
                    continue
                seen_jobs.add(job_key)

            internships.append({
                "id": len(internships) + 1,
                "title": job.get("title", ""),
                "company": job.get("company_name", ""),
                "location": job.get("location", ""),
                "description": job.get("description", ""),
                "link": link,
            })

    return internships



# second prompt to rank the generated internships based on the user's major and interests
def rank_internships(job_posts, major, interests):
    if not job_posts:
        return []

    system_prompt = (
        "You are an internship scout ranking internships for a student.\n"
        "Score each internship from 0 to 100 based on how well it aligns with the student's major and interests.\n"
        "Prioritize the role's actual duties and required fields of study over the company's industry or service.\n"
        "Use 80-100 for strong direct matches, 50-79 for partially relevant roles, and 0-49 for weak unrelated matches.\n"
        "If the role explicitly requires a different field of study, score it below 50 even if the company relates to an interest.\n"
        "Provide a professional, yet straightforward, summary of the role based on the job description in max 50 words.\n"
        "Explain the actual fit in 1 specific sentence, including any mismatch in duties or required field of study. Do not force a positive connection or invent qualifications the student has not provided.\n"
        "Output the rankings in raw JSON ONLY. No additional text. The format is:\n"
        "[\n"
        "  {\"id\": 1, \"score\": 85,\"summary\": \"up to max 100 words overview...\", \"explanation\": \"relevant to major and interests because the day to day duties align with...\"}\n"
        "]"
    )

    candidates = job_posts[:max_jobs]
    compact_candidates = [
        {
            "id": job.get("id"),
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "description": (job.get("description") or "")[:max_description_length]
        }
        for job in candidates
    ]
    user_prompt = (
        f"Student majoring in {major} with interests in {', '.join(interests)}."
        f"Rank the following internships based on their relevance to the student's major and interests: {json.dumps(compact_candidates)}"
    )

    response = client.chat.completions.create(
        model=rank_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.0,
    )
    rankings = clean_json(response.choices[0].message.content)

    # attach the rankings to the original job posts
    rankings_map = {str(item.get("id")): item for item in rankings}
    for job in candidates:
        matched = rankings_map.get(str(job.get("id")), {})
        job["score"] = int(matched.get("score", 0))
        job["summary"] = matched.get("summary", "No job summary available.")
        if matched.get("summary"):
            job["description"] = matched.get("summary", "No job summary available.")
        job["explanation"] = matched.get("explanation", "Good match based on your major and interests.")

    candidates.sort(key=lambda x: x.get("score", 0), reverse=True)
    return candidates

# flask endpoint to handle the POST request from the frontend
@app.route("/InternshipScout", methods=["POST"])
def internship_scout():
    data = request.get_json(silent=True) or {}
    major = data.get("major")
    interests = data.get("interests", [])
    location = (data.get("location") or "").strip()

    if not major or not interests:
        return jsonify({"error": "Major and interests are required."}), 400

    try:
       
        # generate internship job titles to search for based on the user's major and interests
        t0 = time.perf_counter()
        internship_titles = generate_jobs(major, interests)
        t1 = time.perf_counter()
        print(f"TIMING generate_jobs: {t1 - t0:.2f}s")
       
        # fetch the internships from SERP API based on the generated job titles
        internship_listings = fetch_internships(internship_titles, location)
        t2 = time.perf_counter()
        print(f"TIMING fetch_internships: {t2 - t1:.2f}s (total unique: {len(internship_listings)})")

        # rank the generated internships
        print("\nTOP FIVE BEFORE RANKING:")
        for job in internship_listings[:5]:
            print(job.get("title"))

        ranked_results = rank_internships(internship_listings, major, interests)
        t3 = time.perf_counter()
        print(f"TIMING rank_internships: {t3 - t2:.2f}s")

        print("\nTOP FIVE AFTER RANKING:")
        for job in ranked_results[:5]:
            print(job.get("title"))
        return jsonify({
            "search_terms" : {"job_titles": internship_titles}, 
            "results" : ranked_results
        })
    
    except Exception as e:
        print("SEARCH ERROR:", str(e))
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
