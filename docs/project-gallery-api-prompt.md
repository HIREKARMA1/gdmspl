# Project Gallery API — backend prompt for `gdsmpl-be`

Copy this into your Cursor chat inside the **gdmspl-be** repo.

---

## Goal

Fix / harden **project gallery** so Admin can add multiple gallery images on both **create** and **edit**, and the public project detail page can show them under **PROJECT GALLERY**.

Frontend already uploads files to `/admin/uploads/project-image` and expects gallery as:

```json
{ "image_url": "https://...", "display_order": 0 }
```

Current pain: gallery images do not reliably persist or show for new or existing projects. Update path especially cannot save gallery via PATCH today.

---

## Confirm existing pieces (do not break)

| Piece | Expected behavior |
|--------|-------------------|
| `POST /api/v1/admin/uploads/project-image` | multipart field `file` → `{ url, filename, key, purpose, mime_type, size_bytes }` |
| `POST /api/v1/admin/projects` | accepts nested `gallery: [{ image_url, display_order }]` and writes `project_gallery_images` |
| `POST /api/v1/admin/projects/{id}/gallery` | body `{ image_url, display_order }` → creates one row, returns `{ id, image_url, display_order }` |
| `DELETE /api/v1/admin/projects/{id}/gallery/{image_id}` | deletes that gallery row |
| `PATCH /api/v1/admin/projects/{id}/gallery/reorder` | `{ items: [{ id, display_order }] }` |
| `GET /api/v1/projects/{slug}` | returns `gallery: [{ id, image_url, display_order }]` |
| `GET /api/v1/admin/projects/{id}` | same `gallery` array + `category_ids` |

DB table (already exists locally): `project_gallery_images`  
Columns: `id`, `project_id` (FK), `image_url`, `display_order`

---

## Required fixes

### 1. Create must persist nested gallery (verify + fix if broken)

`POST /admin/projects` with:

```json
{
  "slug": "example",
  "title": "Example",
  "short_description": "...",
  "full_brief": "...",
  "cover_image_url": "https://...",
  "client": "...",
  "area": "...",
  "cost": "...",
  "status": "...",
  "location": "...",
  "scope": "...",
  "is_published": true,
  "display_order": 0,
  "category_ids": ["uuid"],
  "gallery": [
    { "image_url": "https://cdn.example/a.jpg", "display_order": 0 },
    { "image_url": "https://cdn.example/b.jpg", "display_order": 1 }
  ]
}
```

Must:

- Insert one `project_gallery_images` row per gallery item
- Return those rows in the response `gallery` array
- Ensure production / deployed code matches this (local code may already do it)

### 2. Update must be able to sync gallery (currently missing)

Today `ProjectUpdate` has **no** `gallery` field, and `PATCH /admin/projects/{id}` ignores gallery. Frontend therefore cannot save gallery on edit via the main save button.

**Add** optional gallery sync on update:

```json
{
  "...other project fields...",
  "gallery": [
    { "image_url": "https://cdn.example/a.jpg", "display_order": 0 },
    { "id": "existing-uuid", "image_url": "https://cdn.example/b.jpg", "display_order": 1 }
  ]
}
```

Recommended semantics when `gallery` is present in the PATCH body:

1. Items **with** `id` that belong to this project → keep / update `image_url` + `display_order`
2. Items **without** `id` → insert new gallery rows
3. Existing DB rows for this project **not** listed in the payload → delete them  
   (full replace/sync so frontend can send the final desired list)

When `gallery` is **omitted**, leave existing gallery unchanged.

Keep the dedicated endpoints working too (frontend may still call them):

- `POST /admin/projects/{id}/gallery`
- `DELETE /admin/projects/{id}/gallery/{image_id}`
- `PATCH /admin/projects/{id}/gallery/reorder`

### 3. Public detail must always return gallery

`GET /projects/{slug}` must:

- Load `gallery_images` (joinedload / selectinload)
- Return sorted by `display_order` ascending
- Never strip gallery from the response

List/card endpoint (`GET /projects`) can stay without gallery — detail is required.

### 4. Upload endpoint must stay stable

`POST /admin/uploads/project-image`:

- Auth: admin JWT required
- Field name: `file`
- Accept: jpg/jpeg/png/webp, max ~5MB
- Response must include `url` (frontend uses `uploaded.url` as `image_url` / `cover_image_url`)

If S3 / local storage fails, return a clear 4xx/5xx with a readable `detail` — do not return 200 with empty url.

---

## Schema sketch

```python
class GalleryImageCreate(BaseModel):
    image_url: str
    display_order: int = 0

class GalleryImageUpdateItem(BaseModel):
    id: Optional[UUID] = None          # present = existing row
    image_url: str
    display_order: int = 0

class ProjectCreate(...):
    category_ids: List[UUID]
    gallery: List[GalleryImageCreate] = []

class ProjectUpdate(...):
    # existing optional fields...
    gallery: Optional[List[GalleryImageUpdateItem]] = None  # ADD THIS

class GalleryImageResponse(BaseModel):
    id: UUID
    image_url: str
    display_order: int
```

---

## Acceptance tests (manual or automated)

1. **Upload** one image → get non-empty `url`.
2. **Create** project with 2 gallery URLs → DB has 2 rows; admin GET and public GET by slug both return `gallery.length === 2`.
3. **Edit** project via PATCH with `gallery` of 3 items (mix of new + existing ids) → final gallery length is 3; removed ids are gone.
4. **Edit** via `POST .../gallery` alone still works and returns `{ id, image_url, display_order }`.
5. **Delete** via `DELETE .../gallery/{image_id}` removes that image from subsequent GETs.
6. Unpublished / soft-deleted projects must not expose gallery publicly.

---

## Out of scope

- Do not change team-member or career upload routes.
- Do not require multipart on create/update project — gallery is **JSON URLs**, files go through `/admin/uploads/project-image` first.
- Do not add gallery to list/card responses unless needed later.

---

## After deploy

Tell frontend that:

1. Create may keep sending nested `gallery` on `POST /admin/projects`.
2. Edit may send final `gallery` array on `PATCH /admin/projects/{id}` (preferred), **or** keep using `POST/DELETE .../gallery`.
3. Public `GET /projects/{slug}` will include full `gallery`.
