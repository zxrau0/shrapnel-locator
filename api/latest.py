# ==========================================================
#  هذا الملف يشتغل على Vercel (مو على جهازي)
#  الواجهة تطلب /latest، وهذا الملف يجيب آخر السقوطات من Supabase
#  المفاتيح تنحط في إعدادات Vercel (Environment Variables):
#      SUPABASE_URL  و  SUPABASE_KEY
# ==========================================================

import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler


def get_latest():
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_KEY", "")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL or SUPABASE_KEY is missing in Vercel settings")

    request = urllib.request.Request(
        url + "/rest/v1/impacts?select=data&order=id.desc&limit=30",
        headers={"apikey": key},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        rows = json.loads(response.read().decode("utf-8"))
    return [row["data"] for row in rows]


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            body = get_latest()
            status = 200
        except Exception as error:
            body = {"error": str(error)}
            status = 500

        out = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(out)
