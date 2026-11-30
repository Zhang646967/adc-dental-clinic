-- Read-only physical evidence. Run against the separately migrated reference database.
BEGIN READ ONLY;
SELECT src.relname AS source_table, source_col.attname AS source_field,
       dst.relname AS target_table, target_col.attname AS target_field,
       source_col.attnotnull AS required
FROM pg_constraint AS c
JOIN pg_class AS src ON src.oid = c.conrelid
JOIN pg_namespace AS ns ON ns.oid = src.relnamespace
JOIN pg_class AS dst ON dst.oid = c.confrelid
JOIN pg_attribute AS source_col
    ON source_col.attrelid = src.oid AND source_col.attnum = c.conkey[1]
JOIN pg_attribute AS target_col
    ON target_col.attrelid = dst.oid AND target_col.attnum = c.confkey[1]
WHERE c.contype = 'f' AND ns.nspname = 'public'
  AND (src.relname, source_col.attname) IN (
      ('adc_visit', 'patient_id'), ('adc_visit', 'replaces_visit_id'),
      ('adc_portal_booking_receipt', 'visit_id'), ('adc_clinical_encounter', 'visit_id'),
      ('adc_clinical_draft', 'encounter_id'), ('adc_clinical_draft', 'base_record_id'),
      ('adc_clinical_record_version', 'encounter_id'), ('adc_clinical_record_version', 'previous_id')
  )
ORDER BY source_table, source_field;

SELECT t.relname AS table_name, pg_get_indexdef(i.indexrelid) AS unique_index
FROM pg_index AS i
JOIN pg_class AS t ON t.oid = i.indrelid
JOIN pg_namespace AS ns ON ns.oid = t.relnamespace
WHERE i.indisunique AND ns.nspname = 'public' AND t.relname IN (
  'adc_visit', 'adc_portal_booking_receipt', 'adc_clinical_encounter',
  'adc_clinical_draft', 'adc_clinical_record_version'
)
ORDER BY table_name, unique_index;

-- Physical totals. Functions and FK implementation triggers are counted separately
-- from explicit non-internal triggers.
SELECT current_setting('server_version') AS postgres_version,
       (SELECT count(*) FROM pg_class r JOIN pg_namespace n ON n.oid = r.relnamespace
        WHERE n.nspname = 'public' AND r.relkind = 'r') AS physical_tables,
       count(*) FILTER (WHERE c.contype = 'f') AS fk_constraints,
       count(*) FILTER (WHERE c.contype = 'x') AS exclusion_constraints,
       (SELECT count(*) FROM pg_trigger t JOIN pg_class r ON r.oid = t.tgrelid
        JOIN pg_namespace n ON n.oid = r.relnamespace
        WHERE n.nspname = 'public' AND NOT t.tgisinternal) AS explicit_triggers
FROM pg_constraint c
JOIN pg_namespace ns ON ns.oid = c.connamespace
WHERE ns.nspname = 'public';

-- The booking and resource references outside the six-table core of model 7.
SELECT c.conname, pg_get_constraintdef(c.oid) AS definition,
       col.attnotnull AS required
FROM pg_constraint c
JOIN pg_attribute col ON col.attrelid = c.conrelid AND col.attnum = c.conkey[1]
WHERE c.conrelid = 'public.adc_visit'::regclass AND c.contype = 'f'
  AND col.attname IN ('clinic_id', 'dentist_id', 'availability_slot_id')
ORDER BY col.attname;

SELECT r.relname AS table_name, c.conname, pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c JOIN pg_class r ON r.oid = c.conrelid
JOIN pg_namespace n ON n.oid = r.relnamespace
WHERE n.nspname = 'public' AND c.contype = 'x'
ORDER BY table_name, c.conname;

SELECT r.relname AS table_name, t.tgname, t.tgenabled
FROM pg_trigger t JOIN pg_class r ON r.oid = t.tgrelid
JOIN pg_namespace n ON n.oid = r.relnamespace
WHERE n.nspname = 'public' AND NOT t.tgisinternal
ORDER BY table_name, t.tgname;

ROLLBACK;
