ALTER TABLE tariff_version ADD COLUMN bands jsonb NOT NULL DEFAULT '[{"from":0,"to":30,"factor":0.9},{"from":30,"to":70,"factor":1},{"from":70,"to":90,"factor":1.25},{"from":90,"to":100,"factor":1.5}]';
CREATE FUNCTION validate_tariff_bands() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE band jsonb; last_end numeric:=0; lower_bound numeric; upper_bound numeric; factor numeric;
BEGIN
 IF jsonb_typeof(NEW.bands)<>'array' OR jsonb_array_length(NEW.bands)=0 THEN RAISE EXCEPTION 'Empty tariff bands' USING ERRCODE='23514'; END IF;
 FOR band IN SELECT value FROM jsonb_array_elements(NEW.bands) LOOP
  lower_bound:=(band->>'from')::numeric; upper_bound:=(band->>'to')::numeric; factor:=(band->>'factor')::numeric;
  IF lower_bound IS NULL OR upper_bound IS NULL OR factor IS NULL OR lower_bound<>last_end OR upper_bound<=lower_bound OR upper_bound>100 OR factor<=0 OR factor>99.99 OR factor<>round(factor,2)
  THEN RAISE EXCEPTION 'Tariff bands must cover 0..100 without gaps or overlaps' USING ERRCODE='23514'; END IF;
  last_end:=upper_bound;
 END LOOP;
 IF last_end<>100 THEN RAISE EXCEPTION 'Incomplete tariff bands' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER valid_tariff_bands BEFORE INSERT ON tariff_version FOR EACH ROW EXECUTE FUNCTION validate_tariff_bands();
ALTER TABLE quote ALTER COLUMN slot_id DROP NOT NULL;
ALTER TABLE capacity_hold ALTER COLUMN slot_id DROP NOT NULL;
ALTER TABLE rezervacia DROP CONSTRAINT assigned_slot;
ALTER TABLE rezervacia ADD CONSTRAINT assigned_slot CHECK((stav='zamietnuta' AND miesto_id IS NULL) OR stav IN ('potvrdena','zrusena','prepadnuta') OR (stav IN ('prebieha','ukoncena') AND miesto_id IS NOT NULL));
ALTER TABLE parkovacie_miesto ADD COLUMN floor integer NOT NULL DEFAULT 0,
 ADD COLUMN map_x integer NOT NULL DEFAULT 0, ADD COLUMN map_y integer NOT NULL DEFAULT 0,
 ADD COLUMN entry_distance integer NOT NULL DEFAULT 0 CHECK(entry_distance>=0);
-- Stable demo geometry. Existing labels/identities and reservations are preserved.
UPDATE parkovacie_miesto SET map_x=(id-1)%4,map_y=(id-1)/4,entry_distance=id*10;

CREATE FUNCTION capacity_peak(a timestamptz,b timestamptz,skip_res integer DEFAULT NULL,skip_quote uuid DEFAULT NULL)
RETURNS integer LANGUAGE sql VOLATILE AS $$
 WITH intervals AS (
 SELECT greatest(zaciatok,a) s,least(koniec,b) e FROM rezervacia
 WHERE stav IN ('potvrdena','prebieha') AND (skip_res IS NULL OR id<>skip_res)
 AND tstzrange(zaciatok,koniec,'[)') && tstzrange(a,b,'[)')
 UNION ALL SELECT greatest(starts_at,a),least(ends_at,b) FROM capacity_hold
 WHERE active AND expires_at>clock_timestamp() AND (skip_quote IS NULL OR quote_id<>skip_quote)
 AND tstzrange(starts_at,ends_at,'[)') && tstzrange(a,b,'[)')),
 events AS(SELECT s t,1 delta FROM intervals UNION ALL SELECT e,-1 FROM intervals),
 grouped AS(SELECT t,sum(delta) delta FROM events GROUP BY t),
 load AS(SELECT sum(delta) OVER(ORDER BY t) n FROM grouped)
 SELECT coalesce(max(n),0)::integer FROM load
$$;
CREATE OR REPLACE FUNCTION cross_capacity_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE a timestamptz; b timestamptz; vid integer; skip_id integer; skip_q uuid; capacity integer;
BEGIN
 PERFORM pg_advisory_xact_lock(7624102);
 IF TG_TABLE_NAME='capacity_hold' THEN
  IF NOT NEW.active OR NEW.expires_at<=clock_timestamp() THEN RETURN NEW; END IF;
  a:=NEW.starts_at; b:=NEW.ends_at; vid:=NEW.vehicle_id; skip_q:=NEW.quote_id;
 ELSE
  IF NEW.stav NOT IN ('potvrdena','prebieha') THEN RETURN NEW; END IF;
  a:=NEW.zaciatok; b:=NEW.koniec; vid:=NEW.vozidlo_id; skip_id:=NEW.id; skip_q:=NEW.poziadavka;
 END IF;
 SELECT count(*) INTO capacity FROM parkovacie_miesto WHERE aktivne;
 IF capacity_peak(a,b,skip_id,skip_q)+1>capacity THEN
  RAISE EXCEPTION 'Interval capacity exhausted' USING ERRCODE='23P01'; END IF;
 IF EXISTS(SELECT 1 FROM rezervacia WHERE vozidlo_id=vid AND stav IN ('potvrdena','prebieha')
   AND (skip_id IS NULL OR id<>skip_id) AND tstzrange(zaciatok,koniec,'[)') && tstzrange(a,b,'[)'))
 OR EXISTS(SELECT 1 FROM capacity_hold WHERE vehicle_id=vid AND active AND expires_at>clock_timestamp()
   AND quote_id<>skip_q AND tstzrange(starts_at,ends_at,'[)') && tstzrange(a,b,'[)'))
 THEN RAISE EXCEPTION 'Vehicle overlap' USING ERRCODE='23P01'; END IF;
 RETURN NEW;
