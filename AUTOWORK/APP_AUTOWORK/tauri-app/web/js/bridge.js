export const invoke = (action, payload = {}) => window.__TAURI__?.core?.invoke(action, payload)
  ?? Promise.reject(new Error("Abra o AUTOWORK desktop para conectar ao núcleo local."));
export const api = (action, payload = {}) => invoke("desktop_request", {action, payload});
export const listen = (name, callback) => window.__TAURI__?.event?.listen(name, callback) ?? Promise.resolve(() => {});

export async function subscribe(onBatch, onConnection, onMinimized) {
  const releases = [];
  releases.push(await listen("core://connection", event => onConnection(event.payload)));
  releases.push(await listen("desktop://minimized", event => onMinimized(event.payload)));
  if (window.__TAURI__?.core?.Channel) {
    const onEvent = new window.__TAURI__.core.Channel();
    onEvent.onmessage = onBatch;
    await invoke("subscribe_core", {onEvent});
  }
  return () => releases.forEach(release => release());
}
