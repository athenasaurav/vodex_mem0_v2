"""
Vodex Mem0 MVP v2 — Random Variable Generator
=================================================
Generates realistic random values for any {variable} found in prompts.
Works with both Arabic and English prompts.
No hardcoding of variable names — uses pattern matching + fallback.
"""

import random
import uuid
from datetime import datetime, timedelta
from typing import Dict, List

# ---------------------------------------------------------------------------
# Name pools
# ---------------------------------------------------------------------------

ARABIC_FIRST_NAMES = [
    "محمد", "أحمد", "عبدالله", "فهد", "سعود", "خالد", "نواف", "تركي",
    "سلطان", "عمر", "يوسف", "إبراهيم", "عبدالرحمن", "بندر", "ماجد",
    "فاطمة", "نورة", "سارة", "ريم", "هند", "لمياء", "منال", "أمل",
    "دانة", "لينا", "مريم", "عائشة", "جواهر", "العنود", "مها",
]

ARABIC_LAST_NAMES = [
    "العتيبي", "الشمري", "القحطاني", "الدوسري", "الحربي", "المطيري",
    "الغامدي", "الزهراني", "السبيعي", "العنزي", "الشهري", "البلوي",
    "الرشيدي", "المالكي", "الجهني", "السلمي", "العمري", "الأحمدي",
]

ENGLISH_FIRST_NAMES = [
    "Mohammed", "Ahmed", "Abdullah", "Fahad", "Saud", "Khalid", "Nawaf",
    "Omar", "Youssef", "Ibrahim", "Sultan", "Turki", "Bandar", "Majed",
    "Fatima", "Noura", "Sarah", "Reem", "Hind", "Layla", "Manal", "Amal",
    "Dana", "Lina", "Maryam", "Aisha", "Jawaher", "Maha", "Dalal",
]

ENGLISH_LAST_NAMES = [
    "Al-Otaibi", "Al-Shammari", "Al-Qahtani", "Al-Dosari", "Al-Harbi",
    "Al-Mutairi", "Al-Ghamdi", "Al-Zahrani", "Al-Subaie", "Al-Anazi",
    "Al-Shahri", "Al-Balawi", "Al-Rashidi", "Al-Maliki", "Al-Juhani",
]

MERCHANTS = [
    "نون", "نمشي", "جرير", "اكسترا", "أمازون", "شي إن", "زارا",
    "Noon", "Namshi", "Jarir", "eXtra", "Amazon", "SHEIN", "Zara",
    "H&M", "IKEA", "Sephora", "Nike", "Adidas", "Apple Store",
]

ARABIC_AMOUNTS = [
    "خمسمية", "ألف", "ألف وخمسمية", "ألفين", "ألفين وخمسمية",
    "ثلاثة آلاف", "أربعة آلاف", "خمسة آلاف", "ستة آلاف", "سبعة آلاف",
    "ثمانية آلاف", "تسعة آلاف", "عشرة آلاف", "اثنعش ألف", "خمسطعش ألف",
]

ENGLISH_AMOUNTS = [
    "five hundred", "seven hundred and fifty", "one thousand",
    "one thousand two hundred", "one thousand five hundred",
    "two thousand", "two thousand five hundred", "three thousand",
    "four thousand", "five thousand", "seven thousand five hundred",
    "ten thousand", "twelve thousand", "fifteen thousand",
]

PHONE_PREFIXES = ["+966", "+971", "+973", "+965", "+968"]


# ---------------------------------------------------------------------------
# Generator logic
# ---------------------------------------------------------------------------

def _random_date_arabic(start_days_ago: int = 180, end_days_ago: int = 10) -> str:
    """Generate a random date in Arabic words."""
    months_ar = [
        "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
        "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
    ]
    days_ar = [
        "الأول", "الثاني", "الثالث", "الرابع", "الخامس",
        "السادس", "السابع", "الثامن", "التاسع", "العاشر",
        "الحادي عشر", "الثاني عشر", "الثالث عشر", "الرابع عشر", "الخامس عشر",
        "السادس عشر", "السابع عشر", "الثامن عشر", "التاسع عشر", "العشرين",
        "الحادي والعشرين", "الثاني والعشرين", "الثالث والعشرين", "الرابع والعشرين",
        "الخامس والعشرين", "السادس والعشرين", "السابع والعشرين", "الثامن والعشرين",
        "التاسع والعشرين", "الثلاثين", "الحادي والثلاثين",
    ]
    d = datetime.now() - timedelta(days=random.randint(end_days_ago, start_days_ago))
    return f"{days_ar[d.day - 1]} من {months_ar[d.month - 1]}"


def _random_date_english(start_days_ago: int = 180, end_days_ago: int = 10) -> str:
    d = datetime.now() - timedelta(days=random.randint(end_days_ago, start_days_ago))
    return d.strftime("%B %d").replace(" 0", " ")


def _random_future_date_arabic(max_days: int = 30) -> str:
    months_ar = [
        "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
        "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
    ]
    days_ar = [
        "الأول", "الثاني", "الثالث", "الرابع", "الخامس",
        "السادس", "السابع", "الثامن", "التاسع", "العاشر",
        "الحادي عشر", "الثاني عشر", "الثالث عشر", "الرابع عشر", "الخامس عشر",
        "السادس عشر", "السابع عشر", "الثامن عشر", "التاسع عشر", "العشرين",
        "الحادي والعشرين", "الثاني والعشرين", "الثالث والعشرين", "الرابع والعشرين",
        "الخامس والعشرين", "السادس والعشرين", "السابع والعشرين", "الثامن والعشرين",
        "التاسع والعشرين", "الثلاثين", "الحادي والثلاثين",
    ]
    d = datetime.now() + timedelta(days=random.randint(1, max_days))
    return f"{days_ar[d.day - 1]} من {months_ar[d.month - 1]}"


