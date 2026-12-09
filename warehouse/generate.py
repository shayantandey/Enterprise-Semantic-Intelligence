"""Generate the shared course warehouse for Veltra Retail (fictional).

Run by the course team, not by participants:   python generate.py
Writes data/*.csv (one file per table), init/01_schema.sql, init/02_load.sql and control.json.
Needs only the Python standard library. The data is generated from one fixed seed, so every run
writes identical files.

All people, stores, products, suppliers, figures and notices are fictional and written for this course.
Mobile numbers start with 555 and email addresses use example.com, so none of them can belong to anyone.
"""
import csv
import json
import random
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, INIT = HERE / "data", HERE / "init"
VERSION = (HERE / "VERSION").read_text().strip()

SEED = 2026
TODAY = date(2026, 11, 1)                     # Sunday 1 November 2026, "today" in every lab
START, END = date(2025, 4, 1), date(2026, 10, 31)
REORG = date(2026, 7, 1)                      # store S03 moves from South to West
REASSIGN = date(2026, 7, 1)                   # three mobile numbers pass to new people
ALERT = date(2026, 10, 20)                    # food-safety alert on supplier G-SUP-0006
WINDOW_90 = TODAY - timedelta(days=90)        # 3 August 2026
rnd = random.Random(SEED)

TABLES = {}                                   # "schema.table" -> (columns, rows)
SCHEMA_SQL = []


def table(name, ddl, columns, rows):
    TABLES[name] = (columns, rows)
    SCHEMA_SQL.append(f"CREATE TABLE {name} (\n    {ddl}\n);")


def money(x):
    return round(x + 1e-9, 2)


def fiscal(d):
    fy_start = d.year if d.month >= 4 else d.year - 1
    q = (d.month - 4) % 12 // 3 + 1
    return f"FY{str(fy_start)[2:]}-{str(fy_start + 1)[2:]}", f"Q{q}", (d.month - 4) % 12 + 1


# ---------------------------------------------------------------- reference data
REGIONS = [("N", "North"), ("S", "South"), ("E", "East"), ("W", "West")]
STORES = [  # id, name, city, state, region before the reorganisation (S03 moves to W on REORG)
    ("S01", "Delhi Central", "New Delhi", "Delhi", "N"), ("S02", "Lucknow Mall", "Lucknow", "Uttar Pradesh", "N"),
    ("S03", "Hubli Market", "Hubballi", "Karnataka", "S"), ("S04", "Chennai Marina", "Chennai", "Tamil Nadu", "S"),
    ("S05", "Kolkata Park", "Kolkata", "West Bengal", "E"), ("S06", "Pune Camp", "Pune", "Maharashtra", "W"),
    ("S07", "Jaipur Gate", "Jaipur", "Rajasthan", "N"), ("S08", "Chandigarh Plaza", "Chandigarh", "Chandigarh", "N"),
    ("S09", "Noida Sector 18", "Noida", "Uttar Pradesh", "N"), ("S10", "Amritsar Road", "Amritsar", "Punjab", "N"),
    ("S11", "Bengaluru Indiranagar", "Bengaluru", "Karnataka", "S"), ("S12", "Mysuru Palace Road", "Mysuru", "Karnataka", "S"),
    ("S13", "Kochi Marine Drive", "Kochi", "Kerala", "S"), ("S14", "Hyderabad Banjara", "Hyderabad", "Telangana", "S"),
    ("S15", "Coimbatore RS Puram", "Coimbatore", "Tamil Nadu", "S"), ("S16", "Bhubaneswar Saheed", "Bhubaneswar", "Odisha", "E"),
    ("S17", "Guwahati Paltan", "Guwahati", "Assam", "E"), ("S18", "Patna Boring Road", "Patna", "Bihar", "E"),
    ("S19", "Ranchi Main Road", "Ranchi", "Jharkhand", "E"), ("S20", "Mumbai Andheri", "Mumbai", "Maharashtra", "W"),
    ("S21", "Ahmedabad CG Road", "Ahmedabad", "Gujarat", "W"), ("S22", "Surat Ring Road", "Surat", "Gujarat", "W"),
    ("S23", "Nagpur Sitabuldi", "Nagpur", "Maharashtra", "W"), ("S24", "Indore Vijay Nagar", "Indore", "Madhya Pradesh", "W"),
]
STORE_REGION_NOW = {s[0]: ("W" if s[0] == "S03" else s[4]) for s in STORES}
DCS = [("DC-N", "North distribution centre", "Sonipat", "Haryana", "N"),
       ("DC-S", "South distribution centre", "Hosur", "Tamil Nadu", "S"),
       ("DC-W", "West distribution centre", "Bhiwandi", "Maharashtra", "W")]
DC_FOR_REGION = {"N": "DC-N", "E": "DC-N", "S": "DC-S", "W": "DC-W"}
FRANCHISES = [("FP-01", "Sharma Daily Needs (franchise)", "Meerut", "Uttar Pradesh", "N"),
              ("FP-02", "Konkan Fresh Stores (franchise)", "Ratnagiri", "Maharashtra", "W"),
              ("FP-03", "Malnad Mart (franchise)", "Shivamogga", "Karnataka", "S"),
              ("FP-04", "Brahmaputra Retail (franchise)", "Jorhat", "Assam", "E"),
              ("FP-05", "Saurashtra Super Bazaar (franchise)", "Rajkot", "Gujarat", "W")]
CHANNELS = [("STORE", "Store"), ("WEB", "E-commerce site"), ("APP", "Mobile app")]

FIRST = ["Anil", "Meera", "Farhan", "Kavita", "Deepa", "Rohan", "Sunita", "Vikram", "Asha", "Imran", "Lakshmi",
         "Nikhil", "Pooja", "Rahul", "Sneha", "Arjun", "Divya", "Manoj", "Neha", "Suresh", "Priya", "Karan",
         "Ananya", "Harish", "Fatima", "Gopal", "Ritu", "Sanjay", "Tara", "Varun", "Zoya", "Abhishek", "Bhavna",
         "Chetan", "Esha", "Girish", "Hema", "Jatin", "Kiran", "Madhavi"]
LAST = ["Kumar", "Nair", "Sheikh", "Rao", "Joshi", "Verma", "Iyer", "Patel", "Menon", "Das", "Reddy", "Singh",
        "Thomas", "Banerjee", "Gupta", "Pillai", "Khan", "Mehta", "Chatterjee", "Kulkarni", "Bhat", "Sinha",
        "Mishra", "Fernandes", "Naidu", "Ghosh", "Shetty", "Saxena", "Pandey", "Hegde"]
VARIANT = {"Pillai": "Billai", "Joshi": "Josha", "Nair": "Nayar", "Iyer": "Iyyer", "Menon": "Menen", "Reddy": "Reddi",
           "Kulkarni": "Kulkarani", "Chatterjee": "Chaterjee", "Fernandes": "Fernandez", "Shetty": "Shetti"}

# ---------------------------------------------------------------- dates
date_rows = []
d = START
while d <= END:
    fy, fq, fm = fiscal(d)
    date_rows.append([d.isoformat(), d.strftime("%Y-%m"), fy, fq, fm, d.strftime("%A")])
    d += timedelta(days=1)
table("ref.dim_date", "date_day date PRIMARY KEY, month text NOT NULL, fiscal_year text NOT NULL, fiscal_quarter text NOT NULL,\n"
      "    fiscal_month integer NOT NULL, day_name text NOT NULL",
      ["date_day", "month", "fiscal_year", "fiscal_quarter", "fiscal_month", "day_name"], date_rows)
table("ref.region", "region_id text PRIMARY KEY, region_name text NOT NULL", ["region_id", "region_name"], [list(r) for r in REGIONS])
table("ref.channel", "channel_id text PRIMARY KEY, channel_name text NOT NULL", ["channel_id", "channel_name"], [list(c) for c in CHANNELS])
table("ref.store", "store_id text PRIMARY KEY, store_name text NOT NULL, city text NOT NULL, state text NOT NULL,\n"
      "    region_id text NOT NULL REFERENCES ref.region",
      ["store_id", "store_name", "city", "state", "region_id"], [[s[0], s[1], s[2], s[3], STORE_REGION_NOW[s[0]]] for s in STORES])
