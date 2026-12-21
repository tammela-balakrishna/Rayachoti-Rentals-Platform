-- Only used by the disposable PostgreSQL CI service.
INSERT INTO users (id, auth_user_id, name, phone, email, password_hash, role)
VALUES ('10000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000001',
        'Synthetic owner', '+918000000001', 'owner@example.test', '!synthetic', 'landlord'),
       ('10000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000002',
        'Synthetic admin', NULL, 'admin@example.test', '!synthetic', 'admin');
INSERT INTO properties (id, owner_id, slug, title, rent_amount, security_deposit,
                        bhk_type, neighborhood, full_address, images, amenities)
VALUES ('30000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000001',
        'synthetic-recovery', 'Synthetic rental', 8500, 17000, '2BHK', 'Masapeta', 'Synthetic', '[]', '{}');
INSERT INTO payments (id, user_id, property_id, razorpay_order_id, amount, plan_purchased, plan_duration_days)
VALUES ('40000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000001',
        '30000000-0000-0000-0000-000000000001', 'order_synthetic_recovery', 29900, 'Boost', 30);
INSERT INTO legal_consents (id, user_id, version, language)
VALUES ('50000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000001', '2026-12-17.1', 'en');
