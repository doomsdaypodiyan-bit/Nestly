"""Seed Week 2 demo data (facilities, vendors, quotes, visitors, grocery & group orders).

Run AFTER applying 003_week2_core_domains.sql and 004_week2_rls.sql and seed_demo.py:
    cd backend
    ./.venv/bin/python scripts/seed_week2.py
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def main() -> int:
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    if (
        not supabase_url
        or not service_role_key
        or "your-project-ref" in supabase_url
        or "your-supabase-service-role-key" in service_role_key
    ):
        print("Error: Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in backend/.env.", file=sys.stderr)
        return 1

    client = create_client(supabase_url, service_role_key)

    # 1. Seed Facilities
    facilities = [
        {
            "id": "22222222-2222-4222-8222-222222222101",
            "name": "Clubhouse Multi-Purpose Hall",
            "category": "hall",
            "description": "Air-conditioned community hall for gatherings, workshops, and resident events.",
            "location": "Central Clubhouse · Ground Floor",
            "capacity": 40,
            "opening_hours": {"open": "08:00", "close": "22:00"},
            "booking_duration_minutes": 120,
            "booking_charge": 50.00,
            "booking_rules": "Requires admin approval. No amplified music after 21:30. Leave hall tidy.",
            "requires_approval": True,
            "min_cancel_hours": 4,
            "active": True,
        },
        {
            "id": "22222222-2222-4222-8222-222222222102",
            "name": "Rooftop Tennis Court",
            "category": "sports",
            "description": "Floodlit synthetic court for singles or doubles play.",
            "location": "Block A Rooftop Deck",
            "capacity": 4,
            "opening_hours": {"open": "06:00", "close": "21:00"},
            "booking_duration_minutes": 60,
            "booking_charge": 0.00,
            "booking_rules": "Non-marking court shoes mandatory. Max 1 consecutive slot per resident.",
            "requires_approval": False,
            "min_cancel_hours": 2,
            "active": True,
        },
        {
            "id": "22222222-2222-4222-8222-222222222103",
            "name": "Quiet Co-Working Pod A",
            "category": "coworking",
            "description": "Private 6-seat study and video-conferencing pod with high-speed Wi-Fi.",
            "location": "Clubhouse Mezzanine · Wing B",
            "capacity": 6,
            "opening_hours": {"open": "07:00", "close": "23:00"},
            "booking_duration_minutes": 60,
            "booking_charge": 0.00,
            "booking_rules": "Maintain quiet study etiquette. Wipe whiteboard after use.",
            "requires_approval": False,
            "min_cancel_hours": 1,
            "active": True,
        },
        {
            "id": "22222222-2222-4222-8222-222222222104",
            "name": "Indoor Badminton Court",
            "category": "sports",
            "description": "Wooden-sprung indoor badminton court with tournament lighting.",
            "location": "Sports Pavilion · Level 1",
            "capacity": 4,
            "opening_hours": {"open": "06:00", "close": "22:00"},
            "booking_duration_minutes": 60,
            "booking_charge": 0.00,
            "booking_rules": "Indoor badminton shoes only. Bring your own shuttlecocks.",
            "requires_approval": False,
            "min_cancel_hours": 2,
            "active": True,
        },
        {
            "id": "22222222-2222-4222-8222-222222222105",
            "name": "Community Gymnasium",
            "category": "fitness",
            "description": "Strength training, cardio machines, and functional fitness zone.",
            "location": "Central Clubhouse · Level 2",
            "capacity": 12,
            "opening_hours": {"open": "05:00", "close": "22:00"},
            "booking_duration_minutes": 60,
            "booking_charge": 0.00,
            "booking_rules": "Carry a workout towel and sanitize equipment after use.",
            "requires_approval": False,
            "min_cancel_hours": 1,
            "active": True,
        },
        {
            "id": "22222222-2222-4222-8222-222222222106",
            "name": "Swimming Pool Lane Pass",
            "category": "swimming",
            "description": "Temperature-controlled lap pool with dedicated kids splash deck.",
            "location": "Courtyard Deck · Central Plaza",
            "capacity": 16,
            "opening_hours": {"open": "06:00", "close": "20:00"},
            "booking_duration_minutes": 60,
            "booking_charge": 0.00,
            "booking_rules": "Shower before entering pool. Children under 12 must be accompanied by an adult.",
            "requires_approval": False,
            "min_cancel_hours": 2,
            "active": True,
        },
        {
            "id": "22222222-2222-4222-8222-222222222107",
            "name": "Guest Suite A",
            "category": "guest_room",
            "description": "Furnished overnight community guest room for visiting family.",
            "location": "Block C · Floor 1",
            "capacity": 3,
            "opening_hours": {"open": "08:00", "close": "20:00"},
            "booking_duration_minutes": 480,
            "booking_charge": 35.00,
            "booking_rules": "Requires admin approval and valid guest ID at security desk.",
            "requires_approval": True,
            "min_cancel_hours": 12,
            "active": True,
        },
    ]
    for fac in facilities:
        client.table("facilities").upsert(fac, on_conflict="name").execute()

    # 2. Seed Curated Demo Vendors & Quotes (explicitly labeled source_type='demo')
    vendors = [
        {
            "id": "33333333-3333-4333-8333-333333333101",
            "name": "GreenBasket Wholesale (Demo)",
            "location_area": "Sector 4 Market · 1.8 km",
            "contact": "demo-orders@greenbasket.example",
            "source": "curated_demo",
            "active": True,
        },
        {
            "id": "33333333-3333-4333-8333-333333333102",
            "name": "FreshHarvest Co-op (Demo)",
            "location_area": "Oakridge Avenue · 2.4 km",
            "contact": "demo-orders@freshharvest.example",
            "source": "curated_demo",
            "active": True,
        },
    ]
    for v in vendors:
        client.table("vendors").upsert(v, on_conflict="name").execute()

    existing_quotes = client.table("vendor_quotes").select("id").limit(1).execute().data or []
    if not existing_quotes:
        client.table("vendor_quotes").insert(
            [
                {
                    "vendor_id": vendors[0]["id"],
                    "product": "Organic Tomatoes",
                    "unit": "kg",
                    "price": 2.40,
                    "availability": True,
                    "source_type": "demo",
                },
                {
                    "vendor_id": vendors[0]["id"],
                    "product": "Basmati Rice",
                    "unit": "kg",
                    "price": 1.85,
                    "availability": True,
                    "source_type": "demo",
                },
                {
                    "vendor_id": vendors[1]["id"],
                    "product": "Organic Tomatoes",
                    "unit": "kg",
                    "price": 2.65,
                    "availability": True,
                    "source_type": "demo",
                },
                {
                    "vendor_id": vendors[1]["id"],
                    "product": "Whole Milk",
                    "unit": "liter",
                    "price": 1.25,
                    "availability": True,
                    "source_type": "demo",
                },
            ]
        ).execute()

    # Lookup seeded demo users
    profiles = client.table("profiles").select("id, role, display_name").execute().data or []
    residents = [p for p in profiles if p["role"] == "resident"]
    security_users = [p for p in profiles if p["role"] == "security"]
    admin_users = [p for p in profiles if p["role"] == "admin"]

    # 3. Seed one sample visitor if none exist
    existing_visitors = client.table("visitors").select("id").limit(1).execute().data or []
    if not existing_visitors and security_users:
        now = datetime.now(timezone.utc)
        client.table("visitors").insert(
            {
                "host_apartment_id": "11111111-1111-4111-8111-111111111101",
                "visitor_name": "Rohan Kapoor",
                "purpose": "Package & appliance delivery",
                "expected_at": (now + timedelta(hours=1)).isoformat(),
                "expiry_at": (now + timedelta(hours=5)).isoformat(),
                "status": "pending",
                "created_by": security_users[0]["id"],
            }
        ).execute()

    # 4. Seed sample grocery request + demo group order proposal
    existing_groceries = client.table("grocery_requests").select("id").limit(1).execute().data or []
    if not existing_groceries and residents:
        target_date = (date.today() + timedelta(days=2)).isoformat()
        client.table("grocery_requests").insert(
            {
                "resident_id": residents[0]["id"],
                "apartment_id": "11111111-1111-4111-8111-111111111101",
                "product": "Organic Tomatoes",
                "quantity": 3,
                "unit": "kg",
                "requested_for": target_date,
                "status": "aggregated",
            }
        ).execute()

    existing_orders = client.table("group_orders").select("id").limit(1).execute().data or []
    if not existing_orders and residents:
        now = datetime.now(timezone.utc)
        order_res = (
            client.table("group_orders")
            .insert(
                {
                    "id": "44444444-4444-4444-8444-444444444101",
                    "proposal_status": "open_for_approval",
                    "vendor_id": vendors[0]["id"],
                    "total_estimate": 24.60,
                    "approval_status": "pending",
                    "order_status": "pending",
                    "source_type": "demo",
                    "expires_at": (now + timedelta(days=2)).isoformat(),
                }
            )
            .execute()
        )
        if order_res.data:
            order_id = order_res.data[0]["id"]
            client.table("group_order_items").insert(
                [
                    {
                        "group_order_id": order_id,
                        "product": "Organic Tomatoes",
                        "quantity": 5,
                        "unit": "kg",
                        "unit_price": 2.40,
                        "line_total": 12.00,
                    },
                    {
                        "group_order_id": order_id,
                        "product": "Basmati Rice",
                        "quantity": 6.8,
                        "unit": "kg",
                        "unit_price": 1.85,
                        "line_total": 12.60,
                    },
                ]
            ).execute()
            for res_profile in residents[:2]:
                client.table("order_participants").upsert(
                    {
                        "group_order_id": order_id,
                        "resident_id": res_profile["id"],
                        "quantity_share": "2.5 kg Tomatoes + 3.4 kg Rice",
                        "amount_share": 12.30,
                        "approval_status": "pending",
                    },
                    on_conflict="group_order_id,resident_id",
                ).execute()

    # 5. Seed one sample booking if none exist
    existing_bookings = client.table("bookings").select("id").limit(1).execute().data or []
    if not existing_bookings and residents:
        tomorrow = datetime.now(timezone.utc).replace(
            hour=10, minute=0, second=0, microsecond=0
        ) + timedelta(days=1)
        client.table("bookings").insert(
            {
                "facility_id": facilities[1]["id"],
                "resident_id": residents[0]["id"],
                "start_at": tomorrow.isoformat(),
                "end_at": (tomorrow + timedelta(hours=1)).isoformat(),
                "purpose": "Morning doubles match",
                "status": "confirmed",
            }
        ).execute()

    # 6. Seed Resident Portal Community Info & Family Members
    try:
        existing_family = client.table("family_members").select("id").limit(1).execute().data or []
        if not existing_family and residents:
            client.table("family_members").insert(
                [
                    {
                        "resident_id": residents[0]["id"],
                        "apartment_id": "11111111-1111-4111-8111-111111111101",
                        "full_name": "Ananya Mehta",
                        "relationship": "spouse",
                        "age": 32,
                        "phone": "+1-555-0142",
                    },
                    {
                        "resident_id": residents[0]["id"],
                        "apartment_id": "11111111-1111-4111-8111-111111111101",
                        "full_name": "Reya Mehta",
                        "relationship": "child",
                        "age": 7,
                    },
                ]
            ).execute()

        existing_notices = client.table("community_notices").select("id").limit(1).execute().data or []
        if not existing_notices:
            client.table("community_notices").insert(
                [
                    {
                        "title": "Scheduled Water Tank Cleaning — Block A & B",
                        "content": "Overhead tank sanitization will take place this Saturday from 10:00 AM to 1:00 PM. Please store water beforehand.",
                        "category": "maintenance",
                        "pinned": True,
                        "published_by": admin_users[0]["id"] if admin_users else None,
                    },
                    {
                        "title": "Smart Gate Visitor Approval Policy Reminder",
                        "content": "All delivery & guest entries require explicit resident app approval before security check-in.",
                        "category": "security",
                        "pinned": False,
                        "published_by": admin_users[0]["id"] if admin_users else None,
                    },
                    {
                        "title": "Weekly Organic Farm Co-op Window Open",
                        "content": "Submit grocery needs by Wednesday evening to join Friday's discounted wholesale community drop.",
                        "category": "general",
                        "pinned": False,
                        "published_by": admin_users[0]["id"] if admin_users else None,
                    },
                ]
            ).execute()

        existing_events = client.table("community_events").select("id").limit(1).execute().data or []
        if not existing_events:
            now = datetime.now(timezone.utc)
            client.table("community_events").insert(
                [
                    {
                        "title": "Community Yoga & Wellness Morning",
                        "description": "Guided outdoor sunrise yoga session followed by herbal tea.",
                        "location": "Clubhouse Multi-Purpose Lawn",
                        "event_date": (now + timedelta(days=3)).replace(hour=7, minute=30, second=0, microsecond=0).isoformat(),
                        "organizer": "Nestly Wellness Club",
                    },
                    {
                        "title": "Monthly Residents Townhall & Q&A",
                        "description": "Review quarterly maintenance upgrades, EV charging slots, and security improvements.",
                        "location": "Clubhouse Multi-Purpose Hall",
                        "event_date": (now + timedelta(days=7)).replace(hour=18, minute=0, second=0, microsecond=0).isoformat(),
                        "organizer": "Priya Nair · Community Admin",
                    },
                ]
            ).execute()

        existing_contacts = client.table("community_contacts").select("id").limit(1).execute().data or []
        if not existing_contacts:
            client.table("community_contacts").insert(
                [
                    {
                        "name": "Main Gate Security Desk",
                        "role_title": "24/7 Gate & Patrol Control",
                        "department": "Security",
                        "phone": "+1-555-0199",
                        "email": "security@nestly.local",
                        "availability": "24/7 Emergency & Gate",
                        "is_emergency": True,
                    },
                    {
                        "name": "Priya Nair",
                        "role_title": "Community Manager",
                        "department": "Administration",
                        "phone": "+1-555-0100",
                        "email": "admin@nestly.local",
                        "availability": "Mon–Sat · 09:00–18:00",
                        "is_emergency": False,
                    },
                    {
                        "name": "Carlos Rivera",
                        "role_title": "Lead Maintenance Engineer",
                        "department": "Facility Maintenance",
                        "phone": "+1-555-0177",
                        "email": "tech1@nestly.local",
                        "availability": "Daily · 08:00–20:00",
                        "is_emergency": False,
                    },
                ]
            ).execute()
    except Exception as exc:
        print(f"Note: Resident portal tables skipped or pending migration ({exc}).")

    # 7. Seed Security Portal sample delivery & alert
    try:
        if security_users:
            existing_deliveries = client.table("deliveries").select("id").limit(1).execute().data or []
            if not existing_deliveries:
                client.table("deliveries").insert(
                    {
                        "apartment_id": "11111111-1111-4111-8111-111111111101",
                        "resident_name": residents[0]["display_name"] if residents else "Aarav Mehta",
                        "delivery_type": "grocery",
                        "vendor_or_carrier": "GreenBasket Express",
                        "courier_name": "Vikram Singh",
                        "courier_mobile": "+1-555-0188",
                        "tracking_reference": "GB-88421",
                        "status": "notified",
                        "recorded_by": security_users[0]["id"],
                    }
                ).execute()
            existing_alerts = client.table("security_alerts").select("id").limit(1).execute().data or []
            if not existing_alerts:
                client.table("security_alerts").insert(
                    {
                        "title": "Side Service Gate Sensor Offline",
                        "description": "Magnetic gate latch sensor at Block B rear lane reported intermittent signal.",
                        "alert_type": "suspicious_activity",
                        "severity": "medium",
                        "location": "Block B Rear Service Gate",
                        "status": "open",
                        "reported_by": security_users[0]["id"],
                    }
                ).execute()
    except Exception as exc:
        print(f"Note: Security portal tables skipped or pending migration ({exc}).")

    print("Nestly Week 2 + Resident + Security Portal demo seed complete.")
    if not admin_users:
        print("Note: Run scripts/seed_demo.py first if admin/security/technician users are missing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