hist = []
for s in STORES:
    if s[0] == "S03":
        hist.append([s[0], "S", START.isoformat(), (REORG - timedelta(days=1)).isoformat()])
        hist.append([s[0], "W", REORG.isoformat(), None])
    else:
        hist.append([s[0], s[4], START.isoformat(), None])
table("ref.store_region_history", "store_id text NOT NULL REFERENCES ref.store, region_id text NOT NULL REFERENCES ref.region,\n"
      "    valid_from date NOT NULL, valid_to date, PRIMARY KEY (store_id, valid_from)",
      ["store_id", "region_id", "valid_from", "valid_to"], hist)

# ---------------------------------------------------------------- people (the truth, never loaded as a table)
STATE_CITIES = sorted({(s[3], s[2]) for s in STORES})
people = []
used_mobiles = set()


def new_mobile():
    while True:
        m = "555" + "".join(rnd.choice("0123456789") for _ in range(7))
        if m not in used_mobiles:
            used_mobiles.add(m)
            return m


for n in range(1, 3001):
    first, last = rnd.choice(FIRST), rnd.choice(LAST)
    state, city = rnd.choice(STATE_CITIES)
    dob = date(1950, 1, 1) + timedelta(days=rnd.randrange(0, 365 * 55))
    home = rnd.choice([s for s in STORES if s[3] == state] or STORES)[0]
    people.append({"n": n, "first": first, "last": last, "email": f"{first.lower()}.{last.lower()}{n}@example.com",
                   "mobile": new_mobile(), "dob": dob, "state": state, "city": city, "home": home,
                   "since": START - timedelta(days=rnd.randrange(0, 1500)),
                   # activity: 0 = left before the last 12 months, 1 = occasional, 2 = regular
                   "activity": rnd.choices([0, 1, 2], [0.22, 0.43, 0.35])[0],
                   "digital": rnd.random() < 0.45, "loyal": rnd.random() < 0.72})

# The three reassigned mobile numbers (P04): the first holder leaves on 30 June 2026, a new person takes the number.
reassigned = []
for a, b in [(41, 2801), (377, 2802), (1290, 2803)]:
    pa, pb = people[a - 1], people[b - 1]
    pb["mobile"] = pa["mobile"]
    pa["left_on"] = REASSIGN - timedelta(days=1)
    pa["activity"], pb["activity"] = 1, 2
    pa["loyal"] = pb["loyal"] = True
    pb["since"] = REASSIGN
    pb["new"] = True
    reassigned.append((pa, pb))


def variant_surname(last):
    return VARIANT.get(last, last)


# ---------------------------------------------------------------- source systems
crm_rows, crm_of = [], defaultdict(list)
erp_rows, erp_of = [], defaultdict(list)
loy_rows, loy_of = [], defaultdict(list)
web_rows, web_addr, web_of = [], [], defaultdict(list)
pid = eid = lid = wid = 0
for p in people:
    joined = max(p["since"], START - timedelta(days=900))
    # CRM: almost everyone; about 8 percent have a second profile, often with a spelling variant
    if rnd.random() < 0.94 or p.get("new"):
        for k in range(2 if rnd.random() < 0.08 else 1):
            pid += 1
            last = variant_surname(p["last"]) if k == 1 and rnd.random() < 0.6 else p["last"]
            status = "ACTIVE" if (p["activity"] > 0 or rnd.random() < 0.55) else rnd.choice(["INACTIVE", "ACTIVE"])
            if k == 1:
                status = rnd.choice(["ACTIVE", "ACTIVE", "INACTIVE"])
            if "left_on" in p:
                status = "ACTIVE"
            crm_rows.append([f"C-{100000 + pid}", f"{p['first']} {last}", p["email"] if rnd.random() > 0.05 else None,
                             p["mobile"], p["dob"].isoformat() if rnd.random() > 0.1 else None, p["city"], p["state"],
                             status, joined.isoformat()])
            crm_of[p["n"]].append(f"C-{100000 + pid}")
    # ERP: everyone who has ever bought on account; about 6 percent have two accounts
    if p["activity"] > 0 or rnd.random() < 0.8:
        for k in range(2 if rnd.random() < 0.06 else 1):
            eid += 1
            name = f"{p['first']} {variant_surname(p['last']) if k == 1 else p['last']}".upper()
            erp_rows.append([f"E-{500000 + eid}", name, p["email"] if rnd.random() > 0.2 else None, p["city"], p["state"],
                             joined.isoformat()])
            erp_of[p["n"]].append(f"E-{500000 + eid}")
    # Loyalty: keyed by mobile number
    if p["loyal"]:
        lid += 1
        enrolled = p["since"] if p.get("new") else max(START - timedelta(days=700), p["since"])
        loy_rows.append([f"L-{700000 + lid}", p["mobile"], f"{p['first'][0]}. {p['last']}".upper(), enrolled.isoformat(),
                         p["left_on"].isoformat() if "left_on" in p else None, p["home"]])
        loy_of[p["n"]].append(f"L-{700000 + lid}")
    # E-commerce: digital shoppers; the mobile is typed by the shopper, so its format varies
    if p["digital"]:
        wid += 1
        fmt = rnd.choice(["{m}", "+91{m}", "+91 {a} {b}", "0{m}"])
        mob = fmt.format(m=p["mobile"], a=p["mobile"][:5], b=p["mobile"][5:])
        web_rows.append([f"W-{900000 + wid}", p["email"], f"{p['first']} {p['last'][0]}.", mob, joined.isoformat()])
        web_addr.append([f"W-{900000 + wid}", "DELIVERY", p["city"], p["state"], str(560000 + rnd.randrange(0, 40000))])
        web_of[p["n"]].append(f"W-{900000 + wid}")

table("crm.customer_profile", "profile_id text PRIMARY KEY, full_name text NOT NULL, email text, mobile text, dob date,\n"
      "    city text, state text, status text NOT NULL, created_on date NOT NULL",
      ["profile_id", "full_name", "email", "mobile", "dob", "city", "state", "status", "created_on"], crm_rows)
table("erp.customer_account", "account_id text PRIMARY KEY, billing_name text NOT NULL, email text, city text, state text,\n"
      "    created_on date NOT NULL", ["account_id", "billing_name", "email", "city", "state", "created_on"], erp_rows)
table("loyalty.member", "member_id text PRIMARY KEY, mobile text NOT NULL, name_on_card text NOT NULL, enrolled_on date NOT NULL,\n"
      "    closed_on date, home_store_id text REFERENCES ref.store",
      ["member_id", "mobile", "name_on_card", "enrolled_on", "closed_on", "home_store_id"], loy_rows)
table("ecom.account", "account_id text PRIMARY KEY, login_email text NOT NULL, display_name text NOT NULL, mobile text,\n"
      "    created_on date NOT NULL", ["account_id", "login_email", "display_name", "mobile", "created_on"], web_rows)
table("ecom.address", "account_id text NOT NULL REFERENCES ecom.account, address_type text NOT NULL, city text, state text,\n"
      "    pincode text, PRIMARY KEY (account_id, address_type)", ["account_id", "address_type", "city", "state", "pincode"], web_addr)

# Loyalty tiers (used by the loyalty domain pack in Module 8)
tiers = []
for p in people:
    for m in loy_of[p["n"]]:
        tier = "Silver" if p["activity"] < 2 else rnd.choice(["Silver", "Gold", "Gold", "Platinum"])
        start = max(START, p["since"])
        if tier != "Silver" and rnd.random() < 0.5:
            mid = START + timedelta(days=rnd.randrange(60, 500))
            if mid > start:
                tiers.append([m, "Silver", start.isoformat(), (mid - timedelta(days=1)).isoformat()])
                start = mid
        tiers.append([m, tier, start.isoformat(), p["left_on"].isoformat() if "left_on" in p else None])
table("loyalty.member_tier_history", "member_id text NOT NULL REFERENCES loyalty.member, tier text NOT NULL, valid_from date NOT NULL,\n"
      "    valid_to date, PRIMARY KEY (member_id, valid_from)", ["member_id", "tier", "valid_from", "valid_to"], tiers)

