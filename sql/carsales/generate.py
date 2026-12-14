"""Generate the car_sales sample database (PostgreSQL) with consistent, connected data.
Run: python generate.py  -> writes car_sales.sql next to this file. Seeded, so output is repeatable."""
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
OUT = Path(__file__).with_name("car_sales.sql")
START, END = date(2023, 1, 1), date(2025, 12, 31)

BRANDS = [  # name, country, popularity weight
    ("Maruti Suzuki", "India/Japan", 40), ("Hyundai", "South Korea", 15), ("Tata Motors", "India", 14),
    ("Mahindra", "India", 11), ("Toyota", "Japan", 6), ("Kia", "South Korea", 6), ("Honda", "Japan", 3),
    ("MG", "China/UK", 2), ("Skoda", "Czech Republic", 1.5), ("Volkswagen", "Germany", 1.5)]
# brand, model, body, fuel, transmission options, segment, approx. starting ex-showroom price (INR), launch year, weight
MODELS = [
    ("Maruti Suzuki", "Alto K10", "Hatchback", "Petrol", "MT/AMT", "Entry", 399000, 2022, 6),
    ("Maruti Suzuki", "Swift", "Hatchback", "Petrol", "MT/AMT", "Compact", 649000, 2018, 10),
    ("Maruti Suzuki", "Baleno", "Hatchback", "Petrol", "MT/AMT", "Premium Hatch", 666000, 2019, 9),
    ("Maruti Suzuki", "Dzire", "Sedan", "Petrol", "MT/AMT", "Compact Sedan", 679000, 2017, 8),
    ("Maruti Suzuki", "Brezza", "SUV", "Petrol", "MT/AT", "Compact SUV", 834000, 2022, 8),
    ("Maruti Suzuki", "Ertiga", "MPV", "Petrol", "MT/AT", "MPV", 869000, 2018, 6),
    ("Maruti Suzuki", "Grand Vitara", "SUV", "Hybrid", "MT/AT", "Midsize SUV", 1099000, 2022, 4),
    ("Hyundai", "Exter", "SUV", "Petrol", "MT/AMT", "Micro SUV", 613000, 2023, 5),
    ("Hyundai", "i20", "Hatchback", "Petrol", "MT/AT", "Premium Hatch", 704000, 2020, 5),
    ("Hyundai", "Venue", "SUV", "Petrol", "MT/AT", "Compact SUV", 794000, 2019, 6),
    ("Hyundai", "Creta", "SUV", "Diesel", "MT/AT", "Midsize SUV", 1100000, 2020, 9),
    ("Hyundai", "Verna", "Sedan", "Petrol", "MT/AT", "Midsize Sedan", 1100000, 2023, 3),
    ("Tata Motors", "Tiago", "Hatchback", "Petrol", "MT/AMT", "Entry", 565000, 2016, 5),
    ("Tata Motors", "Punch", "SUV", "Petrol", "MT/AMT", "Micro SUV", 613000, 2021, 8),
    ("Tata Motors", "Nexon", "SUV", "Petrol", "MT/AMT", "Compact SUV", 800000, 2017, 9),
    ("Tata Motors", "Nexon EV", "SUV", "Electric", "AT", "Compact SUV", 1249000, 2020, 4),
    ("Tata Motors", "Harrier", "SUV", "Diesel", "MT/AT", "Midsize SUV", 1549000, 2019, 3),
    ("Tata Motors", "Safari", "SUV", "Diesel", "MT/AT", "7-seat SUV", 1619000, 2021, 2),
    ("Mahindra", "XUV 3XO", "SUV", "Petrol", "MT/AT", "Compact SUV", 779000, 2024, 4),
    ("Mahindra", "Bolero", "SUV", "Diesel", "MT", "Utility", 989000, 2011, 4),
    ("Mahindra", "Thar", "SUV", "Diesel", "MT/AT", "Off-road", 1135000, 2020, 4),
    ("Mahindra", "Scorpio-N", "SUV", "Diesel", "MT/AT", "7-seat SUV", 1385000, 2022, 6),
    ("Mahindra", "XUV700", "SUV", "Diesel", "MT/AT", "7-seat SUV", 1399000, 2021, 6),
    ("Toyota", "Glanza", "Hatchback", "Petrol", "MT/AMT", "Premium Hatch", 686000, 2019, 3),
    ("Toyota", "Urban Cruiser Hyryder", "SUV", "Hybrid", "MT/AT", "Midsize SUV", 1114000, 2022, 4),
    ("Toyota", "Innova Crysta", "MPV", "Diesel", "MT", "Premium MPV", 1999000, 2016, 4),
    ("Toyota", "Fortuner", "SUV", "Diesel", "MT/AT", "Full-size SUV", 3343000, 2016, 2),
    ("Kia", "Sonet", "SUV", "Petrol", "MT/AT", "Compact SUV", 799000, 2020, 5),
    ("Kia", "Carens", "MPV", "Petrol", "MT/AT", "MPV", 1052000, 2022, 3),
    ("Kia", "Seltos", "SUV", "Diesel", "MT/AT", "Midsize SUV", 1099000, 2019, 5),
    ("Honda", "Amaze", "Sedan", "Petrol", "MT/CVT", "Compact Sedan", 719000, 2018, 4),
    ("Honda", "City", "Sedan", "Petrol", "MT/CVT", "Midsize Sedan", 1182000, 2020, 4),
    ("Honda", "Elevate", "SUV", "Petrol", "MT/CVT", "Midsize SUV", 1158000, 2023, 3),
    ("MG", "Comet EV", "Hatchback", "Electric", "AT", "Micro EV", 699000, 2023, 3),
    ("MG", "Astor", "SUV", "Petrol", "MT/CVT", "Midsize SUV", 999000, 2021, 2),
    ("MG", "Hector", "SUV", "Petrol", "MT/CVT", "Midsize SUV", 1399000, 2019, 3),
    ("Skoda", "Slavia", "Sedan", "Petrol", "MT/AT", "Midsize Sedan", 1069000, 2022, 3),
    ("Skoda", "Kushaq", "SUV", "Petrol", "MT/AT", "Midsize SUV", 1099000, 2021, 3),
    ("Volkswagen", "Virtus", "Sedan", "Petrol", "MT/AT", "Midsize Sedan", 1156000, 2022, 3),
    ("Volkswagen", "Taigun", "SUV", "Petrol", "MT/AT", "Midsize SUV", 1170000, 2021, 3)]
