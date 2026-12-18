# ==========================================================
#  نظام الرصد وتحديد منطقة سقوط الشظايا
#  Shrapnel Impact & Danger-Zone Locator
#  برنامج البايثون الأساسي (يشتغل لحاله من الـ Terminal)
# ==========================================================
#  طريقة الإدخال: سطر واحد فيه 4 أرقام بينها فواصل
#      زمن الحساس 1 , زمن الحساس 2 , زمن الحساس 3 , قوة الاهتزاز
#  مثال:  0,2.1,0.95,22
#  نفس شكل السطر اللي بيرسله الأردوينو بعدين
# ==========================================================

LOG_FILE = "impacts_log.csv"


# ---------- 1) قراءة المدخلات والتحقق منها ----------

def to_number(text):
    """يحول النص لرقم عشري، ولو ما كان رقم يرجّع None"""
    try:
        return float(text)
    except ValueError:
        return None


def parse_line(line):
    """ياخذ سطر مثل "0,2.1,0.95,22" ويرجّع قائمة فيها 4 أرقام، أو None لو السطر غلط"""
    parts = line.strip().split(",")
    if len(parts) != 4:
        return None

    numbers = []
    for part in parts:
        value = to_number(part)
        if value is None:
            return None
        numbers.append(value)

    t1 = numbers[0]
    t2 = numbers[1]
    t3 = numbers[2]
    strength = numbers[3]

    # الأزمنة لازم ما تكون سالبة، والقوة لازم تكون من 5 إلى 100
    if t1 < 0 or t2 < 0 or t3 < 0:
        return None
    if strength < 5 or strength > 100:
        return None

    return numbers


# ---------- 2) تحديد الاتجاه ----------

def find_first_and_second(times):
    """يرجّع رقم الحساس اللي سمع أول، ورقم الحساس اللي سمع ثاني (1 أو 2 أو 3)"""
    first = 0
    for i in range(3):
        if times[i] < times[first]:
            first = i

    second = -1
    for i in range(3):
        if i != first:
            if second == -1 or times[i] < times[second]:
                second = i

    return [first + 1, second + 1]


def find_direction(first, second):
    """الحساس 1 شمال، الحساس 2 جنوب غرب، الحساس 3 جنوب شرق
    الشظية تكون بين أول حساسين سمعوا، وأقرب للحساس الأول"""
    if first == 1 and second == 3:
        return 30
    elif first == 3 and second == 1:
        return 90
    elif first == 3 and second == 2:
        return 150
    elif first == 2 and second == 3:
        return 210
    elif first == 2 and second == 1:
        return 270
    else:
        return 330


def direction_name(bearing):
    if bearing < 23 or bearing >= 338:
        return "شمال"
    elif bearing < 68:
        return "شمال شرق"
    elif bearing < 113:
        return "شرق"
    elif bearing < 158:
        return "جنوب شرق"
    elif bearing < 203:
        return "جنوب"
    elif bearing < 248:
        return "جنوب غرب"
    elif bearing < 293:
        return "غرب"
    else:
        return "شمال غرب"


# ---------- 3) المسافة والقوة ونوع الجسم ----------

def find_distance(strength):
    """كل ما زادت قوة الاهتزاز، كانت الشظية أقرب"""
    distance = 500 / strength
    if distance > 110:
        distance = 110
    return round(distance, 1)


def strength_name(strength):
    if strength >= 70:
        return "قوية"
    elif strength >= 30:
        return "متوسطة"
    else:
        return "ضعيفة"


def find_kind(strength):
    if strength >= 70:
        return "big"
    else:
        return "small"


def kind_name(kind):
    if kind == "big":
        return "جزء كبير من الصاروخ"
    else:
        return "شظية صغيرة"


def danger_radius(kind):
    if kind == "big":
        return 25
    else:
        return 12


# ---------- 4) تصنيف الخطر ----------

def classify(distance, kind):
    """3 = خطر شديد، 2 = خطر متوسط، 1 = تنبيه، 0 = خارج النطاق"""
    if distance < 20:
        return 3
    elif distance < 50:
        if kind == "big":
            return 3
        else:
            return 2
    elif distance < 90:
        return 1
    else:
        return 0


def level_name(level):
    if level == 3:
        return "خطر شديد"
    elif level == 2:
        return "خطر متوسط"
    elif level == 1:
        return "تنبيه"
    else:
        return "خارج النطاق"