# ---------------------------------------------------------------- master data (covers about 60 percent of people)
golden, xwalk = [], []
mastered = set()
for p in people:
    if rnd.random() < 0.6 or p["n"] in (41, 377, 1290, 2801, 2802, 2803):
        mastered.add(p["n"])
        g = f"GC-{p['n']:06d}"
        golden.append([g, f"{p['first']} {p['last']}", p["email"], p["mobile"], p["since"].isoformat()])
        for src, ids in (("CRM", crm_of), ("ERP", erp_of), ("ECOM", web_of)):
            for i in ids[p["n"]]:
                xwalk.append([g, src, i, p["since"].isoformat() if p.get("new") else START.isoformat(), None])
        for i in loy_of[p["n"]]:
            vf = p["since"] if p.get("new") else START
            xwalk.append([g, "LOYALTY", i, vf.isoformat(), p["left_on"].isoformat() if "left_on" in p else None])
table("mdm.golden_customer", "golden_key text PRIMARY KEY, name text NOT NULL, email text, mobile text, created_on date NOT NULL",
      ["golden_key", "name", "email", "mobile", "created_on"], golden)
table("mdm.customer_crosswalk", "golden_key text NOT NULL REFERENCES mdm.golden_customer, source_system text NOT NULL,\n"
      "    source_id text NOT NULL, valid_from date NOT NULL, valid_to date, PRIMARY KEY (source_system, source_id)",
      ["golden_key", "source_system", "source_id", "valid_from", "valid_to"], xwalk)

# ---------------------------------------------------------------- articles and the supply side
CATS = [("Staples", 60, (40, 450)), ("Spices", 40, (30, 260)), ("Snacks", 50, (20, 199)), ("Beverages", 40, (25, 350)),
        ("Personal care", 60, (60, 799)), ("Home care", 50, (50, 599)), ("Apparel", 60, (299, 2499)), ("Electronics", 40, (499, 14999))]
articles = []
aid = 0
for cat, n_cat, (lo, hi) in CATS:
    for k in range(n_cat):
        aid += 1
        price = round(rnd.uniform(lo, hi) / 5) * 5 - 1
        articles.append({"id": f"A{aid:04d}", "cat": cat, "price": price, "pl": False,
                         "desc": f"{cat} item {k + 1:02d}", "gtin": f"89{rnd.randrange(10**10, 10**11)}"})
# 40 private-label products (articles A0401 to A0440), food categories only
PL_NAMES = ["Veltra Chilli Powder 200 g", "Veltra Sambar Masala 100 g", "Veltra Kitchen King Masala 100 g",
            "Veltra Turmeric Powder 200 g", "Veltra Garam Masala 100 g", "Veltra Coriander Powder 200 g",
            "Veltra Basmati Rice 5 kg", "Veltra Toor Dal 1 kg", "Veltra Atta 10 kg", "Veltra Sunflower Oil 1 l",
            "Veltra Groundnut Oil 1 l", "Veltra Salted Peanuts 200 g", "Veltra Masala Peanuts 200 g", "Veltra Potato Chips 100 g",
            "Veltra Peri Peri Chips 100 g", "Veltra Mixture 400 g", "Veltra Bhujia 400 g", "Veltra Instant Noodles 280 g",
            "Veltra Tomato Ketchup 1 kg", "Veltra Mango Pickle 500 g", "Veltra Lime Pickle 500 g", "Veltra Poha 1 kg",
            "Veltra Sooji 1 kg", "Veltra Besan 1 kg", "Veltra Sugar 5 kg", "Veltra Jaggery 1 kg", "Veltra Green Tea 100 bags",
            "Veltra Tea 500 g", "Veltra Coffee Powder 200 g", "Veltra Biscuits Marie 250 g", "Veltra Cookies Butter 200 g",
            "Veltra Cornflakes 500 g", "Veltra Oats 1 kg", "Veltra Honey 500 g", "Veltra Peanut Butter 340 g",
            "Veltra Rasam Powder 100 g", "Veltra Chaat Masala 100 g", "Veltra Pav Bhaji Masala 100 g",
            "Veltra Chicken Masala 100 g", "Veltra Pickle Masala 200 g"]
for k, name in enumerate(PL_NAMES):
    aid += 1
    price = rnd.choice([49, 69, 89, 99, 129, 149, 199, 249, 349, 499])
    articles.append({"id": f"A{aid:04d}", "cat": "Private label food", "price": price, "pl": True, "desc": name,
                     "gtin": f"89{rnd.randrange(10**10, 10**11)}"})
for a in articles:
    a["cost"] = money(a["price"] * (0.58 if a["pl"] else rnd.uniform(0.62, 0.78)))
    a["logistics"] = money(a["price"] * (0.07 if a["pl"] else 0.05))
table("erp.article", "article_id text PRIMARY KEY, gtin text NOT NULL, description text NOT NULL, category text NOT NULL,\n"
      "    price numeric(10,2) NOT NULL, unit_cost numeric(10,2) NOT NULL, logistics_cost numeric(10,2) NOT NULL,\n"
      "    is_private_label boolean NOT NULL",
      ["article_id", "gtin", "description", "category", "price", "unit_cost", "logistics_cost", "is_private_label"],
      [[a["id"], a["gtin"], a["desc"], a["cat"], f"{a['price']:.2f}", f"{a['cost']:.2f}", f"{a['logistics']:.2f}",
        "true" if a["pl"] else "false"] for a in articles])
PL = [a for a in articles if a["pl"]]
CHILLI_PRODUCTS = {PL[0]["id"], PL[1]["id"], PL[2]["id"]}      # chilli powder, sambar masala, kitchen king masala
EXPOSED_PRODUCTS = [PL[0]["id"], PL[1]["id"]]                  # made at the two plants the alerted supplier serves

sites = [[s[0], "STORE", s[1], s[2], s[3]] for s in STORES] + [[x[0], "DC", x[1], x[2], x[3]] for x in DCS] + \
        [[x[0], "FRANCHISE", x[1], x[2], x[3]] for x in FRANCHISES]
table("erp.site", "site_id text PRIMARY KEY, site_type text NOT NULL, site_name text NOT NULL, city text, state text",
      ["site_id", "site_type", "site_name", "city", "state"], sites)

SUPPLIERS = [  # golden key, name, ERP vendor numbers, quality-system id, quality-system spelling
    ("G-SUP-0001", "Sahyadri Agro Processors", ["V-1001"], "QA-3101", "Sahyadri Agro Processors Pvt Ltd"),
    ("G-SUP-0002", "Kaveri Spice Traders", ["V-1002"], "QA-3102", "Kaveri Spice Traders"),
    ("G-SUP-0003", "Narmada Oils", ["V-1003"], "QA-3103", "Narmada Oils Ltd"),
    ("G-SUP-0004", "Godavari Grains", ["V-1004"], "QA-3104", "Godavari Grains"),
    ("G-SUP-0005", "Thar Pulses Company", ["V-1005"], "QA-3105", "Thar Pulses Co"),
    ("G-SUP-0006", "Deccan Spice Mills", ["V-1006", "V-1016"], "QA-3106", "Deccan Spice Mills (Guntur unit)"),
    ("G-SUP-0007", "Coastal Packaging Works", ["V-1007"], "QA-3107", "Coastal Packaging Works"),
    ("G-SUP-0008", "Western Sugar Refineries", ["V-1008"], "QA-3108", "Western Sugar Refineries"),
    ("G-SUP-0009", "Malabar Agro Foods", ["V-1009"], "QA-3109", "Malabar Agro Foods"),
    ("G-SUP-0010", "Himalaya Tea Estates", ["V-1010"], "QA-3110", "Himalaya Tea Estates"),
    ("G-SUP-0011", "Ganga Flour Mills", ["V-1011"], "QA-3111", "Ganga Flour Mills"),
    ("G-SUP-0012", "Bharat Snack Ingredients", ["V-1012"], "QA-3112", "Bharat Snack Ingredients"),
]
vendor_rows, gs_rows, sx_rows, qa_rows = [], [], [], []
VENDOR_GOLDEN = {}
for g, name, vids, qa, qa_name in SUPPLIERS:
    gs_rows.append([g, name, "IN"])
    for k, v in enumerate(vids):
        vendor_rows.append([v, name.upper() if k == 0 else f"{name.upper()} - GUNTUR" if g == "G-SUP-0006" else f"{name.upper()} (OLD)", "IN"])
        sx_rows.append([g, "ERP", v])
        VENDOR_GOLDEN[v] = g
    qa_rows.append([qa, qa_name, "APPROVED" if g != "G-SUP-0009" else "INACTIVE"])
    sx_rows.append([g, "QA", qa])
