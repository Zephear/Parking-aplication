# Živá fyzická schéma Railway PostgreSQL 18.7

Odvodená z pg_catalog, nie z plánovaných názvov.

```mermaid
erDiagram
    activation {
        text token_hash
        integer user_id
        timestamp_with_time_zone expires_at
        timestamp_with_time_zone used_at
    }
    capacity_hold {
        uuid quote_id
        integer slot_id
        integer vehicle_id
        timestamp_with_time_zone starts_at
        timestamp_with_time_zone ends_at
        timestamp_with_time_zone expires_at
        boolean active
    }
    credit_movement {
        bigint id
        integer user_id
        uuid request_id
        numeric amount
        text reason
        integer payment_id
        bigint refund_id
        timestamp_with_time_zone created_at
    }
    debt {
        bigint id
        integer reservation_id
        numeric amount
        text status
        integer tariff_version_id
        numeric coefficient
        numeric occupancy
    }
    notification_setting {
        integer user_id
        integer threshold
        text channel
        text metric
    }
    outbox {
        bigint id
        integer user_id
        text kind
        text body
        text event_key
        timestamp_with_time_zone created_at
        text channel
        boolean simulated
    }
    parkovacie_miesto {
        integer id
        character_varying oznacenie
        boolean aktivne
        integer floor
        integer map_x
        integer map_y
        integer entry_distance
    }
    passage_event {
        uuid event_id
        integer reservation_id
        text direction
        text stage
        timestamp_with_time_zone created_at
    }
    platba {
        integer id
        integer rezervacia_id
        numeric suma
        character_varying stav
        character_varying metoda
        timestamp_with_time_zone vytvorena
    }
    pouzivatel {
        integer id
        character_varying meno
        character_varying email
        character_varying telefon
        character_varying heslo_hash
        numeric kredit
        timestamp_without_time_zone vytvoreny
        text rola
        boolean aktivny
        integer failures
        timestamp_with_time_zone locked_until
    }
    quote {
        uuid id
        integer user_id
        integer vehicle_id
        integer slot_id
        integer tariff_id
        integer version_id
        timestamp_with_time_zone starts_at
        timestamp_with_time_zone ends_at
        numeric rate
        numeric coefficient
        numeric occupancy
        numeric amount
        timestamp_with_time_zone expires_at
        boolean immediate
    }
    refund {
        bigint id
        integer payment_id
        numeric amount
        text status
        timestamp_with_time_zone created_at
    }
    rezervacia {
        integer id
        uuid poziadavka
        integer vozidlo_id
        integer miesto_id
        integer tarifa_id
        timestamp_with_time_zone zaciatok
        timestamp_with_time_zone koniec
        numeric sadzba
        numeric cena
        character_varying stav
        boolean testovaci
        timestamp_with_time_zone vytvorena
        integer formula_version
        integer tariff_version_id
        numeric coefficient
        numeric occupancy
        timestamp_with_time_zone quote_expires_at
        timestamp_with_time_zone entry_at
        timestamp_with_time_zone exit_at
    }
    scheduler_run {
        bigint id
        timestamp_with_time_zone started_at
        integer holds_expired
        integer no_shows
        integer notifications
    }
    schema_migration {
        text version
        timestamp_with_time_zone applied_at
    }
    sensor_event {
        uuid event_id
        integer slot_id
        boolean occupied
        timestamp_with_time_zone observed_at
    }
    sensor_simulation {
        integer slot_id
        boolean enabled
        boolean occupied
    }
    sensor_state {
        integer slot_id
        boolean occupied
        timestamp_with_time_zone observed_at
        uuid event_id
    }
    tarifa {
        integer id
        character_varying nazov
        numeric cena_za_hodinu
        character mena
        boolean aktivna
    }
    tariff_version {
        integer id
        integer tarifa_id
        numeric rate
        timestamp_with_time_zone created_at
        jsonb bands
    }
    task_event {
        text key
        timestamp_with_time_zone created_at
    }
    vozidlo {
        integer id
        integer pouzivatel_id
        character_varying evc
        boolean aktivne
    }
    wallet {
        integer user_id
        numeric balance
    }
    pouzivatel ||--o{ activation : "activation_user_id_fkey"
    parkovacie_miesto |o--o{ capacity_hold : "capacity_hold_slot_id_fkey"
    quote ||--o| capacity_hold : "capacity_hold_quote_id_fkey"
    vozidlo ||--o{ capacity_hold : "capacity_hold_vehicle_id_fkey"
    platba |o--o{ credit_movement : "credit_movement_payment_id_fkey"
    pouzivatel ||--o{ credit_movement : "credit_movement_user_id_fkey"
    refund |o--o{ credit_movement : "credit_movement_refund_id_fkey"
    rezervacia ||--o| debt : "debt_reservation_id_fkey"
    tariff_version |o--o{ debt : "debt_tariff_version_id_fkey"
    pouzivatel ||--o| notification_setting : "notification_setting_user_id_fkey"
    pouzivatel ||--o{ outbox : "outbox_user_id_fkey"
    rezervacia ||--o{ passage_event : "passage_event_reservation_id_fkey"
    rezervacia ||--|| platba : "platba_rezervacia_id_fkey"
    parkovacie_miesto |o--o{ quote : "quote_slot_id_fkey"
    pouzivatel ||--o{ quote : "quote_user_id_fkey"
    tarifa ||--o{ quote : "quote_tariff_id_fkey"
    tariff_version ||--o{ quote : "quote_version_id_fkey"
    vozidlo ||--o{ quote : "quote_vehicle_id_fkey"
    platba ||--o| refund : "refund_payment_id_fkey"
    parkovacie_miesto |o--o{ rezervacia : "rezervacia_miesto_id_fkey"
    tarifa ||--o{ rezervacia : "rezervacia_tarifa_id_fkey"
    tariff_version |o--o{ rezervacia : "rezervacia_tariff_version_id_fkey"
    vozidlo ||--o{ rezervacia : "rezervacia_vozidlo_id_fkey"
    parkovacie_miesto ||--o{ sensor_event : "sensor_event_slot_id_fkey"
    parkovacie_miesto ||--o| sensor_simulation : "sensor_simulation_slot_id_fkey"
    parkovacie_miesto ||--o| sensor_state : "sensor_state_slot_id_fkey"
    sensor_event ||--o{ sensor_state : "sensor_state_event_id_fkey"
    tarifa ||--o{ tariff_version : "tariff_version_tarifa_id_fkey"
    pouzivatel ||--o{ vozidlo : "vozidlo_pouzivatel_id_fkey"
    pouzivatel ||--o| wallet : "wallet_user_id_fkey"
```
