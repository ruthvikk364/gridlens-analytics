const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
const TENANT_ID =
  process.env.NEXT_PUBLIC_TENANT_ID ||
  "00000000-0000-0000-0000-000000000001";

export async function fetchAPI(
  endpoint: string,
  params?: Record<string, string>
) {
  const url = new URL(`${API_BASE}${endpoint}`);
  url.searchParams.set("tenant_id", TENANT_ID);
  if (params)
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  const res = await fetch(url.toString(), { cache: "no-store" });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function postAPI(endpoint: string, body: FormData | object, params?: Record<string, string>) {
  const url = new URL(`${API_BASE}${endpoint}`);
  url.searchParams.set("tenant_id", TENANT_ID);
  if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));

  const isFormData = body instanceof FormData;
  const res = await fetch(url.toString(), {
    method: "POST",
    headers: isFormData ? undefined : { "Content-Type": "application/json" },
    body: isFormData ? body : JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function patchAPI(endpoint: string, params?: Record<string, string>) {
  const url = new URL(`${API_BASE}${endpoint}`);
  url.searchParams.set("tenant_id", TENANT_ID);
  if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));

  const res = await fetch(url.toString(), {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}
