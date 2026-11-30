import { mkdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const outputDirectory = resolve(process.env.ORBIT_SCREENSHOT_DIR ?? "../../screenshots");
await mkdir(outputDirectory, { recursive: true });
const tabs = await fetch("http://127.0.0.1:9223/json").then((response) => response.json());
const tab = tabs.find((item) => item.type === "page");
if (!tab?.webSocketDebuggerUrl) throw new Error("No Chrome DevTools page is available on port 9223.");
const socket = new WebSocket(tab.webSocketDebuggerUrl);
let sequence = 0;
const pending = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
});
await new Promise((resolveOpen, reject) => {
  socket.addEventListener("open", resolveOpen, { once: true });
  socket.addEventListener("error", reject, { once: true });
});
function call(method, params = {}) {
  return new Promise((resolveCall, reject) => {
    const id = ++sequence;
    pending.set(id, resolveCall);
    socket.send(JSON.stringify({ id, method, params }));
    setTimeout(() => {
      if (pending.has(id)) {
        pending.delete(id);
        reject(new Error(`Chrome DevTools timed out: ${method}`));
      }
    }, 10000);
  });
}
async function evaluate(expression) {
  const response = await call("Runtime.evaluate", { expression, returnByValue: true });
  if (response.error || response.result.exceptionDetails) {
    throw new Error(response.error?.message ?? response.result.exceptionDetails.text);
  }
  return response.result.result.value;
}
await call("Page.enable");
await call("Runtime.enable");
await call("Page.reload", { ignoreCache: true });
await new Promise((resolvePause) => setTimeout(resolvePause, 900));
const results = [];
const widths = [390, 768, 1036, 1440];
const pages = ["Home", "Transactions", "Payments", "Business Assistant", "Inventory", "Entities", "Settings", "History"];
for (const page of pages) {
  const selected = await evaluate(`(()=>{const button=[...document.querySelectorAll('.main-nav button')].find(item=>item.innerText.trim()===${JSON.stringify(page)});if(!button)return false;button.click();return true})()`);
  if (!selected) throw new Error(`Could not open page: ${page}`);
  await new Promise((resolvePause) => setTimeout(resolvePause, 150));
  for (const width of widths) {
    const height = width === 390 ? 844 : 1000;
    await call("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: width < 768 });
    await new Promise((resolvePause) => setTimeout(resolvePause, 90));
    const metrics = await evaluate("({innerWidth,clientWidth:document.documentElement.clientWidth,documentWidth:document.documentElement.scrollWidth,bodyWidth:document.body.scrollWidth,overflowElements:[...document.querySelectorAll('body *')].map(el=>{const r=el.getBoundingClientRect();return {tag:el.tagName,className:typeof el.className==='string'?el.className:'',left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width)}}).filter(r=>r.right>document.documentElement.clientWidth+1||r.left< -1).slice(0,5)})");
    let screenshot;
    if (page === "Home") {
      const shot = await call("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
      screenshot = resolve(outputDirectory, `orbit-responsive-${width}.png`);
      await writeFile(screenshot, Buffer.from(shot.result.data, "base64"));
    }
    results.push({ page, width, ...metrics, horizontalOverflow: metrics.documentWidth > metrics.clientWidth,
      ...(screenshot ? { screenshot } : {}) });
  }
}
console.log(JSON.stringify(results, null, 2));
socket.close();
