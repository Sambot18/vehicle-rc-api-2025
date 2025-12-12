from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup
from collections import OrderedDict
import re
import logging
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_caching import Cache
import os

app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False
app.config['CACHE_TYPE'] = "SimpleCache"
app.config['CACHE_DEFAULT_TIMEOUT'] = 300

cache = Cache(app)

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["30 per minute"]
)
limiter.init_app(app)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vehicle-api")

DEVELOPER_NAME = "SAM_18"
COPYRIGHT_STRING = "© SAM_18"

DESIRED_ORDER = [
    "Owner Name", "Father's Name", "Owner Serial No", "Model Name", "Maker Model",
    "Vehicle Class", "Fuel Type", "Fuel Norms", "Registration Date", "Insurance Company",
    "Insurance No", "Insurance Expiry", "Insurance Upto", "Fitness Upto", "Tax Upto",
    "PUC No", "PUC Upto", "Financier Name", "Registered RTO", "Address", "City Name", "Phone"
]

def normalize_rc(rc):
    return re.sub(r'[^A-Za-z0-9]', '', rc).upper()

def validate_rc(rc):
    return bool(rc and len(rc) >= 4 and rc.isalnum())

def get_value_from_soup(soup, label):
    try:
        span = soup.find(lambda tag: tag.name == "span" and tag.get_text(strip=True) == label)
        if span:
            parent = span.find_parent("div")
            if parent:
                p = parent.find("p")
                if p:
                    return p.get_text(strip=True)

        # fallback
        text = soup.get_text()
        if label in text:
            return None
    except:
        pass
    return None

def get_vehicle_details(rc_number):
    rc = normalize_rc(rc_number)
    url = f"https://vahanx.in/rc-search/{rc}"

    headers = {
        "User-Agent": "Mozilla/5.0 VehicleInfoBot",
        "Accept-Language": "en-US,en;q=0.9"
    }

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        return {"error": f"Network error: {e}"}

    result = {k: get_value_from_soup(soup, k) for k in DESIRED_ORDER}

    return result

@app.route("/")
def home():
    return jsonify({
        "message": "🚗 Vehicle Info API is running!",
        "developer": DEVELOPER_NAME,
        "copyright": COPYRIGHT_STRING
    })

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/lookup")
@limiter.limit("10/minute")
def lookup_vehicle():
    rc_number = request.args.get("rc", "")
    if not rc_number:
        return jsonify({"error": "Missing ?rc="}), 400

    if not validate_rc(rc_number.replace(" ", "")):
        return jsonify({"error": "Invalid RC"}), 400

    details = get_vehicle_details(rc_number)

    ordered = OrderedDict()
    for field in DESIRED_ORDER:
        ordered[field] = details.get(field)

    ordered["developer"] = DEVELOPER_NAME
    ordered["copyright"] = COPYRIGHT_STRING

    return jsonify(ordered)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)