-- Shared lock also protects capacity when writing through a SQL client.
CREATE FUNCTION cross_capacity_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(7624102);
 IF TG_TABLE_NAME='capacity_hold' THEN
   IF NEW.active AND NEW.expires_at>clock_timestamp() AND EXISTS(
     SELECT 1 FROM rezervacia WHERE stav IN ('potvrdena','prebieha')
     AND (miesto_id=NEW.slot_id OR vozidlo_id=NEW.vehicle_id)
     AND tstzrange(zaciatok,koniec,'[)') && tstzrange(NEW.starts_at,NEW.ends_at,'[)'))
   THEN RAISE EXCEPTION 'Hold conflicts with reservation' USING ERRCODE='23P01'; END IF;
 ELSE
   IF NEW.stav IN ('potvrdena','prebieha') AND EXISTS(
     SELECT 1 FROM capacity_hold WHERE active AND expires_at>clock_timestamp() AND quote_id<>NEW.poziadavka
     AND (slot_id=NEW.miesto_id OR vehicle_id=NEW.vozidlo_id)
     AND tstzrange(starts_at,ends_at,'[)') && tstzrange(NEW.zaciatok,NEW.koniec,'[)'))
   THEN RAISE EXCEPTION 'Reservation conflicts with hold' USING ERRCODE='23P01'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER cross_hold BEFORE INSERT OR UPDATE ON capacity_hold FOR EACH ROW EXECUTE FUNCTION cross_capacity_guard();
CREATE TRIGGER cross_reservation BEFORE INSERT OR UPDATE ON rezervacia FOR EACH ROW EXECUTE FUNCTION cross_capacity_guard();
ALTER TABLE rezervacia ADD CONSTRAINT passage_consistency CHECK(
 (stav='prebieha' AND entry_at IS NOT NULL AND exit_at IS NULL) OR
 (stav='ukoncena' AND entry_at IS NOT NULL AND exit_at>=entry_at) OR
 (stav NOT IN ('prebieha','ukoncena') AND entry_at IS NULL AND exit_at IS NULL));
CREATE TRIGGER immutable_sensor_event BEFORE UPDATE OR DELETE ON sensor_event FOR EACH ROW EXECUTE FUNCTION chran_platbu();
CREATE TRIGGER immutable_passage_event BEFORE UPDATE OR DELETE ON passage_event FOR EACH ROW EXECUTE FUNCTION chran_platbu();
CREATE TRIGGER immutable_debt BEFORE UPDATE OR DELETE ON debt FOR EACH ROW EXECUTE FUNCTION chran_platbu();