END $$;
CREATE FUNCTION protect_capacity_configuration() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE n integer;
BEGIN
 PERFORM pg_advisory_xact_lock(7624102);
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Use operational disable, never delete slots' USING ERRCODE='23514'; END IF;
 IF OLD.aktivne AND NOT NEW.aktivne THEN
  SELECT count(*)-1 INTO n FROM parkovacie_miesto WHERE aktivne;
  IF capacity_peak('-infinity','infinity')>n OR EXISTS(SELECT 1 FROM rezervacia WHERE miesto_id=OLD.id AND stav IN ('potvrdena','prebieha'))
  THEN RAISE EXCEPTION 'Disabling slot would invalidate booked capacity' USING ERRCODE='23514'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER slot_capacity_guard BEFORE UPDATE OR DELETE ON parkovacie_miesto FOR EACH ROW EXECUTE FUNCTION protect_capacity_configuration();
CREATE OR REPLACE FUNCTION chran_rezervaciu() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'History cannot be deleted' USING ERRCODE='23514'; END IF;
 IF (NEW.poziadavka,NEW.tarifa_id,NEW.zaciatok,NEW.koniec,NEW.sadzba,NEW.cena,NEW.formula_version,NEW.tariff_version_id,NEW.coefficient,NEW.occupancy,NEW.quote_expires_at,NEW.testovaci,NEW.vytvorena)
 IS DISTINCT FROM (OLD.poziadavka,OLD.tarifa_id,OLD.zaciatok,OLD.koniec,OLD.sadzba,OLD.cena,OLD.formula_version,OLD.tariff_version_id,OLD.coefficient,OLD.occupancy,OLD.quote_expires_at,OLD.testovaci,OLD.vytvorena)
 THEN RAISE EXCEPTION 'Immutable financial snapshot' USING ERRCODE='23514'; END IF;
 IF NEW.stav<>OLD.stav AND NOT ((OLD.stav='potvrdena' AND NEW.stav IN ('zrusena','prebieha','prepadnuta')) OR (OLD.stav='prebieha' AND NEW.stav='ukoncena'))
 THEN RAISE EXCEPTION 'Invalid state transition' USING ERRCODE='23514'; END IF;
 IF NEW.miesto_id IS DISTINCT FROM OLD.miesto_id AND (OLD.stav<>'potvrdena' OR OLD.entry_at IS NOT NULL OR NEW.miesto_id IS NULL)
 THEN RAISE EXCEPTION 'Invalid assignment transition' USING ERRCODE='23514'; END IF;
 IF NEW.miesto_id IS NOT NULL AND NEW.miesto_id IS DISTINCT FROM OLD.miesto_id AND EXISTS(SELECT 1 FROM rezervacia WHERE miesto_id=NEW.miesto_id AND stav='prebieha' AND id<>OLD.id)
 THEN RAISE EXCEPTION 'Previous vehicle has not left' USING ERRCODE='23P01'; END IF;
 IF NEW.vozidlo_id<>OLD.vozidlo_id AND (OLD.stav<>'potvrdena' OR OLD.zaciatok<=now() OR
 (SELECT pouzivatel_id FROM vozidlo WHERE id=NEW.vozidlo_id)<>(SELECT pouzivatel_id FROM vozidlo WHERE id=OLD.vozidlo_id))
 THEN RAISE EXCEPTION 'Invalid vehicle replacement' USING ERRCODE='23514'; END IF;
 IF (NEW.entry_at IS DISTINCT FROM OLD.entry_at AND NOT(OLD.entry_at IS NULL AND NEW.stav='prebieha' AND NEW.entry_at IS NOT NULL))
 OR (NEW.exit_at IS DISTINCT FROM OLD.exit_at AND NOT(OLD.exit_at IS NULL AND NEW.stav='ukoncena' AND NEW.exit_at IS NOT NULL))
 THEN RAISE EXCEPTION 'Invalid passage timestamps' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
