# Arcade Code Sentinel (Free Gemini API Edition)

An AI security & code refactoring web app powered by **Flask** and the **Google GenAI Interactions API** (`gemini-4-hydrogen`), ready for free permanent deployment on **Render** using a **Google AI Studio API key** (no GCP billing or credit card required).

## Deploy Free on Render (5 Minutes)

1. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Push this `code-sentinel` folder to a GitHub repository.
3. On [Render](https://render.com), click **New → Web Service** (or **Blueprint** using `render.yaml`), connect your repository, and select the **Free** plan:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 main:app`
4. Add environment variable:
   - `GEMINI_API_KEY` = your Google AI Studio API key
5. Deploy! Your permanent live URL (`https://...onrender.com`) is ready for college demos and your portfolio.

## Run Locally

```bash
pip install -r requirements.txt
cp .env.example .env   # add your GEMINI_API_KEY inside .env
python main.py
```

Open `http://127.0.0.1:8080`.
