const BASE = '/api';

export async function fetchSessions(limit = 100) {
  const res = await fetch(`${BASE}/sessions?limit=${limit}`);
  if (!res.ok) throw new Error(`Failed to fetch sessions: ${res.status}`);
  return res.json();
}

export async function fetchMessages(username, limit = 50, beforeId = null) {
  let url = `${BASE}/messages/${encodeURIComponent(username)}?limit=${limit}`;
  if (beforeId) url += `&before_id=${beforeId}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch messages: ${res.status}`);
  return res.json();
}

export async function searchMessages(query, username = null, limit = 50) {
  const res = await fetch(`${BASE}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, username, limit }),
  });
  if (!res.ok) throw new Error(`Search failed: ${res.status}`);
  return res.json();
}

export async function chat(message, contextUsername = null, history = []) {
  const res = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, context_username: contextUsername, history }),
  });
  if (!res.ok) throw new Error(`Chat failed: ${res.status}`);
  return res.json();
}

export async function searchContacts(q, limit = 20) {
  const res = await fetch(`${BASE}/contacts/search?q=${encodeURIComponent(q)}&limit=${limit}`);
  if (!res.ok) throw new Error(`Contact search failed: ${res.status}`);
  return res.json();
}

export async function fetchMoments(limit = 50, offset = 0, username = null, startTime = null, endTime = null) {
  let url = `${BASE}/moments?limit=${limit}&offset=${offset}`;
  if (username) url += `&username=${encodeURIComponent(username)}`;
  if (startTime) url += `&start_time=${startTime}`;
  if (endTime) url += `&end_time=${endTime}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch moments: ${res.status}`);
  return res.json();
}

export async function fetchMomentUsers() {
  const res = await fetch(`${BASE}/moments/users`);
  if (!res.ok) throw new Error(`Failed to fetch moment users: ${res.status}`);
  return res.json();
}

export async function fetchMomentsMonths(username = null) {
  let url = `${BASE}/moments/months`;
  if (username) url += `?username=${encodeURIComponent(username)}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch months: ${res.status}`);
  return res.json();
}

export async function fetchMomentsCount(username = null, startTime = null, endTime = null) {
  const params = [];
  if (username) params.push(`username=${encodeURIComponent(username)}`);
  if (startTime) params.push(`start_time=${startTime}`);
  if (endTime) params.push(`end_time=${endTime}`);
  const url = `${BASE}/moments/count${params.length ? '?' + params.join('&') : ''}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch count: ${res.status}`);
  return res.json();
}

export async function fetchMomentsSummary(username = null, startTime = null, endTime = null) {
  let url = `${BASE}/moments/summary`;
  const params = [];
  if (username) params.push(`username=${encodeURIComponent(username)}`);
  if (startTime) params.push(`start_time=${startTime}`);
  if (endTime) params.push(`end_time=${endTime}`);
  if (params.length) url += '?' + params.join('&');
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch summary: ${res.status}`);
  return res.json();
}

export function getExportUrl(username = null, startTime = null, endTime = null, limit = 500) {
  let url = `${BASE}/moments/export?limit=${limit}`;
  if (username) url += `&username=${encodeURIComponent(username)}`;
  if (startTime) url += `&start_time=${startTime}`;
  if (endTime) url += `&end_time=${endTime}`;
  return url;
}

export function proxyImageUrl(originalUrl, width = 0, height = 0, size = 0, localId = '', token = '', key = 0, isVideo = false) {
  if (localId) return `${BASE}/media/${localId}`;
  if (!originalUrl) return '';
  let url = `${BASE}/image-proxy?url=${encodeURIComponent(originalUrl)}`;
  if (token) url += `&token=${encodeURIComponent(token)}`;
  if (key) url += `&key=${key}`;
  if (isVideo) url += `&is_video=true`;
  if (width) url += `&width=${width}`;
  if (height) url += `&height=${height}`;
  if (size) url += `&size=${size}`;
  return url;
}

// ─── Sync ────────────────────────────────────────────

export async function fetchSyncStatus() {
  const res = await fetch(`${BASE}/sync/status`);
  if (!res.ok) throw new Error(`Sync status failed: ${res.status}`);
  return res.json();
}

export async function triggerSync() {
  const res = await fetch(`${BASE}/sync/trigger`, { method: 'POST' });
  if (!res.ok) throw new Error(`Sync trigger failed: ${res.status}`);
  return res.json();
}

export function connectSyncStream(onEvent) {
  const es = new EventSource(`${BASE}/sync/stream`);
  es.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      onEvent(data);
    } catch (err) {
      console.error('SSE parse error:', err);
    }
  };
  es.onerror = () => {
    // Auto-reconnect after 5s
    es.close();
    setTimeout(() => connectSyncStream(onEvent), 5000);
  };
  return es;
}
