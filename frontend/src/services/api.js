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

export async function fetchMoments(limit = 50) {
  const res = await fetch(`${BASE}/moments?limit=${limit}`);
  if (!res.ok) throw new Error(`Failed to fetch moments: ${res.status}`);
  return res.json();
}
