-- Intended for the dedicated rr_release_verifier role; only reads catalogs
-- and the single Alembic revision row. Never applies migrations.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '10s';
SELECT CASE WHEN
    (SELECT array_agg(version_num::text ORDER BY version_num)
     FROM public.alembic_version) = ARRAY['20261226_0025']::text[]
    AND (SELECT count(*) FROM pg_catalog.pg_class c
         JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
         WHERE n.nspname = 'public' AND c.relkind = 'r'
           AND c.relname IN ('rental_leads','rental_lead_events','rental_conversations',
             'rental_messages','property_reports','tenancies','rent_invoices',
             'rent_payment_records','maintenance_requests','maintenance_events',
             'owner_listing_drafts','rental_buildings','rental_building_units',
             'rental_reviews','maintenance_attachments')) = 15
    AND (SELECT count(*) FROM pg_catalog.pg_attribute
         WHERE attrelid = 'public.tenancies'::regclass AND NOT attisdropped
           AND ((attname = 'auto_invoice_enabled' AND atttypid = 'boolean'::regtype AND attnotnull)
             OR (attname = 'agreement_snapshot' AND atttypid = 'json'::regtype))) = 2
    AND EXISTS (SELECT 1 FROM pg_catalog.pg_class
                WHERE oid = 'public.maintenance_attachments'::regclass AND relrowsecurity)
    AND NOT has_table_privilege('anon', 'public.maintenance_attachments', 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
    AND NOT has_table_privilege('authenticated', 'public.maintenance_attachments', 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
    AND NOT has_table_privilege(current_user, 'public.tenancies', 'SELECT,INSERT,UPDATE,DELETE')
    AND NOT has_table_privilege(current_user, 'public.users', 'SELECT,INSERT,UPDATE,DELETE')
    AND EXISTS (SELECT 1 FROM pg_catalog.pg_class
                WHERE oid = 'public.external_listings'::regclass AND relrowsecurity)
    AND EXISTS (SELECT 1 FROM pg_catalog.pg_constraint
                WHERE conrelid = 'public.external_listings'::regclass
                  AND conname = 'ck_external_publish_rights'
                  AND convalidated
                  AND pg_catalog.pg_get_constraintdef(oid) LIKE '%rights_confirmed%'
                  AND pg_catalog.pg_get_constraintdef(oid) NOT LIKE '%source_url%')
    AND NOT has_table_privilege('anon', 'public.external_listings', 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
    AND NOT has_table_privilege('authenticated', 'public.external_listings', 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
    AND NOT has_table_privilege(current_user, 'public.external_listings', 'SELECT,INSERT,UPDATE,DELETE')
    AND (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
         WHERE n.nspname='public' AND c.relname IN ('property_import_batches','property_import_keys')
           AND c.relrowsecurity AND NOT has_table_privilege('anon',c.oid,'SELECT,INSERT,UPDATE,DELETE')
           AND NOT has_table_privilege('authenticated',c.oid,'SELECT,INSERT,UPDATE,DELETE')
           AND NOT has_table_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE,DELETE')) = 2
    AND (SELECT count(*) FROM pg_attribute WHERE attrelid='public.properties'::regclass AND attname IN ('security_deposit','target_tenant','furnishing','full_address') AND NOT attnotnull AND NOT attisdropped) = 4
    THEN 'verified'  ELSE 'not_verified' END;
COMMIT;
