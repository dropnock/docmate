-- Every record in one cabinet, with the volume and folio tied to it.
--
-- One row per volume/folio pair: a record with 3 pairs gives 3 rows
-- (grouping_no 1, 2, 3). A record with no volume/folio (or not indexed
-- yet) still gives one row, with those columns empty.
--
-- Where volume/folio are found in a record's indexed data:
--   1. a top-level list of objects that have volume_number or folio_number
--      (the caveat cards' parcel list, the same rule as
--      scripts/export_caveat_volume_folio.py); otherwise
--   2. top-level volume_number / folio_number, or volume / folio, fields.
--
-- Run with psql, setting the cabinet id:
--   psql -U docmate -d docmate -v cabinet_id=12 -f backend/scripts/cabinet_volume_folio.sql
-- CSV:
--   psql -U docmate -d docmate -v cabinet_id=12 --csv -f backend/scripts/cabinet_volume_folio.sql > cabinet_12.csv
-- (Cabinet ids: SELECT id, name, project_id FROM cabinets ORDER BY id;)

WITH recs AS (
    SELECT r.id, r.status, r.original_filename, r.source_identifier,
           r.current_version, r.updated_at,
           c.id   AS cabinet_id,
           c.name AS cabinet_name,
           COALESCE(r.indexed_data::jsonb, '{}'::jsonb) AS data
    FROM records r
    JOIN cabinets c ON c.id = r.cabinet_id
    WHERE c.id = CAST(:'cabinet_id' AS int)
),
pairs AS (
    -- 1. the volume/folio list
    SELECT rec.id AS record_id, g.ord AS grouping_no,
           COALESCE(g.item ->> 'volume_number', g.item ->> 'volume') AS volume,
           COALESCE(g.item ->> 'folio_number',  g.item ->> 'folio')  AS folio
    FROM recs rec
    CROSS JOIN LATERAL (
        SELECT arr.value AS list
        FROM jsonb_each(rec.data) arr
        WHERE jsonb_typeof(arr.value) = 'array'
          AND EXISTS (SELECT 1 FROM jsonb_array_elements(arr.value) e
                      WHERE jsonb_typeof(e) = 'object'
                        AND (e ? 'volume_number' OR e ? 'folio_number'))
        LIMIT 1
    ) vf
    CROSS JOIN LATERAL jsonb_array_elements(vf.list) WITH ORDINALITY AS g(item, ord)
    WHERE jsonb_typeof(g.item) = 'object'

    UNION ALL

    -- 2. top-level fields, for records with no such list
    SELECT rec.id, 1,
           COALESCE(rec.data ->> 'volume_number', rec.data ->> 'volume'),
           COALESCE(rec.data ->> 'folio_number',  rec.data ->> 'folio')
    FROM recs rec
    WHERE (rec.data ? 'volume_number' OR rec.data ? 'folio_number'
           OR rec.data ? 'volume' OR rec.data ? 'folio')
      AND NOT EXISTS (
          SELECT 1 FROM jsonb_each(rec.data) arr
          WHERE jsonb_typeof(arr.value) = 'array'
            AND EXISTS (SELECT 1 FROM jsonb_array_elements(arr.value) e
                        WHERE jsonb_typeof(e) = 'object'
                          AND (e ? 'volume_number' OR e ? 'folio_number')))
)
SELECT rec.cabinet_id,
       rec.cabinet_name,
       rec.id                                                   AS record_id,
       COALESCE(rec.original_filename, rec.source_identifier)   AS file,
       rec.status,
       rec.data ->> 'caveat_number'                             AS caveat_number,
       p.grouping_no,
       p.volume,
       p.folio,
       GREATEST(rec.current_version - 1, 0) AS latest_version,  -- as Record History numbers it; 0 = not saved yet
       rec.updated_at                                           AS last_changed
FROM recs rec
LEFT JOIN pairs p ON p.record_id = rec.id
ORDER BY file, rec.id, p.grouping_no;
