-- One-time setup for the ImpactMesh car-sales scenario (etl_vehicle_stock + inventory-api).
-- Run in pgAdmin on the carsales database, connected as postgres (or the database owner).
-- It adds the dealer stock table the ETL loads into and lets the ImpactMesh connection use it.

CREATE TABLE IF NOT EXISTS public.vehicle_stock (
    vin               char(17) PRIMARY KEY,
    dealership_id     int  NOT NULL,
    model_id          int  NOT NULL,
    on_road_price_inr int,                 -- nullable on purpose: the weakness the scenario exposes
    stock_date        date NOT NULL,
    batch_id          int  NOT NULL        -- the ETL run that loaded the row
);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.vehicle_stock TO PUBLIC;
GRANT SELECT ON public.vehicles TO PUBLIC;
