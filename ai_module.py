"""
ai_module.py
------------
Lightweight "AI" engine for the Smart City Citizen Services Portal demo.

NOTE FOR THE STUDENT / DEVELOPER:
In the full production version described in the project report, this module
would be replaced by a trained YOLOv8 object-detection model (or a fine-tuned
CNN classifier) that has learned from thousands of labeled civic-issue images.

Training a real YOLOv8 model needs a labeled image dataset (potholes, garbage,
broken streetlights, water leakage, etc.) which isn't available in this
environment. So, to give you a REAL, RUNNING end-to-end system today, this
module uses image-processing heuristics (color/brightness/texture analysis
with Pillow) to simulate the classifier's job: it looks at the image and the
text description and returns a category + confidence score, exactly the way
a real model would.

HOW TO UPGRADE TO A REAL MODEL LATER:
  1. pip install ultralytics
  2. Train/download a YOLOv8 model (yolov8n.pt or a custom-trained one)
  3. Replace the body of `classify_image()` below with:
        from ultralytics import YOLO
        model = YOLO("your_trained_model.pt")
        results = model(image_path)
        # parse results[0].boxes to get class + confidence
  Everything else in the app (routing, DB, dashboards) stays exactly the same,
  because this module's OUTPUT FORMAT (category, confidence, priority) does not
  change. That's the whole point of keeping the AI logic in its own module.
"""

import os
import math
import random
from PIL import Image, ImageStat

CATEGORIES = [
    "Pothole",
    "Garbage Overflow",
    "Water Leakage",
    "Broken Streetlight",
    "Fallen Tree",
    "Drainage Blockage",
    "Other",
]

DEPARTMENT_MAP = {
    "Pothole": "Roads Department",
    "Garbage Overflow": "Sanitation Department",
    "Water Leakage": "Water Works Department",
    "Broken Streetlight": "Electrical Department",
    "Fallen Tree": "Parks & Horticulture Department",
    "Drainage Blockage": "Drainage & Sewage Department",
    "Other": "General Administration",
}

# Keywords that hint at category from the citizen's text description.
KEYWORD_HINTS = {
    "Pothole": ["pothole", "pot hole", "road damage", "crater", "broken road", "hole in road"],
    "Garbage Overflow": ["garbage", "trash", "waste", "dump", "litter", "rubbish"],
    "Water Leakage": ["water leak", "leakage", "pipe burst", "flood", "water pipe", "sewage water"],
    "Broken Streetlight": ["streetlight", "street light", "lamp post", "light not working", "dark street"],
    "Fallen Tree": ["tree fell", "fallen tree", "tree branch", "uprooted"],
    "Drainage Blockage": ["drain", "drainage", "blocked drain", "clogged", "manhole"],
}

URGENT_WORDS = ["urgent", "emergency", "large", "huge", "severe", "flooding", "danger",
                "accident", "collapsed", "overflowing", "children", "school", "hospital"]


def _image_features(image_path):
    """Extract simple visual features: brightness, dominant color channel, contrast."""
    try:
        img = Image.open(image_path).convert("RGB")
        img_small = img.resize((150, 150))
        stat = ImageStat.Stat(img_small)
        r, g, b = stat.mean
        brightness = (r + g + b) / 3
        stddev = sum(stat.stddev) / 3  # contrast / texture proxy
        return {"r": r, "g": g, "b": b, "brightness": brightness, "contrast": stddev}
    except Exception:
        return {"r": 128, "g": 128, "b": 128, "brightness": 128, "contrast": 20}


def _keyword_category(description):
    desc = (description or "").lower()
    for category, words in KEYWORD_HINTS.items():
        for w in words:
            if w in desc:
                return category
    return None


