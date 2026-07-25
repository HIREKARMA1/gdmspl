import api from "@/lib/api";

/** Client-approved career opening types (landing + admin). */
export const ALLOWED_CAREER_CATEGORY_SLUGS = [
  "architects",
  "pmc-roles-project-management",
  "administration",
  "interior-designers",
];

/** Old/extra DB slugs → canonical slug used for counting. */
export const CAREER_CATEGORY_SLUG_ALIASES = {
  arch: "architects",
};

/** Display fallbacks when API category has no icon/description. */
export const CAREER_CATEGORY_META = {
  architects: {
    icon: "🏛️",
    description: "Shaping the skyline with visionary concepts.",
  },
  "pmc-roles-project-management": {
    icon: "🏗️",
    description: "Ensuring seamless project execution, coordination, and delivery.",
  },
  administration: {
    icon: "💼",
    description: "Managing studio operations, finance, and human resources.",
  },
  "interior-designers": {
    icon: "🛋️",
    description: "Crafting the intimate human experience.",
  },
};

export function normalizeCareerCategorySlug(slug) {
  if (!slug) return "";
  return CAREER_CATEGORY_SLUG_ALIASES[slug] || slug;
}

export function isAllowedCareerCategory(cat) {
  return ALLOWED_CAREER_CATEGORY_SLUGS.includes(cat?.slug);
}

export async function fetchCareerCategories() {
  const { data } = await api.get("/admin/career-categories");
  const items = Array.isArray(data) ? data : data.items || [];
  return items.filter((c) => c.is_active !== false && isAllowedCareerCategory(c));
}

export async function fetchPublicCareerCategories() {
  const { data } = await api.get("/career-categories");
  const items = Array.isArray(data) ? data : data.items || [];
  return items.filter((c) => c.is_active !== false && isAllowedCareerCategory(c));
}

/**
 * Build landing-page category cards with live published opening counts.
 * Prefer API categories; fall back to allowed meta if API is empty.
 */
export function buildCareerCategoryCards(categories = [], jobs = []) {
  const countsBySlug = {};

  for (const job of jobs) {
    const slug = normalizeCareerCategorySlug(job.category?.slug);
    if (!slug || !ALLOWED_CAREER_CATEGORY_SLUGS.includes(slug)) continue;
    countsBySlug[slug] = (countsBySlug[slug] || 0) + 1;
  }

  const fromApi = (categories || [])
    .filter(isAllowedCareerCategory)
    .slice()
    .sort((a, b) => (a.display_order ?? 0) - (b.display_order ?? 0))
    .map((cat) => {
      const meta = CAREER_CATEGORY_META[cat.slug] || {};
      return {
        id: cat.id,
        slug: cat.slug,
        name: cat.name,
        icon:
          cat.icon && /[\u{1F300}-\u{1FAFF}]/u.test(cat.icon)
            ? cat.icon
            : meta.icon || "💼",
        description: cat.description || meta.description || "",
        count: countsBySlug[cat.slug] || 0,
      };
    });

  if (fromApi.length) return fromApi;

  return ALLOWED_CAREER_CATEGORY_SLUGS.map((slug) => {
    const meta = CAREER_CATEGORY_META[slug] || {};
    const nameMap = {
      architects: "Architects",
      "pmc-roles-project-management": "PMC Roles (Project Management)",
      administration: "Administration",
      "interior-designers": "Interior Designers",
    };
    return {
      id: slug,
      slug,
      name: nameMap[slug] || slug,
      icon: meta.icon || "💼",
      description: meta.description || "",
      count: countsBySlug[slug] || 0,
    };
  });
}

export async function fetchAdminJobOpenings(params = {}) {
  const { data } = await api.get("/admin/job-openings", {
    params: { page: 1, page_size: 50, ...params },
  });
  return {
    items: data.items || [],
    total: data.total ?? data.items?.length ?? 0,
    page: data.page ?? 1,
    page_size: data.page_size ?? 20,
  };
}

export async function fetchPublicJobOpenings(params = {}) {
  const { data } = await api.get("/job-openings", {
    params: { page: 1, page_size: 100, ...params },
  });
  return {
    items: data.items || [],
    total: data.total ?? data.items?.length ?? 0,
  };
}

export async function fetchAdminJobOpening(id) {
  const { data } = await api.get(`/admin/job-openings/${id}`);
  return data;
}

export async function createJobOpening(payload) {
  const { data } = await api.post("/admin/job-openings", payload);
  return data;
}

export async function updateJobOpening(id, payload) {
  const { data } = await api.patch(`/admin/job-openings/${id}`, payload);
  return data;
}

export async function deleteJobOpening(id) {
  const { data } = await api.delete(`/admin/job-openings/${id}`);
  return data;
}

export async function submitJobApplication(formData) {
  const { data } = await api.post("/job-applications", formData);
  return data;
}

/** Map API job → admin form state */
export function jobToFormState(job) {
  return {
    title: job.title || "",
    category_id: job.category?.id || "",
    location: job.location || "",
    employment_type: job.employment_type || "Full-time",
    experience: job.experience || "",
    intro: job.description?.intro || "",
    responsibilities: job.description?.responsibilities?.length
      ? [...job.description.responsibilities]
      : [""],
    requirements: job.description?.requirements?.length
      ? [...job.description.requirements]
      : [""],
    is_published: job.is_published ?? true,
  };
}

export function emptyJobForm() {
  return {
    title: "",
    category_id: "",
    location: "",
    employment_type: "Full-time",
    experience: "",
    intro: "",
    responsibilities: [""],
    requirements: [""],
    is_published: true,
  };
}

/** Form state → create/update payload (filters empty list lines) */
export function formStateToPayload(form) {
  return {
    title: form.title.trim(),
    category_id: form.category_id,
    location: form.location.trim(),
    employment_type: form.employment_type.trim(),
    experience: form.experience.trim(),
    intro: form.intro.trim(),
    responsibilities: form.responsibilities.map((s) => s.trim()).filter(Boolean),
    requirements: form.requirements.map((s) => s.trim()).filter(Boolean),
    is_published: Boolean(form.is_published),
  };
}
