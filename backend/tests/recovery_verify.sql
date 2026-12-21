-- Fails on missing relationships, recorded identifiers, revision, or audit privileges.
DO $$
BEGIN
  IF (SELECT version_num FROM alembic_version) <> '20261221_0018' THEN
    RAISE EXCEPTION 'Unexpected migration revision';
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
END $$;