table("erp.vendor", "vendor_id text PRIMARY KEY, vendor_name text NOT NULL, country text NOT NULL",
      ["vendor_id", "vendor_name", "country"], vendor_rows)
table("quality.supplier_qa_record", "qa_supplier_id text PRIMARY KEY, supplier_name text NOT NULL, approval_status text NOT NULL",
      ["qa_supplier_id", "supplier_name", "approval_status"], qa_rows)
table("mdm.golden_supplier", "golden_key text PRIMARY KEY, supplier_name text NOT NULL, country text NOT NULL",
      ["golden_key", "supplier_name", "country"], gs_rows)
table("mdm.supplier_crosswalk", "golden_key text NOT NULL REFERENCES mdm.golden_supplier, source_system text NOT NULL,\n"
      "    source_id text NOT NULL, PRIMARY KEY (source_system, source_id)", ["golden_key", "source_system", "source_id"], sx_rows)

PLANTS = [("PL-NSK", "Nashik food plant", "Nashik", "Annapurna Contract Foods"),
          ("PL-MYS", "Mysuru food plant", "Mysuru", "Chamundi Co-Packers"),
          ("PL-HOS", "Hosur food plant", "Hosur", "Southern Contract Kitchens"),
          ("PL-LDH", "Ludhiana food plant", "Ludhiana", "Punjab Packed Foods")]
table("supply.contract_plant", "plant_id text PRIMARY KEY, plant_name text NOT NULL, city text NOT NULL, operator text NOT NULL",
      ["plant_id", "plant_name", "city", "operator"], [list(p) for p in PLANTS])
INGREDIENTS = [("I-CHIL", "Red chilli powder", "Spice"), ("I-CORI", "Coriander seed", "Spice"), ("I-TURM", "Turmeric", "Spice"),
               ("I-CUMI", "Cumin seed", "Spice"), ("I-SUNF", "Sunflower oil", "Oil"), ("I-GNUT", "Groundnut", "Oil seed"),
               ("I-WHEA", "Wheat", "Grain"), ("I-RICE", "Basmati paddy", "Grain"), ("I-TOOR", "Toor dal", "Pulse"),
               ("I-SUGR", "Sugar", "Sweetener"), ("I-TEA", "Tea leaf", "Beverage"), ("I-POUC", "Laminated pouch", "Packaging")]
table("supply.ingredient", "ingredient_id text PRIMARY KEY, ingredient_name text NOT NULL, category text NOT NULL",
      ["ingredient_id", "ingredient_name", "category"], [list(i) for i in INGREDIENTS])

# Which plant makes each private-label product, and its recipe
plant_of, recipe = {}, []
for k, a in enumerate(PL):
    if a["id"] == EXPOSED_PRODUCTS[0]:
        plant_of[a["id"]] = "PL-NSK"
    elif a["id"] == EXPOSED_PRODUCTS[1]:
        plant_of[a["id"]] = "PL-MYS"
    elif a["id"] == PL[2]["id"]:
        plant_of[a["id"]] = "PL-HOS"
    else:
        plant_of[a["id"]] = PLANTS[k % 4][0]
    if a["id"] in CHILLI_PRODUCTS:
        ings = ["I-CHIL", "I-CORI", "I-POUC"] if a["id"] != PL[0]["id"] else ["I-CHIL", "I-POUC"]
    else:
        name = a["desc"].lower()
        ings = ["I-POUC"]
        for key, ing in (("masala", "I-CUMI"), ("powder", "I-TURM"), ("oil", "I-SUNF"), ("peanut", "I-GNUT"),
                         ("atta", "I-WHEA"), ("rice", "I-RICE"), ("dal", "I-TOOR"), ("sugar", "I-SUGR"), ("tea", "I-TEA"),
                         ("biscuit", "I-WHEA"), ("cookie", "I-SUGR"), ("chips", "I-SUNF"), ("bhujia", "I-GNUT")):
            if key in name and ing not in ings:
                ings.insert(0, ing)
    for i in ings:
        recipe.append([a["id"], i])
HIGH = set(EXPOSED_PRODUCTS) | {PL[2]["id"], PL[19]["id"], PL[20]["id"], PL[33]["id"]}
table("supply.private_label_product", "article_id text PRIMARY KEY REFERENCES erp.article, plant_id text NOT NULL REFERENCES supply.contract_plant,\n"
      "    food_safety_class text NOT NULL", ["article_id", "plant_id", "food_safety_class"],
      [[a["id"], plant_of[a["id"]], "HIGH" if a["id"] in HIGH else "STANDARD"] for a in PL])
table("supply.recipe", "article_id text NOT NULL REFERENCES supply.private_label_product, ingredient_id text NOT NULL REFERENCES supply.ingredient,\n"
      "    PRIMARY KEY (article_id, ingredient_id)", ["article_id", "ingredient_id"], recipe)

# Supply agreements use ERP vendor numbers. P10 and P11 live here.
agreements = []
ag = 0


def agree(vendor, ing, plant, vf, vt):
    global ag
    ag += 1
    agreements.append([f"SA-{2000 + ag}", vendor, ing, plant, vf.isoformat(), vt.isoformat() if vt else None])


agree("V-1006", "I-CHIL", "PL-NSK", date(2025, 7, 1), None)        # Deccan Spice Mills, first vendor number
agree("V-1016", "I-CHIL", "PL-MYS", date(2025, 9, 1), None)        # Deccan Spice Mills, second vendor number
agree("V-1002", "I-CHIL", "PL-HOS", date(2024, 4, 1), None)        # Kaveri supplies the third chilli product's plant
agree("V-1009", "I-CHIL", "PL-NSK", date(2023, 4, 1), date(2025, 6, 30))   # Malabar Agro Foods, the former supplier
other = {"I-CORI": "V-1002", "I-TURM": "V-1002", "I-CUMI": "V-1002", "I-SUNF": "V-1003", "I-GNUT": "V-1001",
         "I-WHEA": "V-1011", "I-RICE": "V-1004", "I-TOOR": "V-1005", "I-SUGR": "V-1008", "I-TEA": "V-1010", "I-POUC": "V-1007"}
needed = sorted({(i, plant_of[pid_]) for pid_, i in recipe if i != "I-CHIL"})
for ing, plant in needed:
    vendor = other[ing]
    agree(vendor, ing, plant, date(2024, 4, 1), None)
table("supply.supply_agreement", "agreement_id text PRIMARY KEY, vendor_id text NOT NULL REFERENCES erp.vendor,\n"
      "    ingredient_id text NOT NULL REFERENCES supply.ingredient, plant_id text NOT NULL REFERENCES supply.contract_plant,\n"
      "    valid_from date NOT NULL, valid_to date",
      ["agreement_id", "vendor_id", "ingredient_id", "plant_id", "valid_from", "valid_to"], agreements)

# Quality records
findings = [["AF-01", "QA-3106", "2026-03-12", "MINOR", "Incomplete batch records for two grinding lots"],
            ["AF-02", "QA-3106", "2026-09-02", "MAJOR", "Colour additive certificate missing for one chilli lot"],
            ["AF-03", "QA-3103", "2025-11-20", "MINOR", "Storage tank cleaning log not signed"],
            ["AF-04", "QA-3109", "2025-05-15", "MAJOR", "Pest control records not maintained"],
            ["AF-05", "QA-3112", "2026-01-28", "MINOR", "Allergen label review overdue"],
            ["AF-06", "QA-3101", "2026-06-10", "OBSERVATION", "Weighbridge calibration due within 30 days"]]
table("quality.audit_finding", "finding_id text PRIMARY KEY, qa_supplier_id text NOT NULL REFERENCES quality.supplier_qa_record,\n"
      "    finding_date date NOT NULL, severity text NOT NULL, summary text NOT NULL",
      ["finding_id", "qa_supplier_id", "finding_date", "severity", "summary"], findings)
table("quality.regulatory_notice", "notice_id text PRIMARY KEY, issued_on date NOT NULL, issuer text NOT NULL, notice_type text NOT NULL,\n"
      "    subject_name text NOT NULL, ingredient_id text REFERENCES supply.ingredient, summary text NOT NULL,\n"
      "    extraction_confidence numeric(3,2) NOT NULL",
      ["notice_id", "issued_on", "issuer", "notice_type", "subject_name", "ingredient_id", "summary", "extraction_confidence"],
      [["RN-2026-014", ALERT.isoformat(), "State food safety authority (fictional)", "ALERT", "Deccan Spice Mills, Guntur",
        "I-CHIL", "Red chilli powder lots from the named unit found with an unpermitted colouring agent; buyers to stop use pending tests",
        "0.93"]])
