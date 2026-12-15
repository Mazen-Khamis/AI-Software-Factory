// Data access: every answer of the server (or of a public snapshot) comes through here. Nothing here decides anything.

// In a public snapshot (`factory export --public`) the answers are part of the page: nothing is fetched, nothing is live.
export const snapshot = globalThis.FACTORY_EXPORT;

export async function fetchResource(path) {
  if (snapshot) {
    return snapshot[path.split("?")[0]] ?? { outcome: "usage", data: {}, next: null, derived: { source: "export" },
                                              error: { code: "not_in_the_snapshot", text: `this snapshot holds no answer for ${path}` } };
  }
  try {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    return await response.json();
  } catch (problem) {
    return { outcome: "environment", data: {}, next: { command: "factory serve" }, derived: {},
             error: { code: "server_unreachable", text: `the local server did not answer: ${problem.message}` } };
  }
}

export function answered(envelope) {
  return envelope.outcome === "done" || envelope.outcome === "nothing_to_do";
}

// An answer is asked for once and kept until the server says that something moved.
const kept = new Map();

export function get(path) {
  if (!kept.has(path)) kept.set(path, fetchResource(path));
  return kept.get(path);
}

// One answer is asked for again at its next use: the page itself knows that it is old.
export function forget(path) {
  for (const key of [...kept.keys()]) if (key.split("?")[0] === path) kept.delete(key);
}

// What every screen starts from: the overview, the inbox, and each project of the overview with its workflow.
// `query` is the mock's ?case=.
export async function picture(query) {
  const tail = query ? `?${query}` : "";
  // The proposals of the General Manager are the human's own and never part of a public snapshot (RC-017).
  const [overview, inbox, proposals] = await Promise.all([get(`/v0/overview${tail}`), get(`/v0/inbox${tail}`),
                                                          snapshot ? null : get(`/v0/proposals${tail}`)]);
  const ids = answered(overview) ? overview.data.projects.map((entry) => entry.project.id) : [];
  const [projects, workflows] = await Promise.all(["", "/workflow"].map((part) =>
    Promise.all(ids.map((id) => get(`/v0/projects/${id}${part}${tail}`)))));
  const byId = (answers) => Object.fromEntries(ids.map((id, index) => [id, answers[index]]));
  return { overview, inbox, proposals, projects: byId(projects), workflows: byId(workflows) };
}

// Live updates: an event carries no state, it only says "fetch again". The browser reconnects by itself;
// after a lost connection the picture may be old, so it is fetched again when the stream is back.
export function listen(onChange) {
  const stream = new EventSource("/v0/events");
  let lost = false;
  const again = () => {
    kept.clear();
    onChange();
  };
  stream.onmessage = again;
  stream.onerror = () => { lost = true; };
  stream.onopen = () => {
    if (lost) again();
    lost = false;
  };
}
