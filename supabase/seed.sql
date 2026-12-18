-- Nestly Sprint 1 Seed Data (Fictional Demo Community: Nestly Residences)
-- Run after 001_sprint1_schema.sql and 002_sprint1_rls.sql.
-- Note: Demo Auth users, profiles, resident_apartments, technicians, and sample
-- complaints are created via `backend/scripts/seed_demo.py` using Supabase Auth Admin API.

INSERT INTO public.apartments (id, block, unit_number, status)
VALUES
    ('11111111-1111-4111-8111-111111111101', 'A', '101', 'occupied'),
    ('11111111-1111-4111-8111-111111111102', 'A', '102', 'occupied'),
    ('11111111-1111-4111-8111-111111111103', 'A', '103', 'vacant'),
    ('11111111-1111-4111-8111-111111111201', 'B', '201', 'occupied'),
    ('11111111-1111-4111-8111-111111111202', 'B', '202', 'occupied'),
    ('11111111-1111-4111-8111-111111111203', 'B', '203', 'maintenance')
ON CONFLICT (block, unit_number) DO NOTHING;
