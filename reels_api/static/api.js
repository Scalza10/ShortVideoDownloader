// Every request goes through api(): a 401 anywhere means the session cookie is gone.
export class Unauthorized extends Error {}

export async function api(path, options) {
  const response = await fetch(path, options);
  if (response.status === 401) {
    location.reload();
    throw new Unauthorized();
  }
  return response;
}

// Deletes this phone's login cookie (cookie spec 5.3). A 401 means it is already gone; api() reloads.
export async function logout() {
  const response = await api("/web/logout", { method: "POST" });
  if (!response.ok) throw new Error(`POST /web/logout failed: ${response.status}`);
}

// Marks this phone's login cookie as agreed (pop-up spec 5.2). A 401 means it is already gone; api() reloads.
export async function agreeToCookie() {
  const response = await api("/web/cookie", { method: "POST" });
  if (!response.ok) throw new Error(`POST /web/cookie failed: ${response.status}`);
}

export async function listJobs() {
  const response = await api("/jobs");
  if (!response.ok) throw new Error(`GET /jobs failed: ${response.status}`);
  const body = await response.json();
  return body.jobs || [];
}

// Why links couldn't be grabbed, newest first (failure log spec 4).
export async function listFailures(limit = 100) {
  const response = await api(`/failures?limit=${limit}`);
  if (!response.ok) throw new Error(`GET /failures failed: ${response.status}`);
  const body = await response.json();
  return body.failures || [];
}

// The job, or null when the server does not know the id.
export async function getJob(id) {
  const response = await api(`/jobs/${encodeURIComponent(id)}`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`GET /jobs/${id} failed: ${response.status}`);
  return response.json();
}

// {id, status} when accepted, {error} with the server's error code otherwise.
export async function createJob(text) {
  const response = await api("/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url: text }),
  });
  const body = await response.json().catch(() => ({}));
  if (response.ok) return body;
  return { error: body.error || "processing_failed" };
}

// Deletes a reel for everyone (favorites spec 4). A 404 means it is already gone, which is fine.
// keepalive: the request outlives the page (sent while the page is being left).
export async function deleteJob(id, { keepalive = false } = {}) {
  const response = await api(`/jobs/${encodeURIComponent(id)}`, { method: "DELETE", keepalive });
  if (!response.ok && response.status !== 404) throw new Error(`DELETE /jobs/${id} failed: ${response.status}`);
}

// Lets a held NSFW reel onto the pile (NSFW ask spec 3): the reel, or {error} with the server's error code.
export async function releaseJob(id) {
  const response = await api(`/jobs/${encodeURIComponent(id)}/ok`, { method: "PUT" });
  const body = await response.json().catch(() => ({}));
  if (response.ok) return body;
  return { error: body.error || "processing_failed" };
}

// Stars or un-stars a reel (favorites spec 5): the reel, or {error} with the server's error code.
export async function setFavorite(id, on) {
  const response = await api(`/jobs/${encodeURIComponent(id)}/favorite`, { method: on ? "PUT" : "DELETE" });
  const body = await response.json().catch(() => ({}));
  if (response.ok) return body;
  return { error: body.error || "processing_failed" };
}
