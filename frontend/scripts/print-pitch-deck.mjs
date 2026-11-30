import { writeFile } from "node:fs/promises";

const [url, target] = process.argv.slice(2);
if (!url || !target) throw new Error("Pass the local HTML URL and PDF output path.");
const tabs = await fetch("http://127.0.0.1:9223/json").then((response) => response.json());
const tab = tabs.find((item) => item.type === "page");
if (!tab?.webSocketDebuggerUrl) throw new Error("No Chrome DevTools page is available.");
const socket = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  socket.addEventListener("open", resolve, { once: true });
  socket.addEventListener("error", reject, { once: true });
});
let sequence = 0;
const pending = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
});
function call(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    pending.set(id, (message) => message.error ? reject(new Error(message.error.message)) : resolve(message.result));
    socket.send(JSON.stringify({ id, method, params }));
  });
}
await call("Page.enable");
await call("Page.navigate", { url });
await new Promise((resolve) => setTimeout(resolve, 1200));
const result = await call("Page.printToPDF", { printBackground: true, preferCSSPageSize: true, displayHeaderFooter: false });
socket.close();
await writeFile(target, Buffer.from(result.data, "base64"), { flag: "wx" });
console.log(`Wrote ${target}`);
