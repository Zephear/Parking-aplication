--
-- PostgreSQL database dump
--

\restrict TtFx1I99VJuogauKmo40QaERRUtD4udy32zSVogjqyadtW5fK23Kbra7dpGLc4e

-- Dumped from database version 17.8
-- Dumped by pg_dump version 17.8

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: btree_gist; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public;


--
-- Name: EXTENSION btree_gist; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION btree_gist IS 'support for indexing common datatypes in GiST';


--
-- Name: chran_platbu(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.chran_platbu() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
 RAISE EXCEPTION 'Zaznam simulovanej platby je nemenny' USING ERRCODE='23514';
END $$;


--
-- Name: chran_rezervaciu(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.chran_rezervaciu() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'History cannot be deleted' USING ERRCODE='23514'; END IF;
 IF (NEW.poziadavka,NEW.tarifa_id,NEW.zaciatok,NEW.koniec,NEW.sadzba,NEW.cena,NEW.formula_version,NEW.tariff_version_id,NEW.coefficient,NEW.occupancy,NEW.quote_expires_at,NEW.miesto_id,NEW.testovaci,NEW.vytvorena)
 IS DISTINCT FROM (OLD.poziadavka,OLD.tarifa_id,OLD.zaciatok,OLD.koniec,OLD.sadzba,OLD.cena,OLD.formula_version,OLD.tariff_version_id,OLD.coefficient,OLD.occupancy,OLD.quote_expires_at,OLD.miesto_id,OLD.testovaci,OLD.vytvorena)
 THEN RAISE EXCEPTION 'Immutable financial snapshot' USING ERRCODE='23514'; END IF;
 IF NEW.stav<>OLD.stav AND NOT ((OLD.stav='potvrdena' AND NEW.stav IN ('zrusena','prebieha','prepadnuta')) OR (OLD.stav='prebieha' AND NEW.stav='ukoncena'))
 THEN RAISE EXCEPTION 'Invalid state transition' USING ERRCODE='23514'; END IF;
 IF NEW.vozidlo_id<>OLD.vozidlo_id AND (OLD.stav<>'potvrdena' OR OLD.zaciatok<=now() OR
 (SELECT pouzivatel_id FROM vozidlo WHERE id=NEW.vozidlo_id)<>(SELECT pouzivatel_id FROM vozidlo WHERE id=OLD.vozidlo_id))
 THEN RAISE EXCEPTION 'Invalid vehicle replacement' USING ERRCODE='23514'; END IF;
 IF (NEW.entry_at IS DISTINCT FROM OLD.entry_at AND NOT(OLD.entry_at IS NULL AND NEW.stav='prebieha' AND NEW.entry_at IS NOT NULL))
 OR (NEW.exit_at IS DISTINCT FROM OLD.exit_at AND NOT(OLD.exit_at IS NULL AND NEW.stav='ukoncena' AND NEW.exit_at IS NOT NULL))
 THEN RAISE EXCEPTION 'Invalid passage timestamps' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;


--
-- Name: cross_capacity_guard(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.cross_capacity_guard() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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


--
-- Name: guard_refund(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.guard_refund() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE p platba; BEGIN
 SELECT * INTO p FROM platba WHERE id=NEW.payment_id FOR UPDATE;
 IF p.stav<>'uspesna' OR NEW.amount>p.suma OR (TG_OP='UPDATE' AND (OLD.payment_id<>NEW.payment_id OR OLD.amount<>NEW.amount OR OLD.status<>'pending'))
 THEN RAISE EXCEPTION 'Invalid refund' USING ERRCODE='23514'; END IF; RETURN NEW;
END $$;


--
-- Name: over_platbu(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.over_platbu() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE r rezervacia; p platba;
BEGIN
 IF TG_TABLE_NAME='rezervacia' THEN SELECT * INTO r FROM rezervacia WHERE id=COALESCE(NEW.id,OLD.id);
 ELSE SELECT * INTO r FROM rezervacia WHERE id=COALESCE(NEW.rezervacia_id,OLD.rezervacia_id); END IF;
 IF r.id IS NULL THEN RETURN NULL; END IF;
 SELECT * INTO p FROM platba WHERE rezervacia_id=r.id;
 IF p.id IS NULL OR p.suma<>r.cena OR p.stav<>(CASE WHEN r.stav='zamietnuta' THEN 'odmietnuta' ELSE 'uspesna' END)
 THEN RAISE EXCEPTION 'Reservation/payment mismatch' USING ERRCODE='23514'; END IF;
 RETURN NULL;
END $$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: activation; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.activation (
    token_hash text NOT NULL,
    user_id integer NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone
);


--
-- Name: capacity_hold; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.capacity_hold (
    quote_id uuid NOT NULL,
    slot_id integer NOT NULL,
    vehicle_id integer NOT NULL,
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    active boolean DEFAULT true NOT NULL
);


--
-- Name: debt; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.debt (
    id bigint NOT NULL,
    reservation_id integer NOT NULL,
    amount numeric(10,2),
    status text NOT NULL,
    tariff_version_id integer,
    coefficient numeric(4,2),
    occupancy numeric,
    CONSTRAINT debt_amount_check CHECK ((amount > (0)::numeric)),
    CONSTRAINT debt_amount_status CHECK ((((status = 'pending_assessment'::text) AND (amount IS NULL)) OR ((status <> 'pending_assessment'::text) AND (amount IS NOT NULL)))),
    CONSTRAINT debt_status_check CHECK ((status = ANY (ARRAY['paid_simulated'::text, 'unpaid'::text, 'pending_assessment'::text])))
);


--
-- Name: debt_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.debt_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: debt_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.debt_id_seq OWNED BY public.debt.id;


--
-- Name: notification_setting; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notification_setting (
    user_id integer NOT NULL,
    threshold integer NOT NULL,
    channel text NOT NULL,
    metric text DEFAULT 'physical'::text NOT NULL,
    CONSTRAINT notification_setting_channel_check CHECK ((channel = ANY (ARRAY['email'::text, 'push'::text]))),
    CONSTRAINT notification_setting_metric_check CHECK ((metric = 'physical'::text)),
    CONSTRAINT notification_setting_threshold_check CHECK (((threshold >= 0) AND (threshold <= 100)))
);


--
-- Name: outbox; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.outbox (
    id bigint NOT NULL,
    user_id integer NOT NULL,
    kind text NOT NULL,
    body text NOT NULL,
    event_key text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    channel text DEFAULT 'email'::text NOT NULL,
    simulated boolean DEFAULT true NOT NULL,
    CONSTRAINT outbox_simulated_check CHECK (simulated)
);


--
-- Name: outbox_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.outbox_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: outbox_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.outbox_id_seq OWNED BY public.outbox.id;


--
-- Name: parkovacie_miesto; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.parkovacie_miesto (
    id integer NOT NULL,
    oznacenie character varying(20) NOT NULL,
    aktivne boolean DEFAULT true NOT NULL
);


--
-- Name: parkovacie_miesto_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.parkovacie_miesto_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: parkovacie_miesto_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.parkovacie_miesto_id_seq OWNED BY public.parkovacie_miesto.id;


--
-- Name: passage_event; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.passage_event (
    event_id uuid NOT NULL,
    reservation_id integer NOT NULL,
    direction text NOT NULL,
    stage text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT passage_event_direction_check CHECK ((direction = ANY (ARRAY['entry'::text, 'exit'::text]))),
    CONSTRAINT passage_event_stage_check CHECK ((stage = ANY (ARRAY['recognition'::text, 'permission'::text, 'opened'::text, 'passage'::text])))
);


--
-- Name: platba; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.platba (
    id integer NOT NULL,
    rezervacia_id integer NOT NULL,
    suma numeric(10,2) NOT NULL,
    stav character varying(20) NOT NULL,
    metoda character varying(20) DEFAULT 'simulacia'::character varying NOT NULL,
    vytvorena timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT platba_metoda_check CHECK (((metoda)::text = 'simulacia'::text)),
    CONSTRAINT platba_stav_check CHECK (((stav)::text = ANY ((ARRAY['uspesna'::character varying, 'odmietnuta'::character varying])::text[]))),
    CONSTRAINT platba_suma_check CHECK ((suma > (0)::numeric))
);


--
-- Name: platba_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.platba_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: platba_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.platba_id_seq OWNED BY public.platba.id;


--
-- Name: pouzivatel; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.pouzivatel (
    id integer NOT NULL,
    meno character varying(100) NOT NULL,
    email character varying(150) NOT NULL,
    telefon character varying(30) NOT NULL,
    heslo_hash character varying(255) NOT NULL,
    kredit numeric(10,2) DEFAULT 0 NOT NULL,
    vytvoreny timestamp without time zone DEFAULT now() NOT NULL,
    rola text DEFAULT 'user'::text NOT NULL,
    aktivny boolean DEFAULT false NOT NULL,
    failures integer DEFAULT 0 NOT NULL,
    locked_until timestamp with time zone,
    CONSTRAINT pouzivatel_rola_check CHECK ((rola = ANY (ARRAY['user'::text, 'admin'::text])))
);


--
-- Name: pouzivatel_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.pouzivatel_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: pouzivatel_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.pouzivatel_id_seq OWNED BY public.pouzivatel.id;


--
-- Name: quote; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.quote (
    id uuid NOT NULL,
    user_id integer NOT NULL,
    vehicle_id integer NOT NULL,
    slot_id integer NOT NULL,
    tariff_id integer NOT NULL,
    version_id integer NOT NULL,
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    rate numeric(10,2) NOT NULL,
    coefficient numeric(4,2) NOT NULL,
    occupancy numeric NOT NULL,
    amount numeric(10,2) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    immediate boolean DEFAULT false NOT NULL,
    CONSTRAINT quote_amount_check CHECK ((amount > (0)::numeric)),
    CONSTRAINT quote_check CHECK ((((ends_at - starts_at) >= '00:30:00'::interval) AND ((ends_at - starts_at) <= '7 days'::interval))),
    CONSTRAINT quote_occupancy_check CHECK (((occupancy >= (0)::numeric) AND (occupancy <= (100)::numeric)))
);


--
-- Name: refund; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.refund (
    id bigint NOT NULL,
    payment_id integer NOT NULL,
    amount numeric(10,2) NOT NULL,
    status text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT refund_amount_check CHECK ((amount > (0)::numeric)),
    CONSTRAINT refund_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'success'::text, 'declined'::text])))
);


--
-- Name: refund_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.refund_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: refund_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.refund_id_seq OWNED BY public.refund.id;


--
-- Name: rezervacia; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rezervacia (
    id integer NOT NULL,
    poziadavka uuid NOT NULL,
    vozidlo_id integer NOT NULL,
    miesto_id integer,
    tarifa_id integer NOT NULL,
    zaciatok timestamp with time zone NOT NULL,
    koniec timestamp with time zone NOT NULL,
    sadzba numeric(10,2) NOT NULL,
    cena numeric(10,2) NOT NULL,
    stav character varying(20) NOT NULL,
    testovaci boolean DEFAULT false NOT NULL,
    vytvorena timestamp with time zone DEFAULT now() NOT NULL,
    formula_version integer DEFAULT 1 NOT NULL,
    tariff_version_id integer,
    coefficient numeric(4,2),
    occupancy numeric,
    quote_expires_at timestamp with time zone,
    entry_at timestamp with time zone,
    exit_at timestamp with time zone,
    CONSTRAINT assigned_slot CHECK (((((stav)::text = 'zamietnuta'::text) AND (miesto_id IS NULL)) OR (((stav)::text <> 'zamietnuta'::text) AND (miesto_id IS NOT NULL)))),
    CONSTRAINT passage_consistency CHECK (((((stav)::text = 'prebieha'::text) AND (entry_at IS NOT NULL) AND (exit_at IS NULL)) OR (((stav)::text = 'ukoncena'::text) AND (entry_at IS NOT NULL) AND (exit_at >= entry_at)) OR (((stav)::text <> ALL ((ARRAY['prebieha'::character varying, 'ukoncena'::character varying])::text[])) AND (entry_at IS NULL) AND (exit_at IS NULL)))),
    CONSTRAINT price_formula CHECK ((((formula_version = 1) AND (cena = round((sadzba * ceil((EXTRACT(epoch FROM (koniec - zaciatok)) / (3600)::numeric))), 2))) OR ((formula_version = 2) AND (tariff_version_id IS NOT NULL) AND (coefficient IS NOT NULL) AND (occupancy IS NOT NULL) AND (quote_expires_at IS NOT NULL) AND (cena = round((((sadzba * coefficient) * EXTRACT(epoch FROM (koniec - zaciatok))) / (3600)::numeric), 2))))),
    CONSTRAINT reservation_states CHECK (((stav)::text = ANY ((ARRAY['potvrdena'::character varying, 'zamietnuta'::character varying, 'zrusena'::character varying, 'prebieha'::character varying, 'ukoncena'::character varying, 'prepadnuta'::character varying])::text[]))),
    CONSTRAINT rezervacia_cena_check CHECK ((cena > (0)::numeric)),
    CONSTRAINT rezervacia_check CHECK ((koniec > zaciatok)),
    CONSTRAINT rezervacia_sadzba_check CHECK ((sadzba > (0)::numeric))
);


--
-- Name: rezervacia_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.rezervacia_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: rezervacia_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.rezervacia_id_seq OWNED BY public.rezervacia.id;


--
-- Name: schema_migration; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.schema_migration (
    version text NOT NULL,
    applied_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: sensor_event; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sensor_event (
    event_id uuid NOT NULL,
    slot_id integer NOT NULL,
    occupied boolean NOT NULL,
    observed_at timestamp with time zone NOT NULL
);


--
-- Name: sensor_state; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sensor_state (
    slot_id integer NOT NULL,
    occupied boolean NOT NULL,
    observed_at timestamp with time zone NOT NULL,
    event_id uuid NOT NULL
);


--
-- Name: tarifa; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tarifa (
    id integer NOT NULL,
    nazov character varying(100) NOT NULL,
    cena_za_hodinu numeric(10,2) NOT NULL,
    mena character(3) DEFAULT 'EUR'::bpchar NOT NULL,
    aktivna boolean DEFAULT true NOT NULL,
    CONSTRAINT tarifa_cena_za_hodinu_check CHECK ((cena_za_hodinu > (0)::numeric)),
    CONSTRAINT tarifa_mena_check CHECK ((mena = 'EUR'::bpchar))
);


--
-- Name: tarifa_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tarifa_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tarifa_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tarifa_id_seq OWNED BY public.tarifa.id;


--
-- Name: tariff_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tariff_version (
    id integer NOT NULL,
    tarifa_id integer NOT NULL,
    rate numeric(10,2) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT tariff_version_rate_check CHECK ((rate > (0)::numeric))
);


--
-- Name: tariff_version_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tariff_version_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tariff_version_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tariff_version_id_seq OWNED BY public.tariff_version.id;


--
-- Name: vozidlo; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.vozidlo (
    id integer NOT NULL,
    pouzivatel_id integer NOT NULL,
    evc character varying(15) NOT NULL,
    aktivne boolean DEFAULT true NOT NULL
);


--
-- Name: vozidlo_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.vozidlo_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: vozidlo_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.vozidlo_id_seq OWNED BY public.vozidlo.id;


--
-- Name: debt id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt ALTER COLUMN id SET DEFAULT nextval('public.debt_id_seq'::regclass);


--
-- Name: outbox id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbox ALTER COLUMN id SET DEFAULT nextval('public.outbox_id_seq'::regclass);


--
-- Name: parkovacie_miesto id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parkovacie_miesto ALTER COLUMN id SET DEFAULT nextval('public.parkovacie_miesto_id_seq'::regclass);


--
-- Name: platba id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platba ALTER COLUMN id SET DEFAULT nextval('public.platba_id_seq'::regclass);


--
-- Name: pouzivatel id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pouzivatel ALTER COLUMN id SET DEFAULT nextval('public.pouzivatel_id_seq'::regclass);


--
-- Name: refund id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refund ALTER COLUMN id SET DEFAULT nextval('public.refund_id_seq'::regclass);


--
-- Name: rezervacia id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia ALTER COLUMN id SET DEFAULT nextval('public.rezervacia_id_seq'::regclass);


--
-- Name: tarifa id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tarifa ALTER COLUMN id SET DEFAULT nextval('public.tarifa_id_seq'::regclass);


--
-- Name: tariff_version id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tariff_version ALTER COLUMN id SET DEFAULT nextval('public.tariff_version_id_seq'::regclass);


--
-- Name: vozidlo id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vozidlo ALTER COLUMN id SET DEFAULT nextval('public.vozidlo_id_seq'::regclass);


--
-- Name: activation activation_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.activation
    ADD CONSTRAINT activation_pkey PRIMARY KEY (token_hash);


--
-- Name: capacity_hold capacity_hold_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.capacity_hold
    ADD CONSTRAINT capacity_hold_pkey PRIMARY KEY (quote_id);


--
-- Name: capacity_hold capacity_hold_slot_id_tstzrange_excl; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.capacity_hold
    ADD CONSTRAINT capacity_hold_slot_id_tstzrange_excl EXCLUDE USING gist (slot_id WITH =, tstzrange(starts_at, ends_at, '[)'::text) WITH &&) WHERE (active);


--
-- Name: capacity_hold capacity_hold_vehicle_id_tstzrange_excl; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.capacity_hold
    ADD CONSTRAINT capacity_hold_vehicle_id_tstzrange_excl EXCLUDE USING gist (vehicle_id WITH =, tstzrange(starts_at, ends_at, '[)'::text) WITH &&) WHERE (active);


--
-- Name: debt debt_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt
    ADD CONSTRAINT debt_pkey PRIMARY KEY (id);


--
-- Name: debt debt_reservation_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt
    ADD CONSTRAINT debt_reservation_id_key UNIQUE (reservation_id);


--
-- Name: notification_setting notification_setting_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_setting
    ADD CONSTRAINT notification_setting_pkey PRIMARY KEY (user_id);


--
-- Name: outbox outbox_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbox
    ADD CONSTRAINT outbox_pkey PRIMARY KEY (id);


--
-- Name: parkovacie_miesto parkovacie_miesto_oznacenie_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parkovacie_miesto
    ADD CONSTRAINT parkovacie_miesto_oznacenie_key UNIQUE (oznacenie);


--
-- Name: parkovacie_miesto parkovacie_miesto_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parkovacie_miesto
    ADD CONSTRAINT parkovacie_miesto_pkey PRIMARY KEY (id);


--
-- Name: passage_event passage_event_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.passage_event
    ADD CONSTRAINT passage_event_pkey PRIMARY KEY (event_id);


--
-- Name: passage_event passage_event_reservation_id_direction_stage_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.passage_event
    ADD CONSTRAINT passage_event_reservation_id_direction_stage_key UNIQUE (reservation_id, direction, stage);


--
-- Name: platba platba_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platba
    ADD CONSTRAINT platba_pkey PRIMARY KEY (id);


--
-- Name: platba platba_rezervacia_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platba
    ADD CONSTRAINT platba_rezervacia_id_key UNIQUE (rezervacia_id);


--
-- Name: pouzivatel pouzivatel_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pouzivatel
    ADD CONSTRAINT pouzivatel_email_key UNIQUE (email);


--
-- Name: pouzivatel pouzivatel_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pouzivatel
    ADD CONSTRAINT pouzivatel_pkey PRIMARY KEY (id);


--
-- Name: quote quote_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.quote
    ADD CONSTRAINT quote_pkey PRIMARY KEY (id);


--
-- Name: refund refund_payment_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refund
    ADD CONSTRAINT refund_payment_id_key UNIQUE (payment_id);


--
-- Name: refund refund_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refund
    ADD CONSTRAINT refund_pkey PRIMARY KEY (id);


--
-- Name: rezervacia rezervacia_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT rezervacia_pkey PRIMARY KEY (id);


--
-- Name: rezervacia rezervacia_poziadavka_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT rezervacia_poziadavka_key UNIQUE (poziadavka);


--
-- Name: schema_migration schema_migration_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.schema_migration
    ADD CONSTRAINT schema_migration_pkey PRIMARY KEY (version);


--
-- Name: sensor_event sensor_event_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sensor_event
    ADD CONSTRAINT sensor_event_pkey PRIMARY KEY (event_id);


--
-- Name: sensor_state sensor_state_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sensor_state
    ADD CONSTRAINT sensor_state_pkey PRIMARY KEY (slot_id);


--
-- Name: rezervacia slot_overlap; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT slot_overlap EXCLUDE USING gist (miesto_id WITH =, tstzrange(zaciatok, koniec, '[)'::text) WITH &&) WHERE (((stav)::text = ANY ((ARRAY['potvrdena'::character varying, 'prebieha'::character varying])::text[])));


--
-- Name: tarifa tarifa_nazov_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tarifa
    ADD CONSTRAINT tarifa_nazov_key UNIQUE (nazov);


--
-- Name: tarifa tarifa_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tarifa
    ADD CONSTRAINT tarifa_pkey PRIMARY KEY (id);


--
-- Name: tariff_version tariff_version_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tariff_version
    ADD CONSTRAINT tariff_version_pkey PRIMARY KEY (id);


--
-- Name: rezervacia vehicle_overlap; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT vehicle_overlap EXCLUDE USING gist (vozidlo_id WITH =, tstzrange(zaciatok, koniec, '[)'::text) WITH &&) WHERE (((stav)::text = ANY ((ARRAY['potvrdena'::character varying, 'prebieha'::character varying])::text[])));


--
-- Name: vozidlo vozidlo_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vozidlo
    ADD CONSTRAINT vozidlo_pkey PRIMARY KEY (id);


--
-- Name: email_normalized; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX email_normalized ON public.pouzivatel USING btree (lower(TRIM(BOTH FROM email)));


--
-- Name: evc_normalized; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX evc_normalized ON public.vozidlo USING btree (upper(regexp_replace((evc)::text, '\s'::text, ''::text, 'g'::text)));


--
-- Name: capacity_hold cross_hold; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER cross_hold BEFORE INSERT OR UPDATE ON public.capacity_hold FOR EACH ROW EXECUTE FUNCTION public.cross_capacity_guard();


--
-- Name: rezervacia cross_reservation; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER cross_reservation BEFORE INSERT OR UPDATE ON public.rezervacia FOR EACH ROW EXECUTE FUNCTION public.cross_capacity_guard();


--
-- Name: debt immutable_debt; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER immutable_debt BEFORE DELETE OR UPDATE ON public.debt FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: passage_event immutable_passage_event; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER immutable_passage_event BEFORE DELETE OR UPDATE ON public.passage_event FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: quote immutable_quote; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER immutable_quote BEFORE DELETE OR UPDATE ON public.quote FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: sensor_event immutable_sensor_event; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER immutable_sensor_event BEFORE DELETE OR UPDATE ON public.sensor_event FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: tariff_version immutable_tariff; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER immutable_tariff BEFORE DELETE OR UPDATE ON public.tariff_version FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: platba nemenny_vysledok_platby; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER nemenny_vysledok_platby BEFORE DELETE OR UPDATE ON public.platba FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: rezervacia pevna_cena; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER pevna_cena BEFORE DELETE OR UPDATE ON public.rezervacia FOR EACH ROW EXECUTE FUNCTION public.chran_rezervaciu();


--
-- Name: platba platba_rezervacia; Type: TRIGGER; Schema: public; Owner: -
--

CREATE CONSTRAINT TRIGGER platba_rezervacia AFTER INSERT OR DELETE OR UPDATE ON public.platba DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.over_platbu();


--
-- Name: refund refund_guard; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER refund_guard BEFORE INSERT OR UPDATE ON public.refund FOR EACH ROW EXECUTE FUNCTION public.guard_refund();


--
-- Name: refund refund_no_delete; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER refund_no_delete BEFORE DELETE ON public.refund FOR EACH ROW EXECUTE FUNCTION public.chran_platbu();


--
-- Name: rezervacia rezervacia_platba; Type: TRIGGER; Schema: public; Owner: -
--

CREATE CONSTRAINT TRIGGER rezervacia_platba AFTER INSERT OR UPDATE ON public.rezervacia DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.over_platbu();


--
-- Name: activation activation_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.activation
    ADD CONSTRAINT activation_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.pouzivatel(id);


--
-- Name: capacity_hold capacity_hold_quote_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.capacity_hold
    ADD CONSTRAINT capacity_hold_quote_id_fkey FOREIGN KEY (quote_id) REFERENCES public.quote(id);


--
-- Name: capacity_hold capacity_hold_slot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.capacity_hold
    ADD CONSTRAINT capacity_hold_slot_id_fkey FOREIGN KEY (slot_id) REFERENCES public.parkovacie_miesto(id);


--
-- Name: capacity_hold capacity_hold_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.capacity_hold
    ADD CONSTRAINT capacity_hold_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vozidlo(id);


--
-- Name: debt debt_reservation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt
    ADD CONSTRAINT debt_reservation_id_fkey FOREIGN KEY (reservation_id) REFERENCES public.rezervacia(id);


--
-- Name: debt debt_tariff_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.debt
    ADD CONSTRAINT debt_tariff_version_id_fkey FOREIGN KEY (tariff_version_id) REFERENCES public.tariff_version(id);


--
-- Name: notification_setting notification_setting_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_setting
    ADD CONSTRAINT notification_setting_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.pouzivatel(id);


--
-- Name: outbox outbox_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbox
    ADD CONSTRAINT outbox_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.pouzivatel(id);


--
-- Name: passage_event passage_event_reservation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.passage_event
    ADD CONSTRAINT passage_event_reservation_id_fkey FOREIGN KEY (reservation_id) REFERENCES public.rezervacia(id);


--
-- Name: platba platba_rezervacia_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.platba
    ADD CONSTRAINT platba_rezervacia_id_fkey FOREIGN KEY (rezervacia_id) REFERENCES public.rezervacia(id);


--
-- Name: quote quote_slot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.quote
    ADD CONSTRAINT quote_slot_id_fkey FOREIGN KEY (slot_id) REFERENCES public.parkovacie_miesto(id);


--
-- Name: quote quote_tariff_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.quote
    ADD CONSTRAINT quote_tariff_id_fkey FOREIGN KEY (tariff_id) REFERENCES public.tarifa(id);


--
-- Name: quote quote_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.quote
    ADD CONSTRAINT quote_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.pouzivatel(id);


--
-- Name: quote quote_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.quote
    ADD CONSTRAINT quote_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vozidlo(id);


--
-- Name: quote quote_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.quote
    ADD CONSTRAINT quote_version_id_fkey FOREIGN KEY (version_id) REFERENCES public.tariff_version(id);


--
-- Name: refund refund_payment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refund
    ADD CONSTRAINT refund_payment_id_fkey FOREIGN KEY (payment_id) REFERENCES public.platba(id);


--
-- Name: rezervacia rezervacia_miesto_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT rezervacia_miesto_id_fkey FOREIGN KEY (miesto_id) REFERENCES public.parkovacie_miesto(id);


--
-- Name: rezervacia rezervacia_tarifa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT rezervacia_tarifa_id_fkey FOREIGN KEY (tarifa_id) REFERENCES public.tarifa(id);


--
-- Name: rezervacia rezervacia_tariff_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT rezervacia_tariff_version_id_fkey FOREIGN KEY (tariff_version_id) REFERENCES public.tariff_version(id);


--
-- Name: rezervacia rezervacia_vozidlo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rezervacia
    ADD CONSTRAINT rezervacia_vozidlo_id_fkey FOREIGN KEY (vozidlo_id) REFERENCES public.vozidlo(id);


--
-- Name: sensor_event sensor_event_slot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sensor_event
    ADD CONSTRAINT sensor_event_slot_id_fkey FOREIGN KEY (slot_id) REFERENCES public.parkovacie_miesto(id);


--
-- Name: sensor_state sensor_state_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sensor_state
    ADD CONSTRAINT sensor_state_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.sensor_event(event_id);


--
-- Name: sensor_state sensor_state_slot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sensor_state
    ADD CONSTRAINT sensor_state_slot_id_fkey FOREIGN KEY (slot_id) REFERENCES public.parkovacie_miesto(id);


--
-- Name: tariff_version tariff_version_tarifa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tariff_version
    ADD CONSTRAINT tariff_version_tarifa_id_fkey FOREIGN KEY (tarifa_id) REFERENCES public.tarifa(id);


--
-- Name: vozidlo vozidlo_pouzivatel_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.vozidlo
    ADD CONSTRAINT vozidlo_pouzivatel_id_fkey FOREIGN KEY (pouzivatel_id) REFERENCES public.pouzivatel(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict TtFx1I99VJuogauKmo40QaERRUtD4udy32zSVogjqyadtW5fK23Kbra7dpGLc4e

INSERT INTO public.schema_migration(version) VALUES ('001_w2.sql') ON CONFLICT DO NOTHING;
INSERT INTO public.schema_migration(version) VALUES ('002_w3.sql') ON CONFLICT DO NOTHING;
INSERT INTO public.schema_migration(version) VALUES ('003_integrity.sql') ON CONFLICT DO NOTHING;
INSERT INTO public.schema_migration(version) VALUES ('004_exit_assessment.sql') ON CONFLICT DO NOTHING;
INSERT INTO public.schema_migration(version) VALUES ('005_notification_channel.sql') ON CONFLICT DO NOTHING;
