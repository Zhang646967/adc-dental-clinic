-- psql -X -At -v application_base=<source-commit> -f export_pg_schema.sql
-- Read the catalog from an isolated database migrated to the application baseline.
BEGIN READ ONLY;
WITH tables AS (
    SELECT c.oid, c.relname
    FROM pg_class AS c
    JOIN pg_namespace AS n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
), fields AS (
    SELECT t.relname AS "table", a.attname AS "column",
           format_type(a.atttypid, a.atttypmod) AS "type",
           NOT a.attnotnull AS "null", a.attnum
    FROM tables AS t
    JOIN pg_attribute AS a ON a.attrelid = t.oid
    WHERE a.attnum > 0 AND NOT a.attisdropped
), rules AS (
    SELECT t.relname AS "table", c.conname AS name, c.contype AS kind,
           pg_get_constraintdef(c.oid) AS definition,
           ARRAY(SELECT a.attname
                 FROM unnest(c.conkey) WITH ORDINALITY AS k(attnum, position)
                 JOIN pg_attribute AS a ON a.attrelid = c.conrelid AND a.attnum = k.attnum
                 ORDER BY k.position) AS columns,
           CASE WHEN c.contype = 'f' THEN dst.relname END AS target,
           ARRAY(SELECT a.attname
                 FROM unnest(c.confkey) WITH ORDINALITY AS k(attnum, position)
                 JOIN pg_attribute AS a ON a.attrelid = c.confrelid AND a.attnum = k.attnum
                 ORDER BY k.position) AS target_columns
    FROM pg_constraint AS c
    JOIN tables AS t ON t.oid = c.conrelid
    LEFT JOIN pg_class AS dst ON dst.oid = c.confrelid
    WHERE c.contype IN ('p', 'u', 'f')
)
SELECT jsonb_build_object(
    'postgres_version', current_setting('server_version'),
    'application_base', :'application_base',
    'columns', (SELECT jsonb_agg(to_jsonb(f) - 'attnum' ORDER BY f."table", f.attnum) FROM fields AS f),
    'constraints', (SELECT jsonb_agg(to_jsonb(r) ORDER BY r."table", r.name) FROM rules AS r)
);
COMMIT;
