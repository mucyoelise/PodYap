"""Draws podcast covers as SVG with Gemini, with a simple built-in cover as backup."""

import hashlib
import logging
import os
import re
import textwrap
import uuid
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from flask import jsonify, request

from routes.podcasts import _load_podcasts, update_podcast_cover
from services.gemini_client import generate_text

logger = logging.getLogger("cover_art")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COVERS_DIR = os.path.join(BASE_DIR, "static", "covers")
PROMPT_PATH = os.path.join(BASE_DIR, "image_prompt.txt")

SVG_NS = "http://www.w3.org/2000/svg"
ALLOWED_TAGS = {
    "svg", "g", "defs", "title", "desc", "path", "rect", "circle", "ellipse",
    "line", "polyline", "polygon", "text", "tspan", "linearGradient",
    "radialGradient", "stop", "clipPath", "mask", "pattern", "use", "symbol",
    "filter", "feGaussianBlur", "feOffset", "feMerge", "feMergeNode", "feFlood",
    "feComposite", "feBlend", "feColorMatrix", "feDropShadow",
}  # fmt: skip


def generate_cover_art():
    """API endpoint to create a cover for a podcast"""
    try:
        data = request.get_json()
        podcast_id = data.get("podcast_id")
        podcast = next((p for p in _load_podcasts() if p["id"] == podcast_id), {})
        title = podcast.get("title") or "Podcast"
        style = podcast.get("format") or "podcast"
        source = data.get("script") or podcast.get("script") or data.get("prompt")

        if not source:
            return jsonify({"error": "Either 'prompt' or 'script' is required"}), 400

        try:
            svg = _draw_with_gemini(title, source)
            made_by = "gemini"
        except Exception as e:
            logger.warning(f"Using the built-in cover because Gemini failed: {e}")
            svg = _built_in_cover(title, style)
            made_by = "built-in"

        os.makedirs(COVERS_DIR, exist_ok=True)
        filename = f"{uuid.uuid4().hex}.svg"
        with open(os.path.join(COVERS_DIR, filename), "w", encoding="utf-8") as f:
            f.write(svg)

        cover_url = f"/static/covers/{filename}"
        result = {"success": True, "cover_url": cover_url, "made_by": made_by}
        if podcast_id:
            result["podcast"] = update_podcast_cover(podcast_id, cover_url)
        return jsonify(result)
    except Exception as e:
        logger.exception("Error generating cover art")
        return jsonify({"error": f"Error generating cover art: {e}"}), 500


def _draw_with_gemini(title, source):
    # Leave out the planning notes that come before the dialogue
    source = source.split("</preparation>")[-1].strip()
    with open(PROMPT_PATH, encoding="utf-8") as f:
        prompt = f.read().replace(
            "{{SCRIPT_GOES_HERE}}", f"Title: {title}\n\n{source[:3000]}"
        )
    return _clean_svg(generate_text(prompt, max_tokens=16000, fast=True))


def _clean_svg(text):
    """Return the SVG in text, keeping only drawing elements and local references"""
    match = re.search(r"<svg\b.*</svg>", text, re.DOTALL)
    if not match:
        raise ValueError("the reply contained no SVG")
    if "<!" in re.sub(r"<!--.*?-->", "", match.group(), flags=re.DOTALL):
        raise ValueError("the SVG contained a declaration")

    svg = match.group()
    if "xmlns=" not in svg.split(">", 1)[0]:
        svg = svg.replace("<svg", f'<svg xmlns="{SVG_NS}"', 1)
    root = ET.fromstring(svg)
    if root.tag != f"{{{SVG_NS}}}svg":
        raise ValueError("the reply was not an SVG")

    _clean_element(root)
    if len(root) == 0:
        raise ValueError("the SVG was empty")
    root.attrib.pop("width", None)
    root.attrib.pop("height", None)
    root.attrib.setdefault("viewBox", "0 0 800 800")
    ET.register_namespace("", SVG_NS)
    return ET.tostring(root, encoding="unicode")


def _clean_element(element):
    for name, value in list(element.attrib.items()):
        local_name = name.split("}")[-1].lower()
        remote_url = re.search(r"url\(\s*['\"]?(?!#)", value.strip(), re.IGNORECASE)
        remote_link = local_name == "href" and not value.strip().startswith("#")
        if local_name.startswith("on") or local_name == "style" or remote_url or remote_link:
            del element.attrib[name]
    for child in list(element):
        tag = child.tag.split("}")[-1]
        if child.tag != f"{{{SVG_NS}}}{tag}" or tag not in ALLOWED_TAGS:
            element.remove(child)
        else:
            _clean_element(child)


def _built_in_cover(title, style):
    hue = int(hashlib.sha256(title.encode()).hexdigest(), 16) % 360
    lines = textwrap.wrap(title, 16, max_lines=5, placeholder="...") or ["Podcast"]
    top = 420 - (len(lines) - 1) * 42
    text = "".join(
        f'<text x="400" y="{top + i * 84}" font-size="70" font-weight="bold">{escape(line)}</text>'
        for i, line in enumerate(lines)
    )
    label = {"debate": "DEBATE", "duck": "DUCK MODE"}.get(style, "PODCAST")
    return (
        f'<svg xmlns="{SVG_NS}" viewBox="0 0 800 800"><defs>'
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="hsl({hue},65%,38%)"/>'
        f'<stop offset="1" stop-color="hsl({(hue + 50) % 360},70%,20%)"/>'
        '</linearGradient></defs><rect width="800" height="800" fill="url(#bg)"/>'
        '<circle cx="680" cy="120" r="200" fill="#fff" opacity=".08"/>'
        '<circle cx="100" cy="720" r="240" fill="#fff" opacity=".06"/>'
        '<g fill="#fff" text-anchor="middle" font-family="sans-serif">'
        f'{text}<text x="400" y="730" font-size="32" opacity=".8">{label}</text></g></svg>'
    )
