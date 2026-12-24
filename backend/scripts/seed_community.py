"""Seed community demo data (facilities, vendors, quotes, visitors, notices, contacts, deliveries, alerts & grocery catalog).

Run AFTER applying supabase/setup.sql in Supabase SQL Editor and running seed_demo.py:
    cd backend
    ./.venv/bin/python scripts/seed_community.py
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

    # 8. Seed AI Grocery Marketplace Categories, Products, Inventory & Sample Group Campaign
    try:
        categories_seed = [
            {"slug": "fruits-vegetables", "name": "Fruits and vegetables", "description": "Fresh farm produce & organic greens", "sort_order": 1},
            {"slug": "dairy", "name": "Dairy products", "description": "Milk, yogurt, butter, and farm eggs", "sort_order": 2},
            {"slug": "bakery", "name": "Bakery", "description": "Freshly baked sourdough, loaves, and buns", "sort_order": 3},
            {"slug": "rice-grains", "name": "Rice and grains", "description": "Basmati rice, pulses, oats, and flour", "sort_order": 4},
            {"slug": "snacks", "name": "Snacks", "description": "Roasted nuts, granola, and wholesome snacks", "sort_order": 5},
            {"slug": "household", "name": "Household essentials", "description": "Eco cleaners, dish soap, and paper goods", "sort_order": 6},
            {"slug": "personal-care", "name": "Personal care", "description": "Herbal shampoos, soaps, and daily care", "sort_order": 7},
        ]
        for cat in categories_seed:
            client.table("grocery_categories").upsert(cat, on_conflict="slug").execute()
        cat_rows = client.table("grocery_categories").select("id, slug").execute().data or []
        cat_by_slug = {c["slug"]: c["id"] for c in cat_rows}

        products_seed = [
            ("fruits-vegetables", "Organic Tomatoes", "Vine-ripened chemical-free farm tomatoes.", "kg", 3.20, 2.15, 10, 45, "https://images.unsplash.com/photo-1546094096-0df4bcaaa337?w=400&auto=format&fit=crop&q=80"),
            ("fruits-vegetables", "Crisp Honeycrisp Apples", "Sweet orchard-picked apples packed fresh.", "kg", 4.50, 3.25, 12, 30, "https://images.unsplash.com/photo-1560806887-1e4cd0b6cbd6?w=400&auto=format&fit=crop&q=80"),
            ("dairy", "A2 Organic Whole Milk", "Grass-fed pasteurized whole milk in glass bottle.", "liter", 2.80, 2.05, 15, 40, "https://images.unsplash.com/photo-1550583724-b2692b85b150?w=400&auto=format&fit=crop&q=80"),
            ("bakery", "Artisan Sourdough Bread", "Slow-fermented crusty bakery loaf baked daily.", "loaf", 4.20, 2.90, 12, 24, "https://images.unsplash.com/photo-1509440159596-0249088772ff?w=400&auto=format&fit=crop&q=80"),
            ("rice-grains", "Aged Basmati Rice", "Extra-long grain aromatic Himalayan basmati.", "kg", 3.60, 2.45, 25, 80, "https://images.unsplash.com/photo-1586201375761-83865001e31c?w=400&auto=format&fit=crop&q=80"),
            ("snacks", "Roasted California Almonds", "Lightly salted dry-roasted whole almonds.", "pack", 6.50, 4.80, 10, 28, "https://images.unsplash.com/photo-1508061253366-f7da158b6d46?w=400&auto=format&fit=crop&q=80"),
            ("household", "Plant-Based Dish Wash Liquid", "Lemon-verbena concentrated gentle dish liquid.", "bottle", 5.20, 3.70, 10, 35, "https://images.unsplash.com/photo-1585421514738-01798e348b17?w=400&auto=format&fit=crop&q=80"),
            ("personal-care", "Botanical Tea Tree Shampoo", "Sulfate-free daily scalp and hair cleanser.", "bottle", 7.90, 5.60, 8, 22, "https://images.unsplash.com/photo-1556228720-195a672e8a03?w=400&auto=format&fit=crop&q=80"),
        ]
        existing_prods = client.table("grocery_products").select("id, name").execute().data or []
        existing_names = {p["name"] for p in existing_prods}
        for slug, name, desc, unit, price, bulk_price, min_bulk, stock, img in products_seed:
            cat_id = cat_by_slug.get(slug)
            if not cat_id or name in existing_names:
                continue
            ins = client.table("grocery_products").insert(
                {
                    "category_id": cat_id,
                    "name": name,
                    "description": desc,
                    "unit": unit,
                    "price": price,
                    "bulk_price": bulk_price,
                    "min_bulk_quantity": min_bulk,
                    "image_url": img,
                    "active": True,
                }
            ).execute()
            pid = ins.data[0]["id"]
            client.table("inventory").upsert(
                {"product_id": pid, "stock_quantity": stock, "reserved_quantity": 0}
            ).execute()

        existing_campaigns = client.table("group_purchase_campaigns").select("id").limit(1).execute().data or []
        if not existing_campaigns:
            all_prods = client.table("grocery_products").select("id, name, unit, price, bulk_price, min_bulk_quantity").execute().data or []
            bread = next((p for p in all_prods if "Sourdough" in p["name"]), all_prods[0] if all_prods else None)
            if bread:
                c_ins = client.table("group_purchase_campaigns").insert(
                    {
                        "campaign_reference": "GRP-DEMO-001",
                        "product_id": bread["id"],
                        "title": f"Community Bulk Buy: {bread['name']}",
                        "target_quantity": bread["min_bulk_quantity"],
                        "current_quantity": 4,
                        "unit": bread["unit"],
                        "unit_price": bread["price"],
                        "bulk_unit_price": bread["bulk_price"],
                        "status": "open",
                        "recommended_by_ai": True,
                        "ai_rationale": "Multiple households requested weekly fresh bread deliveries; bulk bakery lot saves 31%.",
                        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=36)).isoformat(),
                    }
                ).execute()
                if residents and c_ins.data:
                    client.table("group_purchase_participants").insert(
                        {
                            "campaign_id": c_ins.data[0]["id"],
                            "resident_id": residents[0]["id"],
                            "quantity": 4,
                            "estimated_cost": round(4 * float(bread["bulk_price"]), 2),
                            "approval_status": "approved",
                        }
                    ).execute()
    except Exception as exc:
        print(f"Note: Grocery marketplace tables skipped or pending migration ({exc}).")

    # 9. Seed 6 AI Specialist Agents & 10 Event-Driven Workflow Definitions
    try:
        agents_seed = [
            {
                "agent_key": "resident_agent",
                "display_name": "Resident Agent",
                "domain": "resident",
                "description": "Understands resident natural-language queries, retrieves profile/bookings/orders, and triggers permitted workflows.",
                "responsibilities": [
                    "Understand natural-language resident requests",
                    "Retrieve authorized resident profile, bookings, and grocery orders",
                    "Explain community services and trigger permitted workflows",
                ],
                "enabled": True,
            },
            {
                "agent_key": "security_agent",
                "display_name": "Security Agent",
                "domain": "visitor",
                "description": "Processes visitor registration, routes approval requests, tracks gate events, flags anomalies, and logs incident alerts.",
                "responsibilities": [
                    "Process visitor registration & identify host apartment",
                    "Create visitor approval requests (never auto-approves entry)",
                    "Detect unusual visitor activity & report security incidents",
                ],
                "enabled": True,
            },
            {
                "agent_key": "booking_agent",
                "display_name": "Booking Agent",
                "domain": "facility",
                "description": "Handles natural-language facility discovery, real-time availability checks, slot recommendations, bookings, and cancellations.",
                "responsibilities": [
                    "Retrieve active community facilities & check live availability",
                    "Recommend open time slots & create confirmed bookings",
                    "Handle cancellations & booking reminder workflows",
                ],
                "enabled": True,
            },
            {
                "agent_key": "grocery_agent",
                "display_name": "Grocery Agent",
                "domain": "procurement",
                "description": "Analyzes resident demand, aggregates bulk quantities with deterministic backend pricing, and requests admin approval for supplier orders.",
                "responsibilities": [
                    "Analyze grocery demand & recommend bulk purchase campaigns",
                    "Aggregate quantities & calculate deterministic costs",
                    "Request admin approval for bulk supplier purchases",
                ],
                "enabled": True,
            },
            {
                "agent_key": "maintenance_agent",
                "display_name": "Maintenance Agent",
                "domain": "maintenance",
                "description": "Classifies maintenance complaints, assigns priority rules, recommends technicians, tracks work orders, and notifies residents.",
                "responsibilities": [
                    "Classify complaint categories & rule-based priority",
                    "Recommend eligible technicians & manage assignments",
                    "Monitor progress & notify residents upon completion",
                ],
                "enabled": True,
            },
            {
                "agent_key": "notification_agent",
                "display_name": "Notification Agent",
                "domain": "notification",
                "description": "Routes workflow events to authorized recipients across in-app, Supabase Realtime, email, and push channels with deduplication.",
                "responsibilities": [
                    "Resolve role-scoped recipients & notification preferences",
                    "Deliver in-app, Realtime, email & push notifications",
                    "Prevent duplicate alerts via dedupe keys",
                ],
                "enabled": True,
            },
        ]
        for ag in agents_seed:
            client.table("ai_agents").upsert(ag, on_conflict="agent_key").execute()

        workflows_seed = [
            ("visitor_registered_wf", "Visitor Registration & Host Approval", "visitor_registered", "security_agent", ["verify_host_apartment", "check_visitor_anomalies", "notify_host_resident"]),
            ("visitor_approved_wf", "Visitor Approval Gate Notification", "visitor_approved", "security_agent", ["log_approval", "notify_security_gate"]),
            ("booking_created_wf", "Booking Confirmation & Reminder", "booking_created", "booking_agent", ["send_booking_confirmation", "schedule_reminder"]),
            ("booking_cancelled_wf", "Booking Cancellation Cleanup", "booking_cancelled", "booking_agent", ["release_slot", "notify_resident_cancellation"]),
            ("grocery_order_placed_wf", "Grocery Order Fulfillment & Demand Scan", "grocery_order_placed", "grocery_agent", ["confirm_order_notification", "analyze_grocery_demand"]),
            ("group_purchase_target_reached_wf", "Group Buy Bulk Approval Checkpoint", "group_purchase_target_reached", "grocery_agent", ["create_admin_approval_request", "notify_target_reached"]),
            ("complaint_submitted_wf", "Complaint Triage & Technician Suggestion", "complaint_submitted", "maintenance_agent", ["classify_complaint", "recommend_technicians", "notify_resident"]),
            ("ticket_assigned_wf", "Technician Dispatch Notification", "ticket_assigned", "maintenance_agent", ["notify_technician", "notify_resident"]),
            ("ticket_completed_wf", "Maintenance Completion Confirmation", "ticket_completed", "maintenance_agent", ["notify_resident_confirmation"]),
            ("emergency_incident_reported_wf", "Emergency Incident Escalation", "emergency_incident_reported", "security_agent", ["create_emergency_escalation", "notify_admins_urgent"]),
        ]
        for wkey, wname, trig, akey, steps in workflows_seed:
            client.table("workflow_definitions").upsert(
                {
                    "workflow_key": wkey,
                    "name": wname,
                    "trigger_event": trig,
                    "agent_key": akey,
                    "enabled": True,
                    "steps_config": steps,
                    "max_retries": 2,
                },
                on_conflict="workflow_key",
            ).execute()
    except Exception as exc:
        print(f"Note: AI agent/workflow tables skipped or pending setup.sql ({exc}).")

    print("Nestly community seed complete.")
    if not admin_users:
        print("Note: Run scripts/seed_demo.py first if admin/security/technician users are missing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
