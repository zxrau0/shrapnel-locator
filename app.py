# ==========================================================
#  الجسر بين الأردوينو وبرنامجي والواجهة  (ساعدني فيه Claude)
#  كل الحسابات والتصنيف تجي من ملفي shrapnel_program.py
#
#  التثبيت مرة وحدة:      python -m pip install pyserial flask
#  مع الأردوينو:          python app.py
#  تجربة بدون أردوينو:     python app.py --test
#  بعدها افتح:            http://127.0.0.1:5000
#
#  الجديد:
#  1) يفهم السطر اللي يرسله كود الأردوينو الحالي بدون ما نغيّره:
#        Sound: 650 | Movement: no | Distance: 32 cm
#  2) لو موجود ملف secrets_config.py يرفع كل سقوط على Supabase،
#     عشان الواجهة اللي على Vercel تشوفه من أي جهاز.
# ==========================================================

import glob
import json
import math
import os
import random
import re
import sys
import threading
import time
import urllib.request

import serial
from flask import Flask, jsonify, send_from_directory

import shrapnel_program   # برنامجي أنا

# ---------- إعدادات Supabase (اختيارية) ----------
# المفاتيح في ملف secrets_config.py لحاله، وهذا الملف ما ينرفع على GitHub
try:
    import secrets_config
    SUPABASE_URL = secrets_config.SUPABASE_URL.rstrip("/")
    SUPABASE_KEY = secrets_config.SUPABASE_KEY
except (ImportError, AttributeError):
    SUPABASE_URL = None
    SUPABASE_KEY = None

# ---------- نفس الأرقام اللي في كود الأردوينو ----------
SOUND_THRESHOLD = 200    # صوت أعلى من كذا = حدث
DIST_THRESHOLD = 10      # جسم أقرب من 10 سم = حدث
COOLDOWN = 3             # ثواني: الحدث الواحد ما يتسجل أكثر من مرة

ARDUINO_LINE = re.compile(r"Sound:\s*(\d+)\s*\|\s*Movement:\s*(\w+)\s*\|\s*Distance:\s*(\d+)")

events = []        # أحدث سقوط أول
lock = threading.Lock()
last_event_time = 0


# ---------- تحويل قراءات الأردوينو لقوة من 5 إلى 100 ----------

def to_strength(sound, movement, close):
    """صوت التصفيق تقريباً 600 يصير قوة 60"""
    strength = sound / 10
    if movement:
        strength = max(strength, 40)
    if close:
        strength = max(strength, 30)
    return max(5, min(100, round(strength)))


def report_from_arduino(match):
    """يحوّل سطر الأردوينو الحالي لتقرير، أو None لو ما فيه حدث"""
    global last_event_time

    sound = int(match.group(1))
    movement = match.group(2).upper() == "YES"
    distance_cm = int(match.group(3))

    loud = sound > SOUND_THRESHOLD
    close = 0 < distance_cm < DIST_THRESHOLD
    if not (loud or movement or close):
        return None

    if time.time() - last_event_time < COOLDOWN:
        return None
    last_event_time = time.time()

    strength = to_strength(sound, movement, close)
    report = shrapnel_program.make_report(0, 0, 0, strength)

    # عندنا حساس صوت واحد، فما نقدر نحدد الاتجاه (يحتاج 3 حساسات)
    report["dir"] = "غير محدد"
    report["br"] = 0

    reasons = []
    if loud:
        reasons.append("صوت عالي")
    if movement:
        reasons.append("اهتزاز")
    if close:
        reasons.append(f"جسم قريب {distance_cm} سم")
    report["reasons"] = reasons
    report["sensors"] = {"sound": sound, "movement": movement, "distance_cm": distance_cm}
    return report


# ---------- استقبال أي سطر ----------

def handle_line(line):
    """ياخذ سطر من الأردوينو، ويحسبه بدوال برنامجي، ويرسله للواجهة"""
    match = ARDUINO_LINE.search(line)
    if match:
        report = report_from_arduino(match)
    else:
        # الشكل القديم: زمن1,زمن2,زمن3,القوة
        numbers = shrapnel_program.parse_line(line)
        if numbers is None:
            return
        report = shrapnel_program.make_report(numbers[0], numbers[1], numbers[2], numbers[3])

    if report is None:
        return
    publish(report)


def publish(report):
    # إضافات تحتاجها الواجهة عشان ترسم النقطة على الخريطة
    report["id"] = int(time.time() * 1000)
    report["time"] = time.strftime("%H:%M:%S")
    report["x"] = round(report["d"] * math.sin(math.radians(report["br"])), 1)
    report["y"] = round(report["d"] * math.cos(math.radians(report["br"])), 1)

    with lock:
        events.insert(0, report)
        del events[100:]
    shrapnel_program.save_report(report)
    print(f"IMPACT  {report['dir']}  {report['d']} m  ->  {report['level_name']}")

    if SUPABASE_URL:
        threading.Thread(target=upload, args=(report,), daemon=True).start()


# ---------- الرفع على Supabase ----------

def upload(report):
    body = json.dumps({"id": report["id"], "data": report}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        SUPABASE_URL + "/rest/v1/impacts",
        data=body,
        method="POST",
        headers={
            "apikey": SUPABASE_KEY,
            "Content-Type": "application/json",
            "Prefer": "return=minimal",
        },
    )
    try:
        urllib.request.urlopen(request, timeout=10)
        print("        uploaded to Supabase")
    except Exception as error:
        print("        upload to Supabase failed:", error)


# ---------- قراءة الأردوينو ----------

def read_arduino():
    ports = [f"COM{i}" for i in range(3, 21)] \
        + glob.glob("/dev/cu.usbmodem*") + glob.glob("/dev/cu.usbserial*") \
        + glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")
    for port in ports:
        try:
            ser = serial.Serial(port, 9600, timeout=1)
            print("Connected to Arduino on", port)
            break
        except Exception:
            continue
    else:
        print("Arduino not found. Plug it in, close the Arduino Serial Monitor, or run with --test")
        return

    while True:
        try:
            line = ser.readline().decode(errors="ignore")
        except Exception:
            print("Arduino disconnected.")
            return
        if line.strip():
            handle_line(line)


def fake_arduino():
    """يطلّع حدث وهمي كل 6 ثواني: مرة بالشكل القديم ومرة بشكل الأردوينو الحالي"""
    while True:
        time.sleep(6)
        if random.random() < 0.5:
            times = [0, round(random.uniform(0.3, 3.0), 2), round(random.uniform(0.3, 3.0), 2)]
            random.shuffle(times)
            strength = random.randint(5, 100)
            handle_line(f"{times[0]},{times[1]},{times[2]},{strength}")
        else:
            sound = random.randint(250, 900)
            handle_line(f"Sound: {sound} | Movement: no | Distance: 0 cm")


# ---------- الواجهة على جهازي ----------

app = Flask(__name__)
app.json.ensure_ascii = False


@app.route("/")
def home():
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), "index.html")


@app.route("/latest")
def latest():
    with lock:
        return jsonify(events[:30])


if __name__ == "__main__":
    if SUPABASE_URL:
        print("Supabase: ON  (events will appear on the website too)")
    else:
        print("Supabase: OFF (no secrets_config.py yet - local only)")
    worker = fake_arduino if "--test" in sys.argv else read_arduino
    threading.Thread(target=worker, daemon=True).start()
    print("Open http://127.0.0.1:5000 in your browser")
    app.run(port=5000)
