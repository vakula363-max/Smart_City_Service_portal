# AI-Powered Smart City Citizen Services Portal — Working Prototype

This is a **fully functional working model** of the project, ready to run locally
and demo for evaluations, hackathons, or placement interviews.

## What's included

- **Backend**: Flask REST API + SQLite database (`backend/`)
- **AI Module**: Image + text based classification, priority prediction, duplicate
  detection, and a rule-based chatbot (`backend/ai_module.py`)
- **Frontend**: Plain HTML/CSS/JS portal for Citizens, Officers, and Admin
  (`frontend/`) — no build tools required, just open in a browser
- Pre-seeded demo accounts (admin, 4 department officers, 1 citizen)

## ⚠️ About the "AI" in this prototype

Training a real YOLOv8 object-detection model needs a labeled dataset of
thousands of pothole/garbage/streetlight images, which isn't something that
can be produced instantly. So this working model uses an **image + keyword
heuristic engine** (`backend/ai_module.py`) that mimics exactly what a trained
model would do — it takes an image, analyzes it, and returns a category,
confidence score, and priority. The API contract is identical to what a real
YOLOv8 model would return, so you can swap in a real trained model later
without changing anything else in the app. Instructions for that upgrade are
in the comments at the top of `ai_module.py`.

## How to run it

### 1. Backend (Flask API)

```bash
cd backend
pip install -r requirements.txt
python app.py
```

The API server starts at **http://localhost:5000**. The SQLite database
(`smart_city.db`) and demo accounts are created automatically on first run.

### 2. Frontend

No build step needed. Just open `frontend/index.html` directly in your
browser (double-click it, or right-click → Open with Browser).

> If your browser blocks local file requests, instead run a tiny local
> server from the `frontend` folder:
> ```bash
> cd frontend
> python -m http.server 8080
> ```
> Then visit **http://localhost:8080**

Keep the Flask backend running in a separate terminal while you use the site.

## Demo Accounts (password for all: `password123`)

| Role      | Email                        | Department          |
|-----------|-------------------------------|----------------------|
| Admin     | admin@smartcity.gov          | —                    |
| Officer   | roads@smartcity.gov          | Roads Department     |
| Officer   | sanitation@smartcity.gov     | Sanitation Department|
| Officer   | water@smartcity.gov          | Water Works Department |
| Officer   | electrical@smartcity.gov     | Electrical Department|
| Citizen   | citizen@smartcity.gov        | —                    |

You can also register a brand-new citizen account from the Register page.

## Walkthrough

1. **Login as a citizen** → click "New Complaint" → upload any photo, add a
   description (try mentioning "pothole", "garbage", "water leak", etc. — the
   AI will pick up on those keywords, or it will analyze the image itself),
   capture your location, and submit.
2. The AI instantly classifies the issue, predicts priority, and routes it to
   the correct department — shown immediately on screen.
3. **Login as the matching officer** (e.g. `roads@smartcity.gov` for a
   pothole) to see the complaint appear on their dashboard, and update its
   status (Pending → In Progress → Resolved).
4. **Login as admin** (`admin@smartcity.gov`) to see live analytics: totals,
   breakdowns by department/category/priority/status, and average resolution
   time.
5. Try the **chatbot** widget (bottom-right corner) on any page — ask it
   things like "how do I report a complaint" or "which department handles
   water leaks".

## Project Structure

```
smart_city_portal/
├── backend/
│   ├── app.py            # Flask API routes
│   ├── ai_module.py       # AI classification / priority / duplicate detection / chatbot
│   ├── database.py        # SQLite schema + seed data
│   ├── requirements.txt
│   └── uploads/           # uploaded complaint photos
└── frontend/
    ├── index.html          # landing page
    ├── register.html / login.html
    ├── submit_complaint.html   # citizen: report an issue
    ├── citizen_dashboard.html  # citizen: track complaints
    ├── officer_dashboard.html  # officer: manage assigned complaints
    ├── admin_dashboard.html    # admin: analytics dashboard
    ├── common.js           # shared JS (auth, API calls, chatbot widget)
    └── style.css
```

## Upgrading to production

- Swap SQLite for MySQL/PostgreSQL (schema in `database.py` is standard SQL
  and translates directly).
- Replace `ai_module.classify_image()` with a real trained YOLOv8 model
  (see comments in that file).
- Add JWT-based auth instead of the simplified localStorage session used here.
- Add Google Maps API for live location picking and Firebase Cloud Messaging
  for push notifications (currently notifications are stored in-app only).
- Containerize with Docker and deploy to AWS/Azure/Render as described in the
  original project plan.
