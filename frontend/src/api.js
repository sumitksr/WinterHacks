const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function call(path, body) {
  const res = await fetch(API + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok && res.status !== 422) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

export const extractGuests = (payload) => call("/extract", payload);
export const parseRules = (text, guests) => call("/rules", { text, guests });
export const solvePlan = (guests, tables, rules, previous) =>
  call("/solve", { guests, tables, rules, previous });
// Saves the plan and its public guest finder. Pass back { id, finder_id } to update both in place.
export const savePlan = (plan, title, ids = {}) => call("/plans", { plan, title, ...ids });
export const loadPlan = (id) => call(`/plans/${id}`);
export const finderInfo = (finderId) => call(`/find/${encodeURIComponent(finderId)}`);
export const findGuest = (finderId, q) =>
  call(`/find/${encodeURIComponent(finderId)}?q=${encodeURIComponent(q)}`);

export function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",")[1]);
    r.onerror = reject;
    r.readAsDataURL(file);
  });
}
