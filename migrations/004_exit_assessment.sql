ALTER TABLE debt DROP CONSTRAINT debt_status_check;
ALTER TABLE debt ALTER COLUMN amount DROP NOT NULL;
ALTER TABLE debt ADD CONSTRAINT debt_status_check CHECK(status IN ('paid_simulated','unpaid','pending_assessment'));
ALTER TABLE debt ADD CONSTRAINT debt_amount_status CHECK((status='pending_assessment' AND amount IS NULL) OR (status<>'pending_assessment' AND amount IS NOT NULL));
ALTER TABLE debt ADD COLUMN tariff_version_id integer REFERENCES tariff_version,
 ADD COLUMN coefficient numeric(4,2), ADD COLUMN occupancy numeric;