VARIANTS = [("Base", 1.00, 0.30), ("Mid", 1.16, 0.35), ("Top", 1.32, 0.25), ("Top AT", 1.45, 0.10)]
COLORS = ["White", "Silver", "Grey", "Black", "Red", "Blue", "Brown", "Orange"]
CITIES = [("Hyderabad", "Telangana", "South"), ("Bengaluru", "Karnataka", "South"), ("Chennai", "Tamil Nadu", "South"),
          ("Kochi", "Kerala", "South"), ("Mumbai", "Maharashtra", "West"), ("Pune", "Maharashtra", "West"),
          ("Ahmedabad", "Gujarat", "West"), ("Delhi", "Delhi", "North"), ("Jaipur", "Rajasthan", "North"),
          ("Lucknow", "Uttar Pradesh", "North"), ("Chandigarh", "Chandigarh", "North"), ("Kolkata", "West Bengal", "East"),
          ("Bhubaneswar", "Odisha", "East"), ("Indore", "Madhya Pradesh", "Central")]
FIRST_M = ["Aarav", "Vivaan", "Arjun", "Rohan", "Karthik", "Rahul", "Sai", "Vikram", "Aditya", "Nikhil", "Suresh",
           "Manoj", "Ravi", "Pranav", "Harsha", "Imran", "Joseph", "Gurpreet", "Ankit", "Deepak"]
FIRST_F = ["Ananya", "Diya", "Priya", "Sneha", "Kavya", "Meera", "Lakshmi", "Pooja", "Nisha", "Fatima", "Riya",
           "Sanjana", "Divya", "Swathi", "Harini", "Neha", "Aisha", "Simran", "Anjali", "Shreya"]
LAST = ["Sharma", "Reddy", "Iyer", "Nair", "Patel", "Gupta", "Singh", "Kumar", "Rao", "Das", "Menon", "Joshi",
        "Verma", "Khan", "Mehta", "Naidu", "Pillai", "Banerjee", "Chowdary", "Kapoor"]
LENDERS = [("SBI", 8.75), ("HDFC Bank", 9.40), ("ICICI Bank", 9.10), ("Axis Bank", 9.30), ("Kotak Mahindra Bank", 9.25),
           ("Bank of Baroda", 8.90), ("Mahindra Finance", 10.75), ("Tata Capital", 10.50)]
VIN_CHARS = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"


def rand_date(a, b):
    return a + timedelta(days=random.randint(0, (b - a).days))


def festive_date():
    """Sale dates with India's festive peak (Oct-Nov) and March year-end push."""
    while True:
        d = rand_date(START, END)
        w = 2.2 if d.month in (10, 11) else 1.4 if d.month == 3 else 0.8 if d.month in (6, 7) else 1.0
        if random.random() < w / 2.2:
            return d


