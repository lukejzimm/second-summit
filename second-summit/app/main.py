"""Second Summit Outfitters: a read-only storefront and insights dashboard."""
import logging
from collections import Counter
from urllib.parse import quote, urlsplit

import psycopg
from flask import Flask, abort, jsonify, render_template, request, url_for

from . import config, db

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

app = Flask(__name__)
CONDITIONS = ["Like New", "Excellent", "Good", "Fair"]


def image_url(ref):
    """Turn a MongoDB image reference into a URL.

    A full https URL is used as is. A plain blob name such as GEAR-001.jpg is
    appended to IMAGE_BASE_URL (your Blob Storage container).
    """
    if isinstance(ref, str) and ref:
        if ref.startswith("https://"):
            return ref
        if config.IMAGE_BASE_URL:
            return f"{config.IMAGE_BASE_URL}/{quote(ref)}"
    return url_for("static", filename="no-image.svg")


def combine(items):
    """Merge PostgreSQL rows with their MongoDB profiles by item_id."""
    found = db.profiles([row["item_id"] for row in items]) if items else {}
    merged = []
    for row in items:
        profile = (found or {}).get(row["item_id"], {})
        images = [image_url(ref) for ref in profile.get("images", [])]
        merged.append({
            **row,
            "title": profile.get("title") or row["name"],
            "profile": profile,
            "images": images or [image_url(None)],
        })
    return merged, found is None


@app.context_processor
def site_info():
    return {"host_label": config.HOST_LABEL, "app_version": config.APP_VERSION}


@app.after_request
def security_headers(response):
    image_sources = ["'self'", "https://placehold.co"]
    if config.IMAGE_BASE_URL:
        parts = urlsplit(config.IMAGE_BASE_URL)
        image_sources.append(f"{parts.scheme}://{parts.netloc}")
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        f"img-src {' '.join(image_sources)}; "
        "object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/")
def home():
    items, degraded = combine(db.featured_items())
    return render_template("home.html", items=items, degraded=degraded)


@app.get("/shop")
def shop():
    text = request.args.get("q", "").replace("\x00", "").strip()[:80]
    category_id = request.args.get("category", type=int)
    if category_id is not None and not 0 < category_id < 2**31:
        category_id = None
    include_sold = request.args.get("sold") == "1"
    items, degraded = combine(db.search_items(text, category_id, include_sold))
    return render_template(
        "shop.html", items=items, degraded=degraded,
        categories=db.categories(), q=text,
        category_id=category_id, include_sold=include_sold,
    )


@app.get("/items/<item_id>")
def item_detail(item_id):
    if len(item_id) > 40 or "\x00" in item_id:
        abort(404)
    row = db.get_item(item_id)
    if row is None:
        abort(404)
    items, degraded = combine([row])
    return render_template("item.html", item=items[0], degraded=degraded)


@app.get("/insights")
def insights():
    data = db.insights()
    found = db.profiles(data["available_ids"])
    conditions = None
    if found is not None:
        counts = Counter(p.get("condition") for p in found.values())
        conditions = [{"label": c, "value": counts.get(c, 0)} for c in CONDITIONS]
    weekly = [
        {"label": f"Week of {w['week']:%b} {w['week'].day}",
         "value": float(w["revenue"]), "units": w["units"]}
        for w in data["weekly"]
    ]
    return render_template("insights.html", data=data,
                           conditions=conditions, weekly=weekly)


@app.get("/about")
def about():
    return render_template("about.html")


@app.get("/healthz")
def liveness():
    """Is the web process running? Does not touch the databases."""
    return jsonify(status="ok")


@app.get("/health")
def readiness():
    """Can the web app reach both databases?"""
    postgres_ok = db.check_postgres()
    mongo_ok = db.check_mongo()
    healthy = postgres_ok and mongo_ok
    return jsonify(
        status="ok" if healthy else "degraded",
        postgres="ok" if postgres_ok else "unreachable",
        mongodb="ok" if mongo_ok else "unreachable",
        host=config.HOST_LABEL,
        version=config.APP_VERSION,
    ), 200 if healthy else 503


@app.errorhandler(404)
def not_found(_):
    return render_template(
        "message.html", heading="Page not found",
        message="That page or item does not exist."), 404


@app.errorhandler(psycopg.Error)
def database_down(err):
    log.error("PostgreSQL request failed: %s: %s", type(err).__name__, err)
    return render_template(
        "message.html", heading="Inventory is temporarily unavailable",
        message="We could not reach the inventory database. Please try again shortly."), 503
