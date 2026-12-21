import json
from urllib.parse import urlencode

from urllib.parse import urljoin

from bs4 import BeautifulSoup
from flask import Flask, jsonify, request, render_template_string
from pyodide.ffi import run_sync, to_js
from js import fetch
from workers import wsgi

app = Flask(__name__)

BACKEND_API = "http://supabase-sorce-qdlqy0-838649-80-225-241-163.sslip.io/api/extract"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/154.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def normalize_url(base_url, value):
    if not value:
        return None
    value = str(value).strip()
    if not value or value.lower().startswith(
        ("javascript:", "mailto:", "tel:", "data:", "blob:", "#")
    ):
        return None
    try:
        result = urljoin(base_url, value)
        return result if result.startswith(("http://", "https://")) else None
    except Exception:
        return None


def extract_urls(page_url, html):
    soup = BeautifulSoup(html, "html.parser")
    urls = set()
    attributes = [
        ("a", "href"), ("link", "href"), ("script", "src"),
        ("img", "src"), ("video", "src"), ("audio", "src"),
        ("source", "src"), ("iframe", "src"), ("embed", "src"),
        ("object", "data"), ("form", "action"), ("track", "src"),
        ("input", "src"),
    ]
    for tag_name, attribute in attributes:
        for tag in soup.find_all(tag_name):
            url = normalize_url(page_url, tag.get(attribute))
            if url:
                urls.add(url)

    for tag in soup.find_all(attrs={"srcset": True}):
        for item in tag.get("srcset", "").split(","):
            value = item.strip().split()
            if value:
                url = normalize_url(page_url, value[0])
                if url:
                    urls.add(url)

    for tag in soup.find_all(True):
        for attribute, value in tag.attrs.items():
            if not attribute.startswith("data-") or not isinstance(value, str):
                continue
            url = normalize_url(page_url, value)
            if url:
                urls.add(url)
            for found in re.findall(r'https?://[^\s"\'<>]+', value):
                found = found.rstrip("),]}")
                if found.startswith(("http://", "https://")):
                    urls.add(found)

    for found in re.findall(r'https?://[^\s"\'<>\\]+', html):
        found = found.rstrip("),];}")
        if found.startswith(("http://", "https://")):
            urls.add(found)
    return sorted(urls)


@app.route("/", methods=["GET"])
def home():
    return render_template_string("""
<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>URL Extractor API</title>
<style>
body{font-family:Arial,sans-serif;max-width:900px;margin:50px auto;padding:20px}
input{box-sizing:border-box;width:75%;padding:12px;font-size:16px}
button{padding:12px 20px;font-size:16px;cursor:pointer}
pre{background:#f4f4f4;padding:20px;overflow-x:auto;white-space:pre-wrap;word-break:break-word}
</style></head><body>
<h1>URL Extractor</h1><p>Enter a webpage URL and extract URLs found inside its HTML source.</p>
<input id="url" type="url" placeholder="https://example.com/page">
<button onclick="extractUrls()">Extract</button><h2>Result</h2><pre id="result">Waiting...</pre>
<script>
async function extractUrls(){
 const url=document.getElementById("url").value.trim();
 if(!url){alert("Enter a URL");return;}
 document.getElementById("result").textContent="Extracting...";
 try{
  const response=await fetch("/api/extract?url="+encodeURIComponent(url));
  const data=await response.json();
  document.getElementById("result").textContent=JSON.stringify(data,null,2);
 }catch(error){document.getElementById("result").textContent="Error: "+error.message;}
}
</script></body></html>
""")


@app.route("/api/extract", methods=["GET"])
def api_extract():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"success": False, "error": "Missing url parameter"}), 400
    if not url.startswith(("http://", "https://")):
        return jsonify({"success": False, "error": "URL must start with http:// or https://"}), 400

    # Cloudflare is a proxy only: the SSLIP Flask server fetches the target page
    # and performs extraction, so all deployments use the same fetching backend.
    try:
        backend_url = BACKEND_API + "?" + urlencode({"url": url})
        options = to_js({
            "headers": {"Accept": "application/json"},
            "redirect": "follow",
        })
        response = run_sync(fetch(backend_url, options))
        status_code = int(response.status)
        body = str(run_sync(response.text()))

        try:
            payload = json.loads(body)
        except Exception:
            return jsonify({
                "success": False,
                "error": "Extractor backend returned a non-JSON response",
                "backend_status": status_code,
                "backend_response": body[:1000],
            }), 502

        if not isinstance(payload, dict):
            return jsonify({
                "success": False,
                "error": "Extractor backend returned an unexpected JSON format",
            }), 502

        # Preserve the backend's extraction result and response fields.
        if not response.ok:
            return jsonify(payload), status_code if 400 <= status_code <= 599 else 502
        return jsonify(payload), 200

    except Exception as exc:
        return jsonify({
            "success": False,
            "error": "Could not reach the SSLIP extractor backend",
            "details": str(exc),
            "backend": BACKEND_API,
        }), 502


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


Default = wsgi.entrypoint(app)
