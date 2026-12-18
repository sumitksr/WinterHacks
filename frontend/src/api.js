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
export const savePlan = (plan) => call("/plans", { plan });
export const loadPlan = (id) => call(`/plans/${id}`);

export function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",")[1]);
    r.onerror = reject;
    r.readAsDataURL(file);
  });
}
