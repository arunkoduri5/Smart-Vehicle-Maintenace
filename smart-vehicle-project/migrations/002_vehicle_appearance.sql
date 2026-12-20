ALTER TABLE vehicles ADD COLUMN color TEXT NOT NULL DEFAULT '#245673';
ALTER TABLE vehicles ADD COLUMN viewer_model TEXT;
ALTER TABLE vehicles ADD COLUMN demo_key TEXT;
CREATE UNIQUE INDEX ix_vehicle_demo_key ON vehicles(user_id,demo_key) WHERE demo_key IS NOT NULL;