table("quality.recall", "recall_id text PRIMARY KEY, article_id text NOT NULL REFERENCES erp.article, opened_on date NOT NULL,\n"
      "    closed_on date, reason text NOT NULL", ["recall_id", "article_id", "opened_on", "closed_on", "reason"],
      [["RC-2025-03", PL[22]["id"], "2025-08-18", "2025-09-05", "Foreign matter found in one batch (fictional)"]])

# ---------------------------------------------------------------- distribution-centre shipments (P11 exposure)
shipments = []
sh = 0


def ship(dc, site, art, d_, qty):
    global sh
    sh += 1
    shipments.append([f"SH-{sh:06d}", dc, site, art, d_.isoformat(), qty, f"B{d_.strftime('%y%m')}-{art[-3:]}-{rnd.randrange(10, 99)}"])


store_ids = [s[0] for s in STORES]
recent_stores = sorted(rnd.sample(store_ids, 12))                           # 12 stores received exposed products recently
recent_fps = ["FP-01", "FP-02", "FP-03"]                                       # 3 franchise partners did too
site_region = {s[0]: STORE_REGION_NOW[s[0]] for s in STORES}
site_region.update({f[0]: f[4] for f in FRANCHISES})
for a in PL:
    for site in store_ids + [f[0] for f in FRANCHISES]:
        dc = DC_FOR_REGION[site_region[site]]
        if a["id"] in EXPOSED_PRODUCTS:
            d_ = START + timedelta(days=rnd.randrange(3, 20))
            while d_ <= date(2026, 7, 20):                                   # older shipments, outside the 90-day window
                if site.startswith("S") or site in recent_fps:
                    ship(dc, site, a["id"], d_, rnd.randrange(24, 96))
                d_ += timedelta(days=rnd.randrange(21, 40))
            if site in recent_stores or site in recent_fps:                   # inside the window: 10 August to 28 October
                d_ = date(2026, 8, 10) + timedelta(days=rnd.randrange(0, 20))
                while d_ <= date(2026, 10, 28):
                    ship(dc, site, a["id"], d_, rnd.randrange(24, 96))
                    d_ += timedelta(days=rnd.randrange(18, 30))
        else:
            if site.startswith("FP") and rnd.random() < 0.5:
                continue
            d_ = START + timedelta(days=rnd.randrange(0, 30))
            while d_ <= END:
                ship(dc, site, a["id"], d_, rnd.randrange(12, 120))
                d_ += timedelta(days=rnd.randrange(25, 60))
table("supply.dc_shipment", "shipment_id text PRIMARY KEY, from_site_id text NOT NULL REFERENCES erp.site, to_site_id text NOT NULL REFERENCES erp.site,\n"
      "    article_id text NOT NULL REFERENCES erp.article, ship_date date NOT NULL, quantity integer NOT NULL, batch_code text NOT NULL",
      ["shipment_id", "from_site_id", "to_site_id", "article_id", "ship_date", "quantity", "batch_code"], shipments)

# ---------------------------------------------------------------- sales
PROMOS = [("PR1", "Festive sale", "PERCENT"), ("PR2", "Loyalty coupon", "COUPON"), ("PR3", "Bank card offer", "PERCENT")]
table("sales.promotion", "promo_id text PRIMARY KEY, promo_name text NOT NULL, promo_type text NOT NULL",
      ["promo_id", "promo_name", "promo_type"], [list(p) for p in PROMOS])
