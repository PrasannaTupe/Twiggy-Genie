const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

type ApiOptions = {
  method?: string;
  token?: string | null;
  body?: unknown;
};

export async function apiRequest<T>(
  path: string,
  options: ApiOptions = {},
): Promise<T> {
  const headers = new Headers({
    Accept: "application/json",
  });

  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  if (options.token) {
    headers.set("Authorization", `Bearer ${options.token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method || "GET",
      headers,
      body:
        options.body !== undefined
          ? JSON.stringify(options.body)
          : undefined,
      cache: "no-store",
    });
  } catch {
    throw new Error(
      "Cannot connect to Twiggy Genie backend. Make sure your FastAPI server is running.",
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const fallback = `Request failed (${response.status})`;
    let message = fallback;

    if (typeof data === "string" && data.trim()) {
      message = formatApiErrorDetail(data, fallback);
    } else if (data && typeof data === "object") {
      const detail = (data as { detail?: unknown }).detail;
      message = formatApiErrorDetail(detail, fallback);
    }

    throw new Error(message);
  }

  return data as T;
}

const ALLERGEN_LABELS: Record<string, string> = {
  gluten: "gluten",
  peanut: "peanuts",
  dairy: "dairy",
  egg: "egg",
  shellfish: "shellfish",
  soy: "soy",
  tree_nut: "tree nuts",
};

const DIETARY_LABELS: Record<string, string> = {
  vegetarian: "vegetarian",
  eggetarian: "eggetarian",
  "non-vegetarian": "non-vegetarian",
  nonveg: "non-vegetarian",
  jain: "Jain",
};

function formatRestrictionReason(rawReason: string): string | null {
  const reason = rawReason.trim().toLowerCase();
  if (!reason) return null;

  if (reason.startsWith("allergen:")) {
    const key = reason.slice("allergen:".length);
    const label = ALLERGEN_LABELS[key] ?? key.replaceAll("_", " ");
    return `This dish contains or may contain ${label}, which conflicts with your saved allergy preferences.`;
  }

  if (reason.startsWith("diet:") || reason.startsWith("dietary:")) {
    const key = reason.split(":")[1] ?? "";
    const label = DIETARY_LABELS[key] ?? key.replaceAll("_", " ");
    return `This dish does not match your ${label} preference.`;
  }

  if (DIETARY_LABELS[reason]) {
    return `This dish does not match your ${DIETARY_LABELS[reason]} preference.`;
  }

  return null;
}

export function formatApiErrorDetail(detail: unknown, fallback = "Something went wrong. Please try again."): string {
  if (typeof detail === "string") {
    const trimmed = detail.trim();
    if (!trimmed || /^(\{|\[)/.test(trimmed)) return fallback;
    return trimmed;
  }

  if (detail && typeof detail === "object") {
    const record = detail as Record<string, unknown>;
    const reasons = Array.isArray(record.reasons)
      ? record.reasons.filter((item): item is string => typeof item === "string")
      : [];

    if (reasons.length > 0) {
      const allergenMatches = reasons
        .filter((r) => r.trim().toLowerCase().startsWith("allergen:"))
        .map((r) => {
          const key = r.trim().toLowerCase().slice("allergen:".length);
          return ALLERGEN_LABELS[key] ?? key.replaceAll("_", " ");
        });

      const otherMessages = reasons
        .filter((r) => !r.trim().toLowerCase().startsWith("allergen:"))
        .map(formatRestrictionReason)
        .filter((msg): msg is string => Boolean(msg));

      if (allergenMatches.length === 1 && otherMessages.length === 0) {
        return `This dish contains or may contain ${allergenMatches[0]}, which conflicts with your saved allergy preferences.`;
      }

      const parts: string[] = [];
      if (allergenMatches.length > 0) {
        const list =
          allergenMatches.length > 1
            ? `${allergenMatches.slice(0, -1).join(", ")} and ${allergenMatches[allergenMatches.length - 1]}`
            : allergenMatches[0];
        parts.push(
          `This dish contains or may contain ${list}, which conflicts with your saved allergy preferences.`,
        );
      }
      parts.push(...otherMessages);

      if (parts.length > 0) return parts.join(" ");
    }

    if (typeof record.message === "string" && record.message.trim()) {
      return record.message.trim();
    }
  }

  return fallback;
}