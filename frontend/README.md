# Internship Scout

CPSC 481 – Artificial Intelligence  
Nour Statieh and Marinah Rubalcaba

## About the Project

Internship Scout helps students search for internships using their major,
interests, and an optional location. The backend asks an NRP-hosted LLM
to generate search terms, then uses SerpAPI to retrieve Google Jobs
postings. The LLM scores the postings and provides summaries and fit
explanations. Results are sorted from highest to lowest score.

## Files and Folders

### backend/

This folder contains the Python Flask backend.

- app.py: Handles requests from the website and connects to the
  LLM and SerpAPI. Its main functions are:
  - clean_json(): Converts the model's JSON response into Python data.
  - generate_jobs(): Generates three internship search titles.
  - fetch_internships(): Searches for postings, includes the location
    when provided, and checks for duplicates.
  - rank_internships(): Gets scores, summaries, and explanations from
    the LLM and sorts the results.
- requirements.txt: Lists the Python packages needed to run the backend.

### frontend/

This folder contains the website, built with React, Next.js, and TypeScript.

- app/page.tsx: Contains the search form and displays the results.
  It also sends requests to the backend.
- app/layout.tsx: Sets up the shared page layout.
- app/globals.css: Styles used across the website.
- app/page.module.css: Styles for the main page.
- app/favicon.ico: The browser tab icon.
- public/: Stores static files, such as images.
- package.json: Lists frontend packages and commands.
- package-lock.json: Keeps track of package versions.
- next.config.ts: Settings for Next.js.
- tsconfig.json: Settings for TypeScript.
- eslint.config.mjs: Settings for checking code style.
- README.md: Describes the project and how to run it.

The .gitignore files keep local files, such as API keys and installed
dependencies, out of the repository.

## How to Run

You need Python, Node.js with npm, and API keys for NRP and SerpAPI.

### Start the Backend

From the main project folder, run:

    cd backend
    python -m pip install -r requirements.txt

Create a .env file inside backend/ and add your keys:

    NRP_API_KEY=your_nrp_key
    SERPAPI_API_KEY=your_serpapi_key

Then run:

    python app.py

The backend runs at http://127.0.0.1:8000.

### Start the Frontend

Open another terminal from the main project folder and run:

    cd frontend
    npm install
    npm run dev

Open the address shown in the terminal, usually http://localhost:3000.
Both the frontend and backend need to stay running.

## Data

The project gets job postings through SerpAPI's Google Jobs API.
There is no separate dataset to download. The LLM is accessed through
NRP, and API keys are kept in a local .env file.