def advice(level):
    if level == 3:
        return "ابتعد فوراً عن الجهة الخطرة ولا تلمس أي جزء. اتصل بالدفاع المدني 998."
    elif level == 2:
        return "لا تقترب من مكان السقوط ولا تصوّر من قريب. انتظر الجهات المختصة."
    elif level == 1:
        return "السقوط بعيد نسبياً. تجنّب الطريق في هذا الاتجاه."
    else:
        return "لا يوجد خطر مباشر على محيط المحطة."


# ---------- 5) تجميع التقرير ----------

def make_report(t1, t2, t3, strength):
    """يجمع كل النتائج في قاموس واحد (هذا اللي يوصل للواجهة)"""
    order = find_first_and_second([t1, t2, t3])
    bearing = find_direction(order[0], order[1])
    distance = find_distance(strength)
    kind = find_kind(strength)
    level = classify(distance, kind)
    radius = danger_radius(kind)

    report = {
        "t": [t1, t2, t3],
        "amp": strength,                      # قوة الاهتزاز كرقم
        "strength": strength_name(strength),  # وصف القوة
        "first_sensor": order[0],
        "br": bearing,
        "dir": direction_name(bearing),
        "d": distance,
        "kind": kind,
        "kind_name": kind_name(kind),
        "level": level,
        "level_name": level_name(level),
        "radius": radius,
        "safe_distance": radius + 30,
        "advice": advice(level),
    }
    return report


def print_report(report):
    print("-" * 40)
    print(f"أول حساس سمع:   الحساس {report['first_sensor']}")
    print(f"الاتجاه:        {report['dir']} ({report['br']}°)")
    print(f"المسافة:        {report['d']:.1f} م")
    print(f"القوة:          {report['amp']:.0f} ({report['strength']})")
    print(f"نوع الجسم:      {report['kind_name']}")
    print(f"مستوى الخطر:    {report['level_name']}")
    print(f"المسافة الآمنة: {report['safe_distance']} م")
    print(f"التعليمات:      {report['advice']}")
    print("-" * 40)


# ---------- 6) حفظ السجل في ملف ----------

def save_report(report):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{report['dir']},{report['d']},{report['amp']},{report['level_name']}\n")


def count_old_records():
    """يقرأ الملف ويعدّ كم سقوط محفوظ من قبل"""
    try:
        with open(LOG_FILE, encoding="utf-8") as f:
            lines = f.readlines()
        return len(lines)
    except FileNotFoundError:
        return 0


# ---------- 7) ملخص الجلسة ----------

def show_summary(reports):
    count = len(reports)
    if count == 0:
        print("ما فيه سقوط مسجّل في هذي الجلسة.")
        return

    total_distance = 0
    severe_count = 0
    closest = reports[0]

    for report in reports:
        total_distance = total_distance + report["d"]
        if report["level"] == 3:
            severe_count = severe_count + 1
        if report["d"] < closest["d"]:
            closest = report

    average = total_distance / count
    print("=" * 40)
    print("ملخص الجلسة")
    print(f"عدد السقوطات:       {count}")
    print(f"منها خطر شديد:      {severe_count}")
    print(f"متوسط المسافة:      {average:.1f} م")
    print(f"أقرب سقوط:          {closest['d']:.1f} م من جهة {closest['dir']}")
    print("=" * 40)


# ---------- 8) البرنامج الرئيسي ----------

def main():
    print("=" * 40)
    print("   نظام رصد وتحديد منطقة سقوط الشظايا")
    print("=" * 40)
    print(f"سقوطات محفوظة من قبل: {count_old_records()}")
    print("اكتب القراءات بهذا الشكل:  زمن1,زمن2,زمن3,القوة")
    print("مثال: 0,2.1,0.95,22      (للخروج اكتب q)")

    reports = []
    entry = input("\nالقراءات: ")

    while entry != "q":
        numbers = parse_line(entry)
        if numbers is None:
            print("خطأ: لازم 4 أرقام بينها فواصل، والقوة من 5 إلى 100.")
        else:
            report = make_report(numbers[0], numbers[1], numbers[2], numbers[3])
            print_report(report)
            save_report(report)
            reports.append(report)
        entry = input("\nالقراءات: ")

    show_summary(reports)
    print("تم إغلاق البرنامج.")


# هذا الشرط يخلي main() تشتغل بس لما نشغّل هذا الملف بنفسه،
# وما تشتغل لما app.py يستورد الدوال منه بـ import
if __name__ == "__main__":
    main()
