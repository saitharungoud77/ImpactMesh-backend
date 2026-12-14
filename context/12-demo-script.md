# 12 · Demo script

Start the three terminals first (README). Discover is open; **Start investigation** asks you to sign in (admin or a
reviewer) and opens Connect. Reset the scenario before every run.

## A. Demo story (about 5 minutes)

1. **Discover** (`/`): the pitch, the five agents around the 3D core, the eight steps. Inside the app, the round chat button (bottom right) answers questions about the page and its problems.
2. **Connect** (`/connect`): make the Demo database active, press **Reset demo scenario**. It reports `ETL run failed`
   and `84 x 502, 40 x 200`. Point at PostgreSQL via MCP (read-only), the APIs, the failed pipeline, the indexed docs.
   Optional: switch on a chaos switch (for example "Drop a field" on payments-api).
3. **Command Center** (`/command`): keep the suggested prompt and all three agents, press **Run investigation**.
4. **Live Investigation**: three detection agents in parallel, then Root Cause and Resolution; each finding appears live.
5. **Report**: health score (now counts the API and pipeline problems too), the 4-step chain (vendor file -> ETL -> NULL customer_id -> 502s), cited documents,
   affected records, evidence rows.
6. **Fix & Validate**: approve in order, each with "I reviewed this change".
   Fix 1 (pipeline): new run turns **success**. Fix 2 (API replay): 84 x 200. SQL fixes show dry-run counts;
   schema changes show rollback SQL. Then **Re-scan and validate**: the score rises. **Save to knowledge base**.
7. **History**: the investigation and the knowledge entry. **Settings** (gear): light theme.

## B. Your own data: car sales (3 minutes)

One-time setup: `backend/sql/carsales/stock_pipeline_setup.sql` on carsales in pgAdmin; inventory-api on 8103.

1. **Connect**: carsales active, **Reset car-sales scenario** -> "success then failed ... 60 x 502".
2. **Command Center**: "Car price quotes are failing at the dealerships..." with all three agents.
3. **Report**: renamed `on_road_price_inr` -> failed `etl_vehicle_stock` -> vehicles with no price -> 60 x 502.
4. **Fix & Validate**: approve the pipeline fix and the replay (SQL fixes are suggestions on carsales), validate.

## C. Prevent (2 minutes)

1. **Monitoring**: switch the drift guard on for `etl_vehicle_stock`, press **Simulate vendor file change**.
2. The run is **blocked**, nothing loads, the bell shows an alert. Press **Map ... and re-run**.
3. Add a scheduled check for carsales (every 5 minutes), press **Run now**, show the health trend and alerts.
(After Map, the alias is saved; reset the car-sales scenario to repeat the drift demo.)

## D. Data Quality page (3 minutes)

1. **Data Quality -> New pipeline**: source carsales, table `customers`, key `customer_id`, tick all columns, Save.
2. **Check a file**: a test file such as `customers_new_batch.csv` (kept outside the project; a duplicate, an empty city, bad dates, an existing customer). Show the column comparison and the quality
   report (expand an issue to see row numbers). Point out: nothing has been written yet.
3. Choose **Load clean rows only**, tick "I reviewed this data", Approve. Show loaded vs held back, and the held rows.
