export function connectEvents(onEvent, onReconnect) {
  if (!("EventSource" in window)) return;
  const source = new EventSource("/api/events");
  for (const name of ["post.created", "post.updated", "post.deleted", "comment.created", "post.changed"]) {
    source.addEventListener(name, event => {
      try { onEvent(name, JSON.parse(event.data)); } catch {}
    });
  }
  source.addEventListener("open", onReconnect);
  window.addEventListener("pagehide", event => {
    if (!event.persisted) source.close();
  });
}
