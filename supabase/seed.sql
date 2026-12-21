-- Nestly Community Seed Data (Base Apartments)
-- Demo users, facilities, notices, contacts, deliveries, alerts, and grocery marketplace
-- catalog are seeded via `backend/scripts/seed_demo.py` and `backend/scripts/seed_community.py`.

INSERT INTO public.apartments (id, block, unit_number, floor_number, status)
VALUES
    ('11111111-1111-4111-8111-111111111101', 'A', '101', 1, 'occupied'),
    ('11111111-1111-4111-8111-111111111102', 'A', '102', 1, 'occupied'),
    ('11111111-1111-4111-8111-111111111103', 'A', '103', 1, 'vacant'),
    ('11111111-1111-4111-8111-111111111201', 'B', '201', 2, 'occupied'),
    ('11111111-1111-4111-8111-111111111202', 'B', '202', 2, 'occupied'),
    ('11111111-1111-4111-8111-111111111203', 'B', '203', 2, 'maintenance')
ON CONFLICT (block, unit_number) DO NOTHING;
