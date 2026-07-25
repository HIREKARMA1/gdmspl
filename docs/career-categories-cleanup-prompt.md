# Career categories cleanup — backend notes for `gdmspl-be`

Copy into a Cursor chat in the **gdmspl-be** repo if you need help applying this.

---

## Goal

Keep only **4** career opening categories (client requirement). Soft-delete extras so Admin Job Openings and the public “Evolving Together” cards stay clean.

### Keep (canonical)

| Name | Slug |
|------|------|
| Architects | `architects` |
| PMC Roles (Project Management) | `pmc-roles-project-management` |
| Administration | `administration` |
| Interior Designers | `interior-designers` |

### Soft-delete (extras currently in local DB)

| Name | Slug | Why |
|------|------|-----|
| Architects | `arch` | Duplicate of `architects` — jobs are currently tagged here |
| BIM Specialists | `bim` | Not one of the 4 client types |

---

## Required data migration

1. **Reassign jobs** from legacy `arch` → canonical `architects`  
   (`UPDATE job_openings SET category_id = <architects.id> WHERE category_id = <arch.id>`)

2. **Soft-delete** categories `arch` and `bim`  
   (`is_deleted=true`, `is_active=false`, set `deleted_at`)  
   Or use existing: `DELETE /api/v1/admin/career-categories/{id}`

3. Ensure the 4 canonical rows exist (seed already has them in `scripts/cms_seed_data.json`).

4. Optionally set `icon` + `description` on the 4 categories (frontend has fallbacks if null).

---

## Optional API enhancement (nice-to-have, not required)

Add `openings_count` on public `GET /career-categories` (count of published, non-deleted jobs per category). Frontend currently counts from `GET /job-openings` and works without this.

---

## Verify

```http
GET /api/v1/career-categories
```

Should return only the 4 active categories.

```http
GET /api/v1/job-openings?page=1&page_size=100
```

Every item’s `category.slug` should be one of the 4 canonical slugs.