ALTER TABLE platba DROP CONSTRAINT platba_metoda_check;
ALTER TABLE platba ADD CONSTRAINT platba_metoda_check CHECK(metoda IN ('simulacia','kredit'));
CREATE TABLE wallet(user_id integer PRIMARY KEY REFERENCES pouzivatel,balance numeric(10,2) NOT NULL DEFAULT 0 CHECK(balance>=0));
CREATE TABLE credit_movement(id bigserial PRIMARY KEY,user_id integer NOT NULL REFERENCES pouzivatel,
 request_id uuid NOT NULL UNIQUE,amount numeric(10,2) NOT NULL CHECK(amount<>0),
 reason text NOT NULL CHECK(reason IN ('opening','topup','payment','refund')),
 payment_id integer REFERENCES platba,refund_id bigint REFERENCES refund,
 created_at timestamptz NOT NULL DEFAULT now(),
 CHECK((reason IN ('opening','topup') AND amount>0 AND payment_id IS NULL AND refund_id IS NULL) OR
 (reason='payment' AND amount<0 AND payment_id IS NOT NULL AND refund_id IS NULL) OR
 (reason='refund' AND amount>0 AND payment_id IS NOT NULL AND refund_id IS NOT NULL)));
CREATE UNIQUE INDEX one_credit_debit ON credit_movement(payment_id) WHERE reason='payment';
CREATE UNIQUE INDEX one_credit_refund ON credit_movement(refund_id) WHERE reason='refund';
CREATE FUNCTION apply_credit_movement() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 INSERT INTO wallet(user_id) VALUES(NEW.user_id) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM wallet WHERE user_id=NEW.user_id FOR UPDATE;
 IF NEW.reason='payment' AND NOT EXISTS(SELECT 1 FROM platba p JOIN rezervacia r ON r.id=p.rezervacia_id JOIN vozidlo v ON v.id=r.vozidlo_id WHERE p.id=NEW.payment_id AND p.metoda='kredit' AND p.stav='uspesna' AND p.suma=-NEW.amount AND v.pouzivatel_id=NEW.user_id)
 OR NEW.reason='refund' AND NOT EXISTS(SELECT 1 FROM refund f JOIN platba p ON p.id=f.payment_id JOIN rezervacia r ON r.id=p.rezervacia_id JOIN vozidlo v ON v.id=r.vozidlo_id WHERE f.id=NEW.refund_id AND p.id=NEW.payment_id AND p.metoda='kredit' AND f.status='success' AND f.amount=NEW.amount AND v.pouzivatel_id=NEW.user_id)
 THEN RAISE EXCEPTION 'Invalid credit reference' USING ERRCODE='23514'; END IF;
 UPDATE wallet SET balance=balance+NEW.amount WHERE user_id=NEW.user_id;
 RETURN NEW;
END $$;
CREATE TRIGGER apply_credit AFTER INSERT ON credit_movement FOR EACH ROW EXECUTE FUNCTION apply_credit_movement();
CREATE TRIGGER immutable_credit BEFORE UPDATE OR DELETE ON credit_movement FOR EACH ROW EXECUTE FUNCTION chran_platbu();
CREATE FUNCTION protect_wallet() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF pg_trigger_depth()<2 AND NOT(TG_OP='INSERT' AND NEW.balance=0) THEN RAISE EXCEPTION 'Wallet changes require ledger movement' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER wallet_guard BEFORE INSERT OR UPDATE OR DELETE ON wallet FOR EACH ROW EXECUTE FUNCTION protect_wallet();
INSERT INTO credit_movement(user_id,request_id,amount,reason) SELECT id,gen_random_uuid(),kredit,'opening' FROM pouzivatel WHERE kredit>0;
CREATE TABLE task_event(key text PRIMARY KEY,created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE scheduler_run(id bigserial PRIMARY KEY,started_at timestamptz NOT NULL DEFAULT now(),holds_expired integer NOT NULL,no_shows integer NOT NULL,notifications integer NOT NULL);
CREATE TABLE sensor_simulation(slot_id integer PRIMARY KEY REFERENCES parkovacie_miesto,enabled boolean NOT NULL DEFAULT false,occupied boolean NOT NULL DEFAULT false);
CREATE FUNCTION verify_credit_transaction() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p platba; f refund;
BEGIN
 IF TG_TABLE_NAME='platba' THEN SELECT * INTO p FROM platba WHERE id=NEW.id;
 ELSE SELECT * INTO f FROM refund WHERE id=NEW.id; SELECT * INTO p FROM platba WHERE id=f.payment_id; END IF;
 IF p.metoda='kredit' AND p.stav='uspesna' AND NOT EXISTS(SELECT 1 FROM credit_movement WHERE payment_id=p.id AND reason='payment' AND amount=-p.suma)
 THEN RAISE EXCEPTION 'Successful credit payment requires ledger debit' USING ERRCODE='23514'; END IF;
 IF f.id IS NOT NULL AND p.metoda='kredit' AND f.status='success' AND NOT EXISTS(SELECT 1 FROM credit_movement WHERE refund_id=f.id AND reason='refund' AND amount=f.amount)
 THEN RAISE EXCEPTION 'Successful credit refund requires ledger credit' USING ERRCODE='23514'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER credit_payment_ledger AFTER INSERT ON platba DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verify_credit_transaction();
CREATE CONSTRAINT TRIGGER credit_refund_ledger AFTER INSERT OR UPDATE ON refund DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verify_credit_transaction();