def _random_future_date_english(max_days: int = 30) -> str:
    d = datetime.now() + timedelta(days=random.randint(1, max_days))
    return d.strftime("%B %d").replace(" 0", " ")


def _end_of_month_arabic() -> str:
    months_ar = [
        "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
        "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
    ]
    import calendar
    today = datetime.now()
    last_day = calendar.monthrange(today.year, today.month)[1]
    return f"{last_day} من {months_ar[today.month - 1]}"


def _end_of_month_english() -> str:
    import calendar
    today = datetime.now()
    last_day = calendar.monthrange(today.year, today.month)[1]
    d = today.replace(day=last_day)
    return d.strftime("%B %d")


# ---------------------------------------------------------------------------
# Main generator: maps variable names → random values
# ---------------------------------------------------------------------------

# Pattern-based variable mapping (case-insensitive matching)
# Each entry: (list_of_patterns, generator_function_for_arabic, generator_function_for_english)
# The generator receives language hint and returns a value.

def generate_variables(variable_names: List[str], language: str = "arabic") -> Dict[str, str]:
    """
    Generate random realistic values for a list of variable names.
    
    Works with ANY variable name by pattern matching:
    - Names: FirstName, LastName, name, customer_name, etc.
    - Amounts: amount, balance, total, outstanding, etc.
    - Dates: DueDate, PurchaseDate, PTPDate, date, etc.
    - Merchants: Merchant, store, shop, etc.
    - Phone: phone, mobile, caller_id, etc.
    - Anything else: generates a sensible fallback.
    
    Args:
        variable_names: List of variable names from the prompt template
        language: "arabic" or "english" (affects name/date/amount format)
        
    Returns:
        Dict mapping variable_name → generated_value
    """
    is_arabic = language.lower() in ("arabic", "ar", "bilingual")
    values = {}
    
    # Pre-pick a consistent identity for this generation
    if is_arabic:
        first = random.choice(ARABIC_FIRST_NAMES)
        last = random.choice(ARABIC_LAST_NAMES)
        amount = random.choice(ARABIC_AMOUNTS)
    else:
        first = random.choice(ENGLISH_FIRST_NAMES)
        last = random.choice(ENGLISH_LAST_NAMES)
        amount = random.choice(ENGLISH_AMOUNTS)
    
    merchant = random.choice(MERCHANTS)
    phone = f"{random.choice(PHONE_PREFIXES)}5{random.randint(10000000, 99999999)}"
    
    for var in variable_names:
        vl = var.lower()
        
        # --- Names ---
        if vl in ("firstname", "first_name", "fname", "اسم"):
            values[var] = first
        elif vl in ("lastname", "last_name", "lname", "اسم_العائلة"):
            values[var] = last
        elif vl in ("name", "customer_name", "customername", "fullname", "full_name"):
            values[var] = f"{first} {last}"
            
        # --- Amounts ---
        elif any(kw in vl for kw in ("amount", "balance", "total", "outstanding", "مبلغ", "رصيد")):
            values[var] = amount
            
        # --- Dates (past) ---
        elif any(kw in vl for kw in ("duedate", "due_date", "تاريخ_الاستحقاق")):
            values[var] = _random_date_arabic(90, 10) if is_arabic else _random_date_english(90, 10)
        elif any(kw in vl for kw in ("purchasedate", "purchase_date", "تاريخ_الشراء")):
            values[var] = _random_date_arabic(365, 90) if is_arabic else _random_date_english(365, 90)
            
        # --- Dates (future) ---
        elif any(kw in vl for kw in ("ptpdate", "ptp_date", "promise_date", "payment_date")):
            values[var] = _random_future_date_arabic(14) if is_arabic else _random_future_date_english(14)
        elif vl in ("end_of_month", "endofmonth", "eom"):
            values[var] = _end_of_month_arabic() if is_arabic else _end_of_month_english()
            
        # --- Today ---
        elif vl in ("today", "current_date", "اليوم"):
            values[var] = datetime.now().strftime("%Y-%m-%d")
            
        # --- Merchant ---
        elif any(kw in vl for kw in ("merchant", "store", "shop", "vendor", "متجر", "تاجر")):
            values[var] = merchant
            
        # --- Phone ---
        elif any(kw in vl for kw in ("phone", "mobile", "caller", "هاتف", "جوال")):
            values[var] = phone
            
        # --- Timezone ---
        elif any(kw in vl for kw in ("timezone", "time_zone", "tz")):
            values[var] = "Asia/Riyadh"
            
        # --- Reference / ID ---
        elif any(kw in vl for kw in ("ref", "reference", "account", "id", "number", "رقم")):
            values[var] = f"REF-{random.randint(100000, 999999)}"
            
        # --- Email ---
        elif any(kw in vl for kw in ("email", "بريد")):
            values[var] = f"{first.lower()}.{last.lower()}@example.com".replace(" ", "")
            
        # --- Company / Client ---
        elif any(kw in vl for kw in ("company", "client", "شركة", "عميل")):
            values[var] = random.choice(["تمارا", "تابي", "كلير قريد", "Tamara", "Tabby", "ClearGrid"])
            
        # --- Callback number ---
        elif any(kw in vl for kw in ("callback", "helpline", "support")):
            values[var] = "800-880-0011"
            
        # --- Fallback: generate a placeholder ---
        else:
            values[var] = f"[{var}]"
            
    # Always add caller_id for Mem0 scoping
    if "caller_id" not in values:
        values["caller_id"] = phone
    
    return values


def generate_caller_id() -> str:
    """Generate a random phone number for use as caller_id."""
    return f"{random.choice(PHONE_PREFIXES)}5{random.randint(10000000, 99999999)}"
