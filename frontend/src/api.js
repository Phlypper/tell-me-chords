const API_BASE = "http://127.0.0.1:8000";

export async function normalizeChord(name) {
  const params = new URLSearchParams();
  params.set("name", name);

  const res = await fetch(`${API_BASE}/normalize?${params.toString()}`);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Normalize error ${res.status}: ${text}`);
  }
  return res.json();
}

export async function fetchChord(name, opts = {}) {
  const params = new URLSearchParams();
  params.set("name", name);

  if (opts.max_results != null) params.set("max_results", String(opts.max_results));
  if (opts.max_fret != null) params.set("max_fret", String(opts.max_fret));
  if (opts.max_span != null) params.set("max_span", String(opts.max_span));
  if (opts.max_mutes != null) params.set("max_mutes", String(opts.max_mutes));
  if (opts.min_sounding != null) params.set("min_sounding", String(opts.min_sounding));
  if (opts.min_start_fret != null) params.set("min_start_fret", String(opts.min_start_fret));
  if (opts.max_start_fret != null) params.set("max_start_fret", String(opts.max_start_fret));

  if (opts.strict != null) params.set("strict", opts.strict ? "true" : "false");
  if (opts.jazz_mode != null) params.set("jazz_mode", opts.jazz_mode ? "true" : "false");
  if (opts.allow_root_omit != null) params.set("allow_root_omit", opts.allow_root_omit ? "true" : "false");

  // Optional override; backend defaults to true
  if (opts.require_dom_3rd_7th != null) {
    params.set("require_dom_3rd_7th", opts.require_dom_3rd_7th ? "true" : "false");
  }

  const res = await fetch(`${API_BASE}/chords?${params.toString()}`);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Backend error ${res.status}: ${text}`);
  }
  return res.json();
}