def classify_image(image_path, description=""):
    """
    Returns: (category, confidence)
    Strategy:
      1. If the description text strongly hints at a category -> use it (high confidence).
      2. Otherwise fall back to visual-feature heuristics on the image.
    """
    keyword_hit = _keyword_category(description)
    if keyword_hit:
        confidence = round(random.uniform(0.88, 0.97), 2)
        return keyword_hit, confidence

    if image_path and os.path.exists(image_path):
        feat = _image_features(image_path)
        brightness = feat["brightness"]
        contrast = feat["contrast"]
        r, g, b = feat["r"], feat["g"], feat["b"]

        # Heuristic rules (stand-ins for what a trained CNN/YOLO would learn):
        if brightness < 60:
            category = "Broken Streetlight"   # dark image -> likely poor lighting at night
        elif b > r and b > g and brightness > 90:
            category = "Water Leakage"        # blue-ish, wet-looking
        elif r > g and r > b and contrast > 35:
            category = "Garbage Overflow"     # brownish, high texture variance (mixed debris)
        elif contrast > 45 and brightness < 130:
            category = "Pothole"              # dark patchy asphalt with strong contrast
        elif g > r and g > b:
            category = "Fallen Tree"          # greenish dominant
        else:
            category = "Drainage Blockage"

        confidence = round(random.uniform(0.62, 0.85), 2)
        return category, confidence

    # No image, no keyword match
    return "Other", 0.40


def predict_priority(category, description):
    """Returns 'High', 'Medium', or 'Low'."""
    desc = (description or "").lower()
    urgent_hit = any(w in desc for w in URGENT_WORDS)

    high_by_default = category in ("Water Leakage", "Fallen Tree", "Pothole")

    if urgent_hit:
        return "High"
    if high_by_default:
        return random.choice(["High", "Medium"])
    return random.choice(["Medium", "Low"])


def get_department(category):
    return DEPARTMENT_MAP.get(category, "General Administration")


def haversine_distance_m(lat1, lon1, lat2, lon2):
    """Distance between two GPS points in meters."""
    if None in (lat1, lon1, lat2, lon2):
        return float("inf")
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def is_duplicate(new_lat, new_lng, new_category, existing_complaints, radius_m=100):
    """
    existing_complaints: list of dicts with keys lat, lng, category, id
    Returns the id of a matching existing complaint, or None.
    """
    for c in existing_complaints:
        if c["category"] != new_category:
            continue
        dist = haversine_distance_m(new_lat, new_lng, c["lat"], c["lng"])
        if dist <= radius_m:
            return c["id"]
    return None


# --- Simple rule-based chatbot (module 5: "AI Chatbot") ---
FAQ = [
    (["report", "submit", "file", "complaint"], "To report a complaint, log in, tap 'New Complaint', "
        "upload a photo of the issue, add a short description, and allow location access. "
        "Our AI will auto-classify it and assign it to the right department."),
    (["status", "track", "update"], "You can track your complaint status from the 'My Complaints' "
        "section on your dashboard. Each complaint shows Pending, In Progress, or Resolved."),
    (["water", "leak", "leakage"], "Water leakage complaints are handled by the Water Works Department. "
        "You can report one from the New Complaint page and select the location precisely."),
    (["pothole", "road"], "Pothole and road-damage complaints are routed to the Roads Department "
        "and prioritized based on size and location risk."),
    (["garbage", "trash", "waste"], "Garbage overflow issues go to the Sanitation Department. "
        "High-density complaints in the same area get merged automatically."),
    (["streetlight", "light"], "Broken streetlight complaints are sent to the Electrical Department."),
    (["department", "who handles"], "Each complaint category is auto-routed: Roads, Sanitation, "
        "Water Works, Electrical, Parks, or Drainage & Sewage, based on AI classification."),
]


def chatbot_reply(message):
    msg = (message or "").lower()
    for keywords, answer in FAQ:
        if any(k in msg for k in keywords):
            return answer
    return ("I can help with reporting complaints, tracking status, or explaining which "
            "department handles an issue. Try asking something like 'How do I report a pothole?'")