def sql(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


# --- reference data -------------------------------------------------------
manufacturers = [(i + 1, b[0], b[1]) for i, b in enumerate(BRANDS)]
brand_id = {b[1]: b[0] for b in manufacturers}
models = [(i + 1, brand_id[m[0]], m[1], m[2], m[3], m[4], m[5], m[6], m[7]) for i, m in enumerate(MODELS)]
model_weight = {i + 1: m[8] for i, m in enumerate(MODELS)}

dealerships, dealer_by_brand = [], {}
for b in manufacturers:  # each dealership sells one brand (as in India); popular brands have more outlets
    n = 6 if b[1] == "Maruti Suzuki" else 4 if b[1] in ("Hyundai", "Tata Motors", "Mahindra") else 2
    for city, state, region in random.sample(CITIES, n):
        did = len(dealerships) + 1
        dealerships.append((did, f"{b[1]} {city} {random.choice(['Central', 'Motors', 'Auto', 'Highway', 'City'])}",
                            b[0], city, state, region, rand_date(date(2010, 1, 1), date(2021, 12, 31))))
        dealer_by_brand.setdefault(b[0], []).append(did)

employees, sellers = [], {}
emails = set()
for d in dealerships:
    for role, count in (("Sales Manager", 1), ("Sales Executive", random.randint(4, 7)), ("Finance Officer", 1)):
        for _ in range(count):
            eid = len(employees) + 1
            fn = random.choice(FIRST_M + FIRST_F); ln = random.choice(LAST)
            email = f"{fn}.{ln}.{eid}@dealer.example".lower()
            hire = rand_date(max(d[6], date(2015, 1, 1)), date(2025, 6, 30))
            employees.append((eid, d[0], fn, ln, role, hire, email))
            if role != "Finance Officer":
                sellers.setdefault(d[0], []).append((eid, hire))

customers, phones = [], set()
for cid in range(1, 8001):
    female = random.random() < 0.32
    fn = random.choice(FIRST_F if female else FIRST_M); ln = random.choice(LAST)
    city, state, _ = random.choice(CITIES)
    while (phone := f"9{random.randint(100000000, 999999999)}") in phones:
        pass
    phones.add(phone)
    dob = rand_date(date(1956, 1, 1), date(2002, 12, 31))
    customers.append([cid, fn, ln, "F" if female else "M", dob, phone, f"{fn}.{ln}{cid}@mail.example".lower(),
                      city, state, None])

# --- vehicles and sales -----------------------------------------------------
vins, vehicles, sales, loans = set(), [], [], []
mids, mweights = list(model_weight), list(model_weight.values())
model_by_id = {m[0]: m for m in models}
cust_queue = list(range(1, 8001)) + random.sample(range(1, 8001), 2000)  # 2000 repeat buyers -> 10000 sales
random.shuffle(cust_queue)


def new_vehicle(model, dealer, arrival, year):
    while (vin := "MA" + "".join(random.choice(VIN_CHARS) for _ in range(15))) in vins:
        pass
    vins.add(vin)
    vname, mult, _ = random.choices(VARIANTS, weights=[v[2] for v in VARIANTS])[0]
    if vname == "Top AT" and model[5] == "MT":
        vname, mult = "Top", 1.32
    msrp = round(model[7] * mult * (1 + 0.04 * (year - 2023)) / 1000) * 1000
    vid = len(vehicles) + 1
    vehicles.append([vid, vin, model[0], year, vname, random.choice(COLORS), msrp, dealer, arrival, "In Stock"])
    return vehicles[-1]


for sid in range(1, 10001):
    while True:
        model = model_by_id[random.choices(mids, weights=mweights)[0]]
        sale_date = festive_date()
        if sale_date.year >= model[8]:
            break
    dealer = random.choice(dealer_by_brand[model[1]])
    staff = [e for e in sellers[dealer] if e[1] <= sale_date] or [min(sellers[dealer], key=lambda e: e[1])]
    if staff[0][1] > sale_date:  # nobody hired yet: move the sale after the first hire
        sale_date = staff[0][1] + timedelta(days=random.randint(1, 60))
    emp = random.choice(staff)[0]
    year = sale_date.year if sale_date.month > 2 or random.random() < 0.6 else sale_date.year - 1
    year = max(year, model[8])
    arrival = sale_date - timedelta(days=random.randint(3, 90))
    v = new_vehicle(model, dealer, arrival, year)
    v[9] = "Sold"
    cid = cust_queue[sid - 1]
    cust = customers[cid - 1]
    if sale_date - cust[4] < timedelta(days=365 * 21):  # buyer must be 21+: make them older
        cust[4] = sale_date - timedelta(days=365 * random.randint(22, 50))
    cust[9] = min(cust[9] or sale_date, sale_date)
    list_price = v[6]
    discount = round(list_price * random.choice([0, 0, 0.01, 0.02, 0.03, 0.05, 0.08]) / 500) * 500
    if sale_date.month in (10, 11):
        discount = round((discount + list_price * 0.01) / 500) * 500
    trade_in = round(random.uniform(150000, 600000) / 1000) * 1000 if random.random() < 0.18 else 0
    sale_price = list_price - discount
    trade_in = min(trade_in, round(sale_price * 0.4 / 1000) * 1000)  # trade-in at most 40% of price
    method = random.choices(["Loan", "Cash"], weights=[68, 32])[0]
    sales.append((sid, v[0], cid, emp, dealer, sale_date, list_price, discount, sale_price, trade_in, method))
    if method == "Loan":
        lender, base_rate = random.choice(LENDERS)
        rate = round(base_rate + random.choice([0, 0.25, 0.5, 0.75]), 2)
        down = round(sale_price * random.uniform(0.10, 0.30) / 1000) * 1000
        principal = sale_price - trade_in - down
        months = random.choice([36, 48, 60, 60, 72, 84])
        r = rate / 1200
        emi = round(principal * r * (1 + r) ** months / ((1 + r) ** months - 1))
        loans.append((len(loans) + 1, sid, lender, down, principal, rate, months, emi,
                      sale_date - timedelta(days=random.randint(1, 10))))

for d in dealerships:  # unsold stock at each dealership
    brand_models = [m for m in models if m[1] == d[2] and m[8] <= 2025]
    for _ in range(random.randint(20, 45)):
        new_vehicle(random.choice(brand_models), d[0], rand_date(date(2025, 10, 1), END), 2025)
for c in customers:  # customer record created up to 30 days before their first purchase
    c[9] = c[9] - timedelta(days=random.randint(0, 30))

# --- consistency checks -----------------------------------------------------
veh = {v[0]: v for v in vehicles}; emp_by = {e[0]: e for e in employees}; dl = {d[0]: d for d in dealerships}
assert len(sales) == 10000 and len({s[1] for s in sales}) == 10000
for s in sales:
    v, e = veh[s[1]], emp_by[s[3]]
    assert v[7] == s[4] == e[1] and e[4] != "Finance Officer" and e[5] <= s[5]
    assert v[8] < s[5] and v[3] <= s[5].year + 0 and v[3] >= model_by_id[v[2]][8]
    assert model_by_id[v[2]][1] == dl[s[4]][2] and s[8] == s[6] - s[7] and v[9] == "Sold"
    c = customers[s[2] - 1]
    assert c[9] <= s[5] and (s[5] - c[4]).days >= 365 * 21
for l in loans:
    s = sales[l[1] - 1]
    assert l[4] == s[8] - s[9] - l[3] > 0 and l[8] <= s[5]
assert len(vins) == len(vehicles)

# --- write SQL ------------------------------------------------------------------
TABLES = {
    "manufacturers": ("manufacturer_id INT PRIMARY KEY, name TEXT NOT NULL UNIQUE, country TEXT NOT NULL", manufacturers),
    "models": (("model_id INT PRIMARY KEY, manufacturer_id INT NOT NULL REFERENCES manufacturers, name TEXT NOT NULL, "
               "body_type TEXT NOT NULL, fuel_type TEXT NOT NULL, transmission TEXT NOT NULL, segment TEXT NOT NULL, "
               "base_price_inr INT NOT NULL CHECK (base_price_inr > 0), launch_year INT NOT NULL"), models),
    "dealerships": (("dealership_id INT PRIMARY KEY, name TEXT NOT NULL, manufacturer_id INT NOT NULL REFERENCES manufacturers, "
                    "city TEXT NOT NULL, state TEXT NOT NULL, region TEXT NOT NULL, opened_on DATE NOT NULL"), dealerships),
    "employees": (("employee_id INT PRIMARY KEY, dealership_id INT NOT NULL REFERENCES dealerships, first_name TEXT NOT NULL, "
                  "last_name TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('Sales Manager','Sales Executive','Finance Officer')), "
                  "hire_date DATE NOT NULL, email TEXT NOT NULL UNIQUE"), employees),
    "customers": (("customer_id INT PRIMARY KEY, first_name TEXT NOT NULL, last_name TEXT NOT NULL, gender CHAR(1) NOT NULL, "
                  "date_of_birth DATE NOT NULL, phone TEXT NOT NULL UNIQUE, email TEXT NOT NULL UNIQUE, city TEXT NOT NULL, "
                  "state TEXT NOT NULL, created_on DATE NOT NULL"), customers),
    "vehicles": (("vehicle_id INT PRIMARY KEY, vin CHAR(17) NOT NULL UNIQUE, model_id INT NOT NULL REFERENCES models, "
                 "model_year INT NOT NULL, variant TEXT NOT NULL, color TEXT NOT NULL, msrp_inr INT NOT NULL, "
                 "dealership_id INT NOT NULL REFERENCES dealerships, arrival_date DATE NOT NULL, "
                 "status TEXT NOT NULL CHECK (status IN ('Sold','In Stock'))"), vehicles),
    "sales": (("sale_id INT PRIMARY KEY, vehicle_id INT NOT NULL UNIQUE REFERENCES vehicles, "
              "customer_id INT NOT NULL REFERENCES customers, employee_id INT NOT NULL REFERENCES employees, "
              "dealership_id INT NOT NULL REFERENCES dealerships, sale_date DATE NOT NULL, list_price INT NOT NULL, "
              "discount INT NOT NULL CHECK (discount >= 0), sale_price INT NOT NULL, trade_in_value INT NOT NULL DEFAULT 0, "
              "payment_method TEXT NOT NULL CHECK (payment_method IN ('Cash','Loan')), "
              "CHECK (sale_price = list_price - discount)"), sales),
    "loans": (("loan_id INT PRIMARY KEY, sale_id INT NOT NULL UNIQUE REFERENCES sales, lender TEXT NOT NULL, "
              "down_payment INT NOT NULL, principal INT NOT NULL CHECK (principal > 0), interest_rate NUMERIC(5,2) NOT NULL, "
              "tenure_months INT NOT NULL, emi INT NOT NULL, approved_on DATE NOT NULL"), loans),
}
with OUT.open("w", encoding="utf-8") as f:
    f.write("-- Car sales sample database (India, 2023-2025). Generated by generate.py (seed 42).\n"
            "-- Prices are approximate starting ex-showroom figures for illustration, not official prices.\n"
            "BEGIN;\nDROP TABLE IF EXISTS loans, sales, vehicles, customers, employees, dealerships, models, manufacturers CASCADE;\n")
    for name, (cols, rows) in TABLES.items():
        f.write(f"\nCREATE TABLE {name} ({cols});\n")
        for i in range(0, len(rows), 1000):
            f.write(f"INSERT INTO {name} VALUES\n" + ",\n".join("(" + ", ".join(sql(v) for v in r) + ")"
                                                              for r in rows[i:i + 1000]) + ";\n")
    f.write("\nCREATE INDEX ON sales (sale_date);\nCREATE INDEX ON sales (customer_id);\nCREATE INDEX ON sales (dealership_id);\n"
            "CREATE INDEX ON vehicles (model_id);\nCOMMIT;\n")
for name, (_, rows) in TABLES.items():
    print(f"{name:14} {len(rows):6} rows")
print("written", OUT, OUT.stat().st_size // 1024, "KB")


# --- extra outputs: empty-table schema, one CSV per table, and an Excel workbook ---------
import csv


def columns(defn):
    """Column names from a CREATE TABLE body (skips table-level CHECK constraints)."""
    parts, depth, cur = [], 0, ""
    for ch in defn:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(cur.strip()); cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return [p.split()[0] for p in parts if not p.upper().startswith("CHECK")]


base = OUT.parent
(base / "schema.sql").write_text(
    "-- Empty tables for the CSV import. Run this first, then import the CSVs in the numbered order.\n"
    "DROP TABLE IF EXISTS loans, sales, vehicles, customers, employees, dealerships, models, manufacturers CASCADE;\n"
    + "".join(f"\nCREATE TABLE {n} ({c});\n" for n, (c, _) in TABLES.items()), encoding="utf-8")
csv_dir = base / "csv"
csv_dir.mkdir(exist_ok=True)
for i, (name, (cols, rows)) in enumerate(TABLES.items(), 1):
    with (csv_dir / f"{i}_{name}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(columns(cols))
        w.writerows([[("" if v is None else v) for v in r] for r in rows])
try:
    from openpyxl import Workbook
    wb = Workbook(); wb.remove(wb.active)
    for name, (cols, rows) in TABLES.items():
        ws = wb.create_sheet(name)
        ws.append(columns(cols))
        for r in rows:
            ws.append(list(r))
        ws.freeze_panes = "A2"
    wb.save(base / "car_sales.xlsx")
    print("written car_sales.xlsx")
except ImportError:
    print("openpyxl not installed: skipped car_sales.xlsx")
print("written schema.sql and csv/")
