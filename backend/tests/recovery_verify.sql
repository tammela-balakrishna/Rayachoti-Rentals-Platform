-- Fails on missing relationships, recorded identifiers, revision, or audit privileges.
DO $$
BEGIN
  IF (SELECT array_agg(version_num::text ORDER BY version_num) FROM public.alembic_version)
     IS DISTINCT FROM ARRAY['20261226_0025']::text[] THEN
    RAISE EXCEPTION 'Unexpected migration revision';
  END IF;
  IF (SELECT count(*) FROM pg_attribute WHERE attrelid='public.properties'::regclass AND attname IN ('security_deposit','target_tenant','furnishing','full_address') AND NOT attnotnull AND NOT attisdropped) <> 4 THEN
    RAISE EXCEPTION 'Unknown property detail columns must accept NULL';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM users u
    JOIN properties p ON p.owner_id = u.id
    JOIN payments pay ON pay.property_id = p.id AND pay.user_id = u.id
    JOIN legal_consents lc ON lc.user_id = u.id
    WHERE u.id = '10000000-0000-0000-0000-000000000001'
      AND u.auth_user_id = '20000000-0000-0000-0000-000000000001'
      AND u.role = 'landlord' AND p.id = '30000000-0000-0000-0000-000000000001'
      AND p.rent_amount = 8500 AND pay.id = '40000000-0000-0000-0000-000000000001'
      AND pay.amount = 29900 AND lc.id = '50000000-0000-0000-0000-000000000001'
  ) THEN RAISE EXCEPTION 'Synthetic records or relationships were not preserved'; END IF;
  IF NOT EXISTS (
    SELECT 1 FROM admin_audit_events
    WHERE id = '60000000-0000-0000-0000-000000000001'
      AND actor_id = '10000000-0000-0000-0000-000000000002'
      AND target_id = '10000000-0000-0000-0000-000000000001'
      AND action = 'user_updated' AND fields::jsonb = '["role"]'::jsonb
  ) THEN RAISE EXCEPTION 'Audit record missing'; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_class WHERE oid = 'admin_audit_events'::regclass AND relrowsecurity)
    OR has_table_privilege('anon', 'admin_audit_events', 'SELECT,INSERT,UPDATE,DELETE')
    OR has_table_privilege('authenticated', 'admin_audit_events', 'SELECT,INSERT,UPDATE,DELETE')
  THEN RAISE EXCEPTION 'Audit table must be private'; END IF;
  IF NOT EXISTS (SELECT 1 FROM scheduled_job_health WHERE job='digests' AND status='success' AND duration_ms=12)
    OR NOT EXISTS (SELECT 1 FROM pg_class WHERE oid='scheduled_job_health'::regclass AND relrowsecurity)
    OR has_table_privilege('anon','scheduled_job_health','SELECT,INSERT,UPDATE,DELETE')
    OR has_table_privilege('authenticated','scheduled_job_health','SELECT,INSERT,UPDATE,DELETE')
  THEN RAISE EXCEPTION 'Scheduler heartbeat missing or exposed'; END IF;
  -- Exercise Phase 2 schema and privacy checks both before and after archive restoration.
  IF (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname='public' AND c.relkind='r'
        AND c.relname IN ('rental_leads','rental_lead_events','rental_conversations',
          'rental_messages','property_reports','tenancies','rent_invoices',
          'rent_payment_records','maintenance_requests','maintenance_events',
          'owner_listing_drafts','rental_buildings','rental_building_units',
          'rental_reviews','maintenance_attachments','external_listings','property_import_batches','property_import_keys')) <> 18
  THEN RAISE EXCEPTION 'Phase 2 tables missing'; END IF;
  IF (SELECT count(*) FROM pg_attribute
      WHERE attrelid='public.tenancies'::regclass AND NOT attisdropped
        AND ((attname='auto_invoice_enabled' AND atttypid='boolean'::regtype AND attnotnull)
          OR (attname='agreement_snapshot' AND atttypid='json'::regtype))) <> 2
  THEN RAISE EXCEPTION 'Phase 2 tenancy fields missing'; END IF;
  IF EXISTS (
      SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname='public' AND c.relkind='r'
        AND c.relname IN ('rental_leads','rental_lead_events','rental_conversations',
          'rental_messages','property_reports','tenancies','rent_invoices',
          'rent_payment_records','maintenance_requests','maintenance_events',
          'owner_listing_drafts','rental_buildings','rental_building_units',
          'rental_reviews','maintenance_attachments','external_listings','property_import_batches','property_import_keys')
        AND (NOT c.relrowsecurity
          OR has_table_privilege('anon',c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
          OR has_table_privilege('authenticated',c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER'))
  ) THEN RAISE EXCEPTION 'Phase 2 tables must be private'; END IF;
  IF NOT EXISTS (SELECT 1 FROM property_import_batches WHERE id='80000000-0000-0000-0000-000000000001' AND imported=1)
    OR NOT EXISTS (SELECT 1 FROM property_import_keys WHERE fingerprint=repeat('a',64) AND property_id='30000000-0000-0000-0000-000000000001')
  THEN RAISE EXCEPTION 'Native import records missing after recovery'; END IF;
  IF NOT EXISTS (SELECT 1 FROM external_listings WHERE source_key='synthetic-recovery-reference' AND monthly_rent_inr=7200 AND NOT published AND deposit_inr IS NULL)
  THEN RAISE EXCEPTION 'External reference draft missing after recovery'; END IF;
  IF NOT EXISTS (SELECT 1 FROM external_listings WHERE source_key='synthetic-published-reference' AND published AND rights_confirmed AND source_url IS NULL)
  THEN RAISE EXCEPTION 'Published unverified reference missing after recovery'; END IF;
  BEGIN
    UPDATE external_listings SET rights_confirmed=false WHERE source_key='synthetic-published-reference';
    RAISE EXCEPTION 'Published reference without permission accepted';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
END; $$;