orders, lines, pays, rets, opromo, points, contacts = [], [], [], [], [], [], []
on = rn = 0
art_food = [a for a in articles if a["cat"] in ("Staples", "Spices", "Snacks", "Beverages", "Private label food")]
art_rest = [a for a in articles if a not in art_food]
day_count = (END - START).days + 1
for p in people:
    rate = {0: 7, 1: 12, 2: 26}[p["activity"]]
    start_d = max(START, p["since"])
    stop_d = p.get("left_on", END)
    if p["activity"] == 0:
        stop_d = min(stop_d, date(2025, 10, 15))
    span = (stop_d - start_d).days
    if span <= 0:
        continue
    n_orders = max(1, int(rnd.gauss(rate * span / day_count, 2)))
    for _ in range(n_orders):
        od = start_d + timedelta(days=rnd.randrange(0, span + 1))
        ch = rnd.choices(["STORE", "WEB", "APP"], [0.7, 0.2, 0.1] if p["digital"] else [0.97, 0.02, 0.01])[0]
        store = p["home"] if ch == "STORE" else rnd.choice([s[0] for s in STORES if STORE_REGION_NOW[s[0]] == STORE_REGION_NOW[p["home"]]])
        if ch == "STORE":
            ts = datetime(od.year, od.month, od.day, rnd.randrange(9, 22), rnd.randrange(60), rnd.randrange(60))
        else:
            ts = datetime(od.year, od.month, od.day, rnd.randrange(0, 24), rnd.randrange(60), rnd.randrange(60))
        on += 1
        oid = f"O-{on:07d}"
        n_lines = rnd.choices([1, 2, 3, 4, 5], [0.3, 0.3, 0.2, 0.12, 0.08])[0]
        gross = 0.0
        my_lines = []
        for ln in range(1, n_lines + 1):
            a = rnd.choice(art_food if rnd.random() < 0.65 else art_rest)
            q = rnd.choice([1, 1, 1, 2, 2, 3])
            amt = money(a["price"] * q)
            gross += amt
            my_lines.append([oid, ln, a["id"], q, f"{a['price']:.2f}", f"{amt:.2f}"])
        lines += my_lines
        gross = money(gross)
        promos = []
        if rnd.random() < 0.25:
            promos = [rnd.choice(PROMOS)[0]]
            if rnd.random() < 0.16:
                promos = sorted(rnd.sample([x[0] for x in PROMOS], 2))     # P07: two promotions on one order
        disc = money(gross * 0.10) if promos else 0.0
        tax = money((gross - disc) * 0.05)
        pay = "PAID" if rnd.random() < 0.95 else "FAILED"
        if od >= date(2026, 10, 29) and rnd.random() < 0.5:
            pay = "PENDING"
        status = "CANCELLED" if pay == "FAILED" else "COMPLETED"
        erp_id = rnd.choice(erp_of[p["n"]]) if erp_of[p["n"]] else None
        crm_id = rnd.choice(crm_of[p["n"]]) if crm_of[p["n"]] and ch != "STORE" or (crm_of[p["n"]] and rnd.random() < 0.6) else None
        loy = loy_of[p["n"]][0] if loy_of[p["n"]] and rnd.random() < 0.8 else None
        orders.append([oid, ch, store, erp_id, crm_id, loy, ts.isoformat(sep=" "), od.isoformat(),
                       f"{gross:.2f}", f"{disc:.2f}", f"{tax:.2f}", status])
        pays.append([oid, pay, ts.isoformat(sep=" ") if pay == "PAID" else None])
        for pr in promos:
            opromo.append([oid, pr])
        if loy and pay == "PAID":
            points.append([loy, oid, int(gross // 100), od.isoformat()])
        if status == "COMPLETED" and rnd.random() < 0.07:
            rd = od + timedelta(days=rnd.randrange(2, 31))
            if rd <= END:
                full = rnd.random() < 0.3
                for ln_ in my_lines if full else [rnd.choice(my_lines)]:
                    rn += 1
                    amt = float(ln_[5])
                    if not full and rnd.random() < 0.4:
                        amt = money(amt * 0.5)
                    rets.append([f"R-{rn:06d}", oid, ln_[1], rd.isoformat(), f"{money(amt * (0.9 if promos else 1.0)):.2f}"])
    # contacts with customer service
    for _ in range(rnd.choice([0, 0, 0, 1, 1, 2, 3])):
        if crm_of[p["n"]]:
            cd = START + timedelta(days=rnd.randrange(0, day_count))
            if "left_on" in p and cd > p["left_on"]:
                continue
            contacts.append([crm_of[p["n"]][0], datetime(cd.year, cd.month, cd.day, rnd.randrange(8, 21), rnd.randrange(60)).isoformat(sep=" "),
                             rnd.choice(["CALL", "EMAIL", "CHAT", "STORE_DESK"]),
                             rnd.choice(["Delivery delay", "Refund status", "Loyalty points", "Product query", "Store feedback"])])
orders.sort(key=lambda r: r[6])
contacts.sort(key=lambda r: r[1])
contacts = [[f"CE-{i + 1:06d}"] + c for i, c in enumerate(contacts)]
table("crm.contact_event", "event_id text PRIMARY KEY, profile_id text NOT NULL REFERENCES crm.customer_profile,\n"
      "    event_ts timestamp NOT NULL, channel text NOT NULL, reason text NOT NULL",
      ["event_id", "profile_id", "event_ts", "channel", "reason"], contacts)
table("sales.order_header", "order_id text PRIMARY KEY, channel_id text NOT NULL REFERENCES ref.channel, store_id text NOT NULL REFERENCES ref.store,\n"
      "    erp_account_id text REFERENCES erp.customer_account, crm_profile_id text REFERENCES crm.customer_profile,\n"
      "    loyalty_member_id text REFERENCES loyalty.member, order_ts timestamp NOT NULL, order_date date NOT NULL,\n"
      "    gross_amount numeric(12,2) NOT NULL, discount_amount numeric(12,2) NOT NULL, tax_amount numeric(12,2) NOT NULL,\n"
      "    status text NOT NULL",
      ["order_id", "channel_id", "store_id", "erp_account_id", "crm_profile_id", "loyalty_member_id", "order_ts", "order_date",
       "gross_amount", "discount_amount", "tax_amount", "status"], orders)
table("sales.order_line", "order_id text NOT NULL REFERENCES sales.order_header, line_no integer NOT NULL,\n"
      "    article_id text NOT NULL REFERENCES erp.article, quantity integer NOT NULL, unit_price numeric(10,2) NOT NULL,\n"
      "    line_amount numeric(12,2) NOT NULL, PRIMARY KEY (order_id, line_no)",
      ["order_id", "line_no", "article_id", "quantity", "unit_price", "line_amount"], lines)
table("sales.payment", "order_id text PRIMARY KEY REFERENCES sales.order_header, payment_status text NOT NULL, paid_at timestamp",
      ["order_id", "payment_status", "paid_at"], pays)
table("sales.return_line", "return_id text PRIMARY KEY, order_id text NOT NULL REFERENCES sales.order_header, line_no integer NOT NULL,\n"
      "    return_date date NOT NULL, refund_amount numeric(12,2) NOT NULL", ["return_id", "order_id", "line_no", "return_date", "refund_amount"], rets)
table("sales.order_promotion", "order_id text NOT NULL REFERENCES sales.order_header, promo_id text NOT NULL REFERENCES sales.promotion,\n"
      "    PRIMARY KEY (order_id, promo_id)", ["order_id", "promo_id"], opromo)
table("loyalty.points_ledger", "member_id text NOT NULL REFERENCES loyalty.member, order_id text NOT NULL REFERENCES sales.order_header,\n"
      "    points integer NOT NULL, posted_on date NOT NULL, PRIMARY KEY (member_id, order_id)",
      ["member_id", "order_id", "points", "posted_on"], points)

# ---------------------------------------------------------------- purchasing, vendor funding and stock
pos, accr = [], []
po = 0
active_vendors = sorted({a[1] for a in agreements})
for v in active_vendors:
    m = date(2025, 4, 1)
    while m <= END:
        vt = next((date.fromisoformat(a[5]) for a in agreements if a[1] == v and a[5]), None)
        if vt and m > vt:
            break
        po += 1
        pos.append([f"PO-{po:05d}", v, m.replace(day=rnd.randrange(3, 25)).isoformat(), f"{money(rnd.uniform(80000, 600000)):.2f}"])
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
for v in active_vendors:
    for fy, fq in [("FY25-26", "Q1"), ("FY25-26", "Q2"), ("FY25-26", "Q3"), ("FY25-26", "Q4"), ("FY26-27", "Q1"), ("FY26-27", "Q2")]:
        if rnd.random() < 0.6:
            accr.append([v, fy, fq, f"{money(rnd.uniform(5000, 60000)):.2f}"])
table("supply.purchase_order", "po_id text PRIMARY KEY, vendor_id text NOT NULL REFERENCES erp.vendor, order_date date NOT NULL,\n"
      "    amount numeric(12,2) NOT NULL", ["po_id", "vendor_id", "order_date", "amount"], pos)
table("supply.vendor_funding_accrual", "vendor_id text NOT NULL REFERENCES erp.vendor, fiscal_year text NOT NULL, fiscal_quarter text NOT NULL,\n"
      "    amount numeric(12,2) NOT NULL, PRIMARY KEY (vendor_id, fiscal_year, fiscal_quarter)",
      ["vendor_id", "fiscal_year", "fiscal_quarter", "amount"], accr)
stock = []
m = date(2025, 4, 30)
while m <= END:
    for s in STORES:
        for a in PL:
            stock.append([m.isoformat(), s[0], a["id"], rnd.randrange(0, 180)])
    m = ((m + timedelta(days=1)).replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
table("supply.stock_snapshot", "snapshot_date date NOT NULL, store_id text NOT NULL REFERENCES ref.store,\n"
      "    article_id text NOT NULL REFERENCES erp.article, units_on_hand integer NOT NULL, PRIMARY KEY (snapshot_date, store_id, article_id)",
      ["snapshot_date", "store_id", "article_id", "units_on_hand"], stock)

# ---------------------------------------------------------------- access
users = [("u01", "Asha Menon", "Finance"), ("u02", "Rohan Verma", "Finance"), ("u03", "Kavita Rao", "Marketing"),
         ("u04", "Imran Sheikh", "Marketing"), ("u05", "Divya Iyer", "Customer service"), ("u06", "Manoj Das", "Supply chain"),
         ("u07", "Sneha Patel", "Supply chain"), ("u08", "Vikram Singh", "Store operations"), ("u09", "Pooja Gupta", "Store operations"),
         ("u10", "Arjun Nair", "Quality"), ("u11", "Neha Joshi", "Data team"), ("u12", "Suresh Reddy", "Internal audit")]
roles = [("ANALYST", "Reads metrics for permitted regions"), ("STEWARD", "Approves definitions and terms"),
         ("SUPPLY", "Reads supplier, plant and quality data"), ("AUDIT", "Reads everything, changes nothing")]
user_role = [["u01", "ANALYST"], ["u02", "STEWARD"], ["u03", "ANALYST"], ["u04", "ANALYST"], ["u05", "ANALYST"],
             ["u06", "SUPPLY"], ["u07", "SUPPLY"], ["u08", "ANALYST"], ["u09", "ANALYST"], ["u10", "SUPPLY"],
             ["u11", "STEWARD"], ["u12", "AUDIT"]]
user_region = [["u01", r] for r in "NSEW"] + [["u02", r] for r in "NSEW"] + [["u03", "N"], ["u03", "E"], ["u04", "S"], ["u04", "W"],
               ["u05", "N"], ["u05", "S"], ["u05", "E"], ["u05", "W"], ["u08", "N"], ["u09", "W"], ["u12", "N"], ["u12", "S"],
               ["u12", "E"], ["u12", "W"]]
table("access.app_user", "user_id text PRIMARY KEY, user_name text NOT NULL, department text NOT NULL",
      ["user_id", "user_name", "department"], [list(u) for u in users])
table("access.role", "role_id text PRIMARY KEY, description text NOT NULL", ["role_id", "description"], [list(r) for r in roles])
table("access.user_role", "user_id text NOT NULL REFERENCES access.app_user, role_id text NOT NULL REFERENCES access.role,\n"
      "    PRIMARY KEY (user_id, role_id)", ["user_id", "role_id"], user_role)
table("access.user_region", "user_id text NOT NULL REFERENCES access.app_user, region_id text NOT NULL REFERENCES ref.region,\n"
      "    PRIMARY KEY (user_id, region_id)", ["user_id", "region_id"], user_region)

# ---------------------------------------------------------------- digital engagement (added in 1.0.1, from its own random stream
# so that every table above is identical to version 1.0.0)
erng = random.Random(SEED + 101)
engage = []
for p in people:
    if not crm_of[p["n"]]:
        continue
    prof = crm_of[p["n"]][0]
    per_month = {0: 0.3, 1: 0.9, 2: 2.0}[p["activity"]] * (1.6 if p["digital"] else 0.8)
    start_e = max(START, p["since"])
    stop_e = p.get("left_on", END)          # people who stopped buying still browse and open emails
    m_ = start_e
    while m_ <= stop_e:
        for _ in range(int(per_month) + (1 if erng.random() < per_month % 1 else 0)):
            d_ = m_ + timedelta(days=erng.randrange(0, 30))
            if d_ <= stop_e:
                kind = erng.choice(["WEB_LOGIN", "APP_OPEN"] if p["digital"] else ["EMAIL_CLICK", "EMAIL_CLICK", "WEB_LOGIN"])
                # second profiles of the same person are seen sometimes too
                who = crm_of[p["n"]][1] if len(crm_of[p["n"]]) > 1 and erng.random() < 0.35 else prof
                engage.append([who, datetime(d_.year, d_.month, d_.day, erng.randrange(7, 23), erng.randrange(60)).isoformat(sep=" "), kind])
        m_ += timedelta(days=30)
engage.sort(key=lambda r: r[1])
engage = [[f"EV-{i + 1:07d}"] + r for i, r in enumerate(engage)]
table("crm.engagement_event", "event_id text PRIMARY KEY, profile_id text NOT NULL REFERENCES crm.customer_profile,\n"
      "    event_ts timestamp NOT NULL, event_type text NOT NULL", ["event_id", "profile_id", "event_ts", "event_type"], engage)
person_of_profile = {c: p["n"] for p in people for c in crm_of[p["n"]]}

# ---------------------------------------------------------------- documents (added in 1.1.0 for Module 5; read from docs/*.md, no random numbers)
# Each file docs/<DOC_ID>.v<N>.md is one version of one document: a front matter block, then the body in Markdown.
# A version is in force from its effective date until the next version's effective date. One document is withdrawn.
WITHDRAWN = {"PROMO-FESTIVE": date(2026, 11, 1)}       # the festive sale terms are withdrawn on the lab's today
doc_versions = {}
for f in sorted((HERE / "docs").glob("*.md")):
    text = f.read_text(encoding="utf-8")
    head, body = text.split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in head.removeprefix("---\n").splitlines())
    doc_versions.setdefault(meta["doc_id"], []).append((int(meta["version"]), meta, body.lstrip("\n")))
documents, versions, access_rows = [], [], []
for doc_id, vs in sorted(doc_versions.items()):
    vs.sort(key=lambda v: v[0])
    latest = vs[-1][1]
    documents.append([doc_id, latest["title"], latest["product"], latest["doc_type"], latest["owner"],
                      WITHDRAWN[doc_id].isoformat() if doc_id in WITHDRAWN else None])
    for i, (n, meta, body) in enumerate(vs):
        nxt = vs[i + 1][1]["effective_date"] if i + 1 < len(vs) else None
        versions.append([doc_id, n, meta["effective_date"], nxt, body])
    for role in sorted(a.strip() for a in latest["audience"].split(",")):
        access_rows.append([doc_id, role])
table("docs.document", "doc_id text PRIMARY KEY, title text NOT NULL, subject text NOT NULL, doc_type text NOT NULL,\n"
      "    owner text NOT NULL, withdrawn_on date", ["doc_id", "title", "subject", "doc_type", "owner", "withdrawn_on"], documents)
table("docs.document_version", "doc_id text NOT NULL REFERENCES docs.document, version integer NOT NULL,\n"
      "    effective_from date NOT NULL, effective_to date, body text NOT NULL, PRIMARY KEY (doc_id, version)",
      ["doc_id", "version", "effective_from", "effective_to", "body"], versions)
table("docs.document_access", "doc_id text NOT NULL REFERENCES docs.document, role text NOT NULL, PRIMARY KEY (doc_id, role)",
      ["doc_id", "role"], access_rows)

# ---------------------------------------------------------------- control values (computed here, checked in the database)
paid = {r[0] for r in pays if r[1] == "PAID"}
y_from = date(2025, 11, 1)
marketing = sum(1 for r in crm_rows if r[7] == "ACTIVE")
finance_accounts = {r[3] for r in orders if r[3] and r[0] in paid and y_from <= date.fromisoformat(r[7]) <= END}
service = {c[1] for c in contacts if y_from <= date.fromisoformat(c[2][:10]) <= END}
gk = {x[2]: x[0] for x in xwalk if x[1] == "ERP"}
finance_resolved = {gk.get(a, "ERP:" + a) for a in finance_accounts}

q2 = (date(2026, 7, 1), date(2026, 9, 30))
in_q2 = lambda s: q2[0] <= date.fromisoformat(s[:10]) <= q2[1]
ord_by_id = {r[0]: r for r in orders}
completed = [r for r in orders if r[11] == "COMPLETED"]
fin = sum(float(r[8]) - float(r[9]) for r in completed if in_q2(r[7])) - sum(float(x[4]) for x in rets if in_q2(x[3]))
refunds_by_order = defaultdict(list)
for x in rets:
    refunds_by_order[x[1]].append(float(x[4]))
dash = 0.0
for r in completed:
    if in_q2(r[7]):
        rs = refunds_by_order.get(r[0], [])
        dash += float(r[8]) * max(1, len(rs)) - sum(rs)            # orders LEFT JOIN return lines: gross repeats per return line
ecom = 0.0
for r in completed:
    ts = r[6]
    if r[1] in ("WEB", "APP") and "2026-07-01" <= ts <= "2026-09-30":   # text comparison drops 30 September after midnight
        ecom += float(r[8]) - float(r[9]) + float(r[10]) - sum(refunds_by_order.get(r[0], []))

seen90 = {e[1] for e in engage if WINDOW_90 <= date.fromisoformat(e[2][:10]) <= END}
gkc = {x[2]: x[0] for x in xwalk if x[1] == "CRM"}
seen90_resolved = {gkc.get(c, c) for c in seen90}
seen90_people = {person_of_profile[c] for c in seen90}
exposed = set()
for s in shipments:
    if s[3] in EXPOSED_PRODUCTS and WINDOW_90 <= date.fromisoformat(s[4]) <= END:
        exposed.add(s[2])
control = {
    "version": VERSION, "seed": SEED, "today": TODAY.isoformat(),
    "row_counts": {name: len(rows) for name, (_, rows) in TABLES.items()},
    "checks": {
        "P01 active customers, marketing (CRM status ACTIVE)": [marketing, "SELECT count(*) FROM crm.customer_profile WHERE status = 'ACTIVE'"],
        "P01 active customers, finance (ERP accounts with a paid order in the last 12 months)": [len(finance_accounts),
            "SELECT count(DISTINCT o.erp_account_id) FROM sales.order_header o JOIN sales.payment p USING (order_id) "
            "WHERE p.payment_status = 'PAID' AND o.order_date BETWEEN '2025-11-01' AND '2026-10-31'"],
        "P01 active customers, finance, after identity resolution": [len(finance_resolved),
            "SELECT count(DISTINCT coalesce(x.golden_key, 'ERP:' || o.erp_account_id)) FROM sales.order_header o "
            "JOIN sales.payment p USING (order_id) LEFT JOIN mdm.customer_crosswalk x ON x.source_system = 'ERP' AND x.source_id = o.erp_account_id "
            "WHERE p.payment_status = 'PAID' AND o.order_date BETWEEN '2025-11-01' AND '2026-10-31'"],
        "P01 active customers, customer service (profiles with a contact in the last 12 months)": [len(service),
            "SELECT count(DISTINCT profile_id) FROM crm.contact_event WHERE event_ts >= '2025-11-01' AND event_ts < '2026-11-01'"],
        "P04 mobile numbers held by two loyalty members": [3,
            "SELECT count(*) FROM (SELECT mobile FROM loyalty.member GROUP BY mobile HAVING count(*) > 1) t"],
        "P06 Q2 FY26-27 net revenue, finance definition": [round(fin, 2),
            "SELECT round((SELECT sum(gross_amount - discount_amount) FROM sales.order_header WHERE status = 'COMPLETED' "
            "AND order_date BETWEEN '2026-07-01' AND '2026-09-30') - (SELECT sum(refund_amount) FROM sales.return_line "
            "WHERE return_date BETWEEN '2026-07-01' AND '2026-09-30'), 2)"],
        "P06 Q2 FY26-27 net revenue, sales dashboard definition": [round(dash, 2),
            "SELECT round(sum(o.gross_amount) - coalesce(sum(r.refund_amount), 0), 2) FROM sales.order_header o "
            "LEFT JOIN sales.return_line r ON r.order_id = o.order_id WHERE o.status = 'COMPLETED' AND o.order_date BETWEEN '2026-07-01' AND '2026-09-30'"],
        "P06 Q2 FY26-27 net revenue, e-commerce export definition": [round(ecom, 2),
            "SELECT round(sum(o.gross_amount - o.discount_amount + o.tax_amount - coalesce(r.refunds, 0)), 2) FROM sales.order_header o "
            "LEFT JOIN (SELECT order_id, sum(refund_amount) AS refunds FROM sales.return_line GROUP BY order_id) r USING (order_id) "
            "WHERE o.status = 'COMPLETED' AND o.channel_id IN ('WEB', 'APP') AND o.order_ts::text >= '2026-07-01' AND o.order_ts::text <= '2026-09-30'"],
        "P07 orders with two promotions": [0,
            "SELECT count(*) FROM (SELECT order_id FROM sales.order_promotion GROUP BY order_id HAVING count(*) = 2) t"],
        "P08 store S03 region rows": [2, "SELECT count(*) FROM ref.store_region_history WHERE store_id = 'S03'"],
        "P10 ERP vendor numbers for G-SUP-0006": [2, "SELECT count(*) FROM mdm.supplier_crosswalk WHERE golden_key = 'G-SUP-0006' AND source_system = 'ERP'"],
        "P11 plants supplied by G-SUP-0006 today": [2,
            "SELECT count(DISTINCT a.plant_id) FROM supply.supply_agreement a JOIN mdm.supplier_crosswalk x ON x.source_system = 'ERP' "
            "AND x.source_id = a.vendor_id WHERE x.golden_key = 'G-SUP-0006' AND a.valid_from <= '2026-11-01' AND (a.valid_to IS NULL OR a.valid_to >= '2026-11-01')"],
        "P11 high-risk products exposed": [2,
            "SELECT count(DISTINCT p.article_id) FROM supply.private_label_product p JOIN supply.recipe r USING (article_id) "
            "JOIN supply.supply_agreement a ON a.ingredient_id = r.ingredient_id AND a.plant_id = p.plant_id "
            "JOIN mdm.supplier_crosswalk x ON x.source_system = 'ERP' AND x.source_id = a.vendor_id "
            "WHERE x.golden_key = 'G-SUP-0006' AND r.ingredient_id = 'I-CHIL' AND p.food_safety_class = 'HIGH' "
            "AND a.valid_from <= '2026-11-01' AND (a.valid_to IS NULL OR a.valid_to >= '2026-11-01')"],
        "P11 stores that received exposed products in the last 90 days": [sum(1 for e in exposed if e.startswith("S")),
            "SELECT count(DISTINCT to_site_id) FROM supply.dc_shipment WHERE article_id IN ('%s', '%s') AND to_site_id LIKE 'S%%' "
            "AND ship_date BETWEEN '2026-08-03' AND '2026-10-31'" % tuple(EXPOSED_PRODUCTS)],
        "P11 franchise partners that received exposed products in the last 90 days": [sum(1 for e in exposed if e.startswith("FP")),
            "SELECT count(DISTINCT to_site_id) FROM supply.dc_shipment WHERE article_id IN ('%s', '%s') AND to_site_id LIKE 'FP%%' "
            "AND ship_date BETWEEN '2026-08-03' AND '2026-10-31'" % tuple(EXPOSED_PRODUCTS)],
        "P11 former suppliers of red chilli powder": [1,
            "SELECT count(DISTINCT x.golden_key) FROM supply.supply_agreement a JOIN mdm.supplier_crosswalk x ON x.source_system = 'ERP' "
            "AND x.source_id = a.vendor_id WHERE a.ingredient_id = 'I-CHIL' AND a.valid_to < '2026-11-01'"],
        "P01 engaged customers, marketing (CRM profiles with a login, app open or email click in the last 90 days)": [len(seen90),
            "SELECT count(DISTINCT profile_id) FROM crm.engagement_event WHERE event_ts >= '2026-08-03' AND event_ts < '2026-11-01'"],
        "P01 engaged customers per person, as far as the crosswalk allows": [len(seen90_resolved),
            "SELECT count(DISTINCT coalesce(x.golden_key, e.profile_id)) FROM (SELECT DISTINCT profile_id FROM crm.engagement_event "
            "WHERE event_ts >= '2026-08-03' AND event_ts < '2026-11-01') e LEFT JOIN mdm.customer_crosswalk x ON x.source_system = 'CRM' AND x.source_id = e.profile_id"],
        "P13 documents in force on 31 October 2026, the day the Module 5 index is built": [
            sum(1 for v in versions if v[2] <= "2026-10-31" and (v[3] is None or v[3] > "2026-10-31")),
            "SELECT count(*) FROM docs.document_version WHERE effective_from <= '2026-10-31' AND (effective_to IS NULL OR effective_to > '2026-10-31')"],
        "P13 document versions that take effect on 1 November 2026": [sum(1 for v in versions if v[2] == "2026-11-01"),
            "SELECT count(*) FROM docs.document_version WHERE effective_from = '2026-11-01'"],
        "P13 withdrawn documents": [len(WITHDRAWN), "SELECT count(*) FROM docs.document WHERE withdrawn_on IS NOT NULL"],
        "P13 documents a customer care executive may not read": [
            len({d[0] for d in documents} - {a[0] for a in access_rows if a[1] == "customer_care"}),
            "SELECT count(*) FROM docs.document d WHERE NOT EXISTS (SELECT 1 FROM docs.document_access a WHERE a.doc_id = d.doc_id AND a.role = 'customer_care')"]},
}
# P07 count
promo_counts = defaultdict(int)
for o, _ in opromo:
    promo_counts[o] += 1
control["checks"]["P07 orders with two promotions"][0] = sum(1 for v in promo_counts.values() if v == 2)
for k, v in control["checks"].items():
    if isinstance(v[0], float):
        v[0] = round(v[0], 2)
assert control["checks"]["P11 stores that received exposed products in the last 90 days"][0] == 12
assert control["checks"]["P11 franchise partners that received exposed products in the last 90 days"][0] == 3
assert len({len(finance_accounts), marketing, len(service)}) == 3, "the three active-customer counts must differ"


# ---------------------------------------------------------------- write files
def main():
    DATA.mkdir(exist_ok=True)
    INIT.mkdir(exist_ok=True)
    for old in DATA.glob("*.csv"):
        old.unlink()
    schemas = sorted({n.split(".")[0] for n in TABLES})
    for name, (cols, rows) in TABLES.items():
        with open(DATA / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            for r in rows:
                w.writerow(["" if v is None else v for v in r])
    header = f"-- Veltra Retail course warehouse, version {VERSION}. Generated by generate.py; do not edit by hand.\n"
    (INIT / "01_schema.sql").write_text(header + "\n".join(f"CREATE SCHEMA {s};" for s in schemas) + "\n\n" +
                                        "\n\n".join(SCHEMA_SQL) + "\n", encoding="utf-8")
    load = [header, "SET client_min_messages = warning;"]
    for name, (cols, _) in TABLES.items():
        load.append(f"COPY {name} ({', '.join(cols)}) FROM '/warehouse-data/{name}.csv' WITH (FORMAT csv, HEADER true);")
    load.append(f"COMMENT ON SCHEMA ref IS '{VERSION}';")
    load.append("ANALYZE;")
    (INIT / "02_load.sql").write_text("\n".join(load) + "\n", encoding="utf-8")
    # Participants see the control file and the check output, so the planted problems are given neutral numbers there.
    # The numbered list below is printed for the course team; the design document has the same list.
    labelled = control["checks"]
    neutral = dict(control, checks={f"C{n:02d}": v for n, v in enumerate(labelled.values(), 1)})
    (HERE / "control.json").write_text(json.dumps(neutral, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    total = sum(len(r) for _, r in TABLES.values())
    print(f"Wrote {len(TABLES)} tables in {len(schemas)} schemas, {total:,} rows, version {VERSION}.")
    for n, (k, v) in enumerate(control["checks"].items(), 1):
        print(f"  C{n:02d} {k}: {v[0]}")
    print(f"  (not checked) engaged profiles belong to {len(seen90_people)} real people")


if __name__ == "__main__":
    main()
