#!/usr/bin/env python3
"""
GDMSPL CMS seed script.

Seeds the previously hardcoded website content into the admin API:
  - project categories
  - projects (cover/gallery images left empty for later upload)
  - team members (image_url empty for later upload)
  - office locations
  - career categories (optional; skipped if endpoint missing)

Usage (from this repo or copy to the server):

  pip install requests

  python seed.py ^
    --api-url http://localhost:8001/api/v1 ^
    --email admin@example.com ^
    --password your-password

  # Or production:
  python seed.py --api-url https://api.gdmspl.com/api/v1 --email ... --password ...

Data file (default):
  src/data/cms-seed-data.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    print("Missing dependency: pip install requests", file=sys.stderr)
    sys.exit(1)


ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "src" / "data" / "cms-seed-data.json"


class ApiClient:
    def __init__(self, base_url: str, token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def login(self, email: str, password: str) -> str:
        r = self.session.post(
            f"{self.base_url}/auth/login",
            json={"email": email, "password": password},
            timeout=60,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Login failed ({r.status_code}): {r.text}")
        data = r.json()
        token = data.get("access_token")
        if not token:
            raise RuntimeError(f"Login response missing access_token: {data}")
        self.session.headers["Authorization"] = f"Bearer {token}"
        return token

    def get(self, path: str, **params: Any) -> Any:
        r = self.session.get(f"{self.base_url}{path}", params=params or None, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"GET {path} failed ({r.status_code}): {r.text}")
        return r.json()

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        r = self.session.post(f"{self.base_url}{path}", json=payload, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"POST {path} failed ({r.status_code}): {r.text}")
        return r.json() if r.content else {}

    def patch(self, path: str, payload: dict[str, Any]) -> Any:
        r = self.session.patch(f"{self.base_url}{path}", json=payload, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"PATCH {path} failed ({r.status_code}): {r.text}")
        return r.json() if r.content else {}


def items_of(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        return payload.get("items") or []
    return []


def index_by(items: list[dict[str, Any]], *keys: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for item in items:
        for key in keys:
            val = item.get(key)
            if val is not None and str(val).strip():
                out[str(val).strip().lower()] = item
    return out


def seed_project_categories(api: ApiClient, rows: list[dict[str, Any]]) -> dict[str, str]:
    print("\n== Project categories ==")
    existing = index_by(
        items_of(api.get("/admin/project-categories")),
        "slug",
        "name",
    )
    id_by_name: dict[str, str] = {}

    for row in rows:
        name = row["name"]
        slug = row["slug"]
        found = existing.get(slug.lower()) or existing.get(name.lower())
        if found:
            print(f"  skip  {name}")
            id_by_name[name] = str(found["id"])
            continue
        created = api.post(
            "/admin/project-categories",
            {
                "name": name,
                "slug": slug,
                "display_order": row.get("display_order", 0),
            },
        )
        print(f"  create {name}")
        id_by_name[name] = str(created["id"])
        existing[slug.lower()] = created
        existing[name.lower()] = created

    return id_by_name


def seed_projects(
    api: ApiClient,
    rows: list[dict[str, Any]],
    category_ids_by_name: dict[str, str],
    placeholder_image: str,
) -> None:
    print("\n== Projects ==")
    existing = index_by(
        items_of(api.get("/admin/projects", page=1, page_size=200)),
        "slug",
        "title",
    )

    for row in rows:
        slug = row["slug"]
        title = row["title"]
        if existing.get(slug.lower()) or existing.get(title.lower()):
            print(f"  skip  {slug}")
            continue

        category_ids = []
        for cat_name in row.get("category_names") or []:
            cid = category_ids_by_name.get(cat_name)
            if cid:
                category_ids.append(cid)
            else:
                print(f"  warn  missing category '{cat_name}' for {slug}")

        cover = (row.get("cover_image_url") or "").strip() or placeholder_image
        if not cover:
            # Many backends require cover_image_url; use a tiny transparent PNG data URL only if allowed.
            # Prefer leaving a clear placeholder string the admin can replace.
            cover = "https://placehold.co/1600x1000/png?text=Upload+Cover"

        payload = {
            "slug": slug,
            "title": title,
            "short_description": row.get("short_description") or title,
            "full_brief": row.get("full_brief") or row.get("short_description") or title,
            "cover_image_url": cover,
            "client": row.get("client") or "N/A",
            "area": row.get("area") or "N/A",
            "cost": row.get("cost") or "N/A",
            "status": row.get("status") or "N/A",
            "location": row.get("location") or "N/A",
            "scope": row.get("scope") or "",
            "is_published": bool(row.get("is_published", True)),
            "display_order": int(row.get("display_order") or 0),
            "category_ids": category_ids,
            "gallery": row.get("gallery") or [],
        }
        api.post("/admin/projects", payload)
        print(f"  create {slug}")


def seed_team(api: ApiClient, rows: list[dict[str, Any]], placeholder_image: str) -> None:
    print("\n== Team members ==")
    existing = index_by(
        items_of(api.get("/admin/team-members", page=1, page_size=200)),
        "slug",
        "name",
    )

    for row in rows:
        name = row["name"]
        slug = row.get("slug") or name
        if existing.get(str(slug).lower()) or existing.get(name.lower()):
            print(f"  skip  {name}")
            continue

        image_url = (row.get("image_url") or "").strip() or placeholder_image
        if not image_url:
            image_url = "https://placehold.co/800x1000/png?text=Upload+Photo"

        payload = {
            "name": name,
            "role": row.get("role") or "",
            "bio": row.get("bio") or "",
            "image_url": image_url,
            "display_order": int(row.get("display_order") or 0),
            "is_featured": bool(row.get("is_featured", False)),
            "is_published": bool(row.get("is_published", True)),
            "slug": slug,
        }
        api.post("/admin/team-members", payload)
        print(f"  create {name}")


def seed_locations(api: ApiClient, rows: list[dict[str, Any]]) -> None:
    print("\n== Office locations ==")
    try:
        existing_payload = api.get("/admin/office-locations", page=1, page_size=100)
    except RuntimeError as exc:
        print(f"  skip  office-locations endpoint unavailable: {exc}")
        return

    existing = index_by(items_of(existing_payload), "slug", "name")

    for row in rows:
        name = row["name"]
        slug = row["slug"]
        if existing.get(slug.lower()) or existing.get(name.lower()):
            print(f"  skip  {name}")
            continue
        payload = {
            "name": name,
            "slug": slug,
            "office": row["office"],
            "phone": row["phone"],
            "email": row["email"],
            "website": row.get("website") or "www.gdmspl.com",
            "map_url": row.get("map_url") or "",
            "lat": row.get("lat"),
            "lng": row.get("lng"),
            "map_offset_x": row.get("map_offset_x", 0),
            "map_offset_y": row.get("map_offset_y", 0),
            "map_label_width": row.get("map_label_width", 14),
            "display_order": row.get("display_order", 0),
            "is_published": bool(row.get("is_published", True)),
        }
        api.post("/admin/office-locations", payload)
        print(f"  create {name}")


def seed_career_categories(api: ApiClient, rows: list[dict[str, Any]]) -> None:
    print("\n== Career categories ==")
    try:
        existing_payload = api.get("/admin/career-categories")
    except RuntimeError as exc:
        print(f"  skip  career-categories endpoint unavailable: {exc}")
        return

    existing = index_by(items_of(existing_payload) if not isinstance(existing_payload, list) else existing_payload, "slug", "name")
    # Some APIs return a bare list for career categories
    if isinstance(existing_payload, list):
        existing = index_by(existing_payload, "slug", "name")

    for row in rows:
        name = row["name"]
        slug = row["slug"]
        if existing.get(slug.lower()) or existing.get(name.lower()):
            print(f"  skip  {name}")
            continue
        try:
            api.post(
                "/admin/career-categories",
                {
                    "name": name,
                    "slug": slug,
                    "display_order": row.get("display_order", 0),
                },
            )
            print(f"  create {name}")
        except RuntimeError as exc:
            print(f"  fail  {name}: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed GDMSPL CMS content via admin API")
    parser.add_argument(
        "--api-url",
        default="http://localhost:8001/api/v1",
        help="API base URL including /api/v1",
    )
    parser.add_argument("--email", required=True, help="Admin email")
    parser.add_argument("--password", required=True, help="Admin password")
    parser.add_argument(
        "--data",
        default=str(DEFAULT_DATA),
        help="Path to cms-seed-data.json",
    )
    parser.add_argument(
        "--placeholder-image",
        default="",
        help="Optional HTTPS image URL used when cover/team image is empty",
    )
    parser.add_argument(
        "--skip-projects",
        action="store_true",
    )
    parser.add_argument(
        "--skip-team",
        action="store_true",
    )
    parser.add_argument(
        "--skip-locations",
        action="store_true",
    )
    parser.add_argument(
        "--skip-career-categories",
        action="store_true",
    )
    args = parser.parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        print(f"Data file not found: {data_path}", file=sys.stderr)
        return 1

    data = json.loads(data_path.read_text(encoding="utf-8"))
    print(f"Loaded seed data from {data_path}")
    print(f"Counts: {json.dumps(data.get('meta', {}).get('counts', {}), indent=2)}")

    api = ApiClient(args.api_url)
    api.login(args.email, args.password)
    print(f"Authenticated against {args.api_url}")

    category_ids = seed_project_categories(api, data.get("project_categories") or [])

    if not args.skip_projects:
        seed_projects(
            api,
            data.get("projects") or [],
            category_ids,
            args.placeholder_image,
        )

    if not args.skip_team:
        seed_team(api, data.get("team_members") or [], args.placeholder_image)

    if not args.skip_locations:
        seed_locations(api, data.get("office_locations") or [])

    if not args.skip_career_categories:
        seed_career_categories(api, data.get("career_categories") or [])

    print("\nDone. Upload images in Admin for projects/team members as needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
