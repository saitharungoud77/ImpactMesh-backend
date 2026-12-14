# Car sales sample database (India, 2023-2025)

`car_sales.sql` creates 8 connected tables in PostgreSQL. `generate.py` rebuilds it (seed 42, same output every time).
Prices are approximate starting ex-showroom figures for illustration, not official prices.

| Table | Rows | What it holds |
|---|---|---|
| manufacturers | 10 | Maruti Suzuki, Hyundai, Tata Motors, Mahindra, Toyota, Kia, Honda, MG, Skoda, Volkswagen |
| models | 40 | Body type, fuel, transmission, segment, base price, launch year |
| dealerships | 30 | One brand each (as in India), 14 cities, 5 regions |
| employees | 226 | Sales managers, sales executives, finance officers per dealership |
| customers | 8,000 | Name, gender, date of birth, phone, email, city |
| vehicles | 10,987 | VIN, model, model year, variant, colour, price, dealership; 10,000 sold + 987 in stock |
| sales | 10,000 | Date, list price, discount, sale price, trade-in, cash or loan |
| loans | 6,829 | Lender, down payment, principal, interest rate, tenure, EMI |

## How the tables connect

```
manufacturers 1─* models 1─* vehicles *─1 dealerships *─1 manufacturers
                               │ 1                │ 1
                               │                  *
                               1               employees
                             sales *─1 customers   │ 1
                               │ *─────────────────┘ (employee who sold it)
                               │ 1
                               0..1 loans
```

## Rules the data follows (checked by generate.py before writing)

- Every sale is one unique vehicle, sold at that vehicle's dealership, by a sales person of that dealership hired before the sale date.
- A dealership only stocks its own brand's models; model year is never before the model's launch.
- The vehicle arrives 3-90 days before it is sold; `sale_price = list_price - discount`.
- Customers are 21+ on the sale date; 2,000 customers bought twice; the customer record exists before the first purchase.
- `loans.principal = sale_price - trade_in_value - down_payment`; EMI uses the standard reducing-balance formula.
- More sales in October-November (festive season) and March (year-end); bigger discounts in the festive months.

## Load it (Windows, local PostgreSQL 18)

```powershell
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
& $psql -U postgres -h localhost -c "CREATE DATABASE carsales OWNER impactmesh"      # postgres password
& $psql -U impactmesh -h localhost -d carsales -f "backend\sql\carsales\car_sales.sql"   # password: impactmesh
```
Or in pgAdmin: right-click Databases → Create → Database `carsales` (owner impactmesh), then Query Tool → Open File → `car_sales.sql` → F5.

## Or import the CSV files in pgAdmin (the Excel-style way)

`car_sales.xlsx` has one sheet per table to look at in Excel. pgAdmin imports CSV, so use the files in `csv/`.
1. Create database `carsales` (owner impactmesh).
2. Query Tool on `carsales` → open `schema.sql` → F5 (creates the 8 empty tables).
3. Refresh Tables, then for each table in the numbered order 1 → 8: right-click → Import/Export Data →
   Import, file `csv/<n>_<table>.csv`, format csv, Header on, delimiter `,` → OK.
Import the CSVs as given: re-saving them from Excel can change the date format and break the import.
