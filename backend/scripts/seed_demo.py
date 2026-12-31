"""Seed fictional demo users, apartments, technicians, and complaints in Supabase.

Usage:
    cd backend
    ./.venv/bin/python scripts/seed_demo.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from supabase import Client, create_client

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

APARTMENTS = [
    {
        "id": "11111111-1111-4111-8111-111111111101",
        "block": "A",
        "unit_number": "101",
        "status": "occupied",
    },
    {
        "id": "11111111-1111-4111-8111-111111111102",
        "block": "A",
        "unit_number": "102",
        "status": "occupied",
    },
    {
        "id": "11111111-1111-4111-8111-111111111103",
        "block": "A",
        "unit_number": "103",
        "status": "vacant",
    },
    {
        "id": "11111111-1111-4111-8111-111111111201",
        "block": "B",
        "unit_number": "201",
        "status": "occupied",
    },
    {
        "id": "11111111-1111-4111-8111-111111111202",
        "block": "B",
        "unit_number": "202",
        "status": "occupied",
    },
]

DEMO_USERS = [
    {
        "email": "resident1@nestly.local",
        "role": "resident",
        "display_name": "Aarav Mehta",
        "phone": "+1-555-0101",
        "apartment_id": "11111111-1111-4111-8111-111111111101",
        "relationship": "owner",
    },
    {
        "email": "resident2@nestly.local",
        "role": "resident",
        "display_name": "Maya Lin",
        "phone": "+1-555-0102",
        "apartment_id": "11111111-1111-4111-8111-111111111201",
        "relationship": "tenant",
    },
    {
        "email": "admin@nestly.local",
        "role": "admin",
        "display_name": "Priya Nair (Admin)",
        "phone": "+1-555-0199",
    },
    {
        "email": "security@nestly.local",
        "role": "security",
        "display_name": "Gate Desk Alpha",
        "phone": "+1-555-0188",
    },
    {
        "email": "tech1@nestly.local",
        "role": "maintenance",
        "display_name": "Carlos Rivera (Maintenance)",
        "phone": "+1-555-0177",
        "skills": ["plumbing", "hvac"],
    },
]


def _get_or_create_auth_user(client: Client, email: str, password: str, display_name: str) -> str:
    existing = client.auth.admin.list_users()
    users = existing if isinstance(existing, list) else getattr(existing, "users", [])
    for user in users:
        if getattr(user, "email", None) == email:
            return str(user.id)

    created = client.auth.admin.create_user(
        {
            "email": email,
            "password": password,
            "email_confirm": True,
            "user_metadata": {"display_name": display_name},
        }
    )
    return str(created.user.id)


def main() -> int:
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    demo_password = os.getenv("DEMO_USER_PASSWORD", "NestlyDemo123!")

    if (
        not supabase_url
        or not service_role_key
        or "your-project-ref" in supabase_url
        or "your-supabase-service-role-key" in service_role_key
    ):
        print(
            "Error: Set real SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in backend/.env first.",
            file=sys.stderr,
        )
        return 1

    client = create_client(supabase_url, service_role_key)

    # 1. Seed apartments
    for apt in APARTMENTS:
        client.table("apartments").upsert(apt, on_conflict="block,unit_number").execute()

    user_ids: dict[str, str] = {}

    # 2. Seed Auth users + authoritative profiles
    for spec in DEMO_USERS:
        uid = _get_or_create_auth_user(
            client,
            email=spec["email"],
            password=demo_password,
            display_name=spec["display_name"],
        )
        user_ids[spec["email"]] = uid

        client.table("profiles").upsert(
            {
                "id": uid,
                "role": spec["role"],
                "display_name": spec["display_name"],
                "phone": spec.get("phone"),
            },
            on_conflict="id",
        ).execute()

        if "apartment_id" in spec:
            existing_link = (
                client.table("resident_apartments")
                .select("id")
                .eq("resident_id", uid)
                .eq("apartment_id", spec["apartment_id"])
                .execute()
            )
            if not existing_link.data:
                client.table("resident_apartments").insert(
                    {
                        "resident_id": uid,
                        "apartment_id": spec["apartment_id"],
                        "relationship": spec["relationship"],
                    }
                ).execute()

        if spec["role"] == "maintenance":
            client.table("technicians").upsert(
                {
                    "profile_id": uid,
                    "skills": spec.get("skills", []),
                    "availability_status": "available",
                    "active": True,
                },
                on_conflict="profile_id",
            ).execute()

    # 3. Seed one sample complaint per demo resident if none exist yet
    sample_complaints = [
        {
            "resident_id": user_ids["resident1@nestly.local"],
            "apartment_id": "11111111-1111-4111-8111-111111111101",
            "category": "plumbing",
            "description": "Kitchen sink P-trap has a slow drip under the cabinet.",
            "priority": "medium",
            "status": "submitted",
        },
        {
            "resident_id": user_ids["resident2@nestly.local"],
            "apartment_id": "11111111-1111-4111-8111-111111111201",
            "category": "electrical",
            "description": "Hallway motion sensor light flickers continuously after 8 PM.",
            "priority": "low",
            "status": "submitted",
        },
    ]

    for sample in sample_complaints:
        existing = (
            client.table("complaints")
            .select("id")
            .eq("resident_id", sample["resident_id"])
            .limit(1)
            .execute()
        )
        if not existing.data:
            client.table("complaints").insert(sample).execute()

    print("Nestly demo seed complete.")
    print("Demo accounts (password from DEMO_USER_PASSWORD or NestlyDemo123!):")
    for spec in DEMO_USERS:
        print(f"  - {spec['email']} (role={spec['role']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
