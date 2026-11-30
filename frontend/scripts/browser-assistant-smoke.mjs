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
await new Promise((resolve, reject) => {
  socket.addEventListener("open", resolve, { once: true });
  socket.addEventListener("error", reject, { once: true });
});
function call(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    pending.set(id, resolve);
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
const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
await call("Page.enable");
await call("Runtime.enable");
await call("Page.reload", { ignoreCache: true });
await pause(900);
const opened = await evaluate(`(()=>{const button=[...document.querySelectorAll('.main-nav button')].find(item=>item.innerText.trim()==="Business Assistant");if(!button)return false;button.click();return true})()`);
if (!opened) throw new Error("Business Assistant navigation button is missing.");
await pause(150);
const submitted = await evaluate(`(()=>{const input=document.querySelector('#business-question');if(!input)return false;const setter=Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input),'value').set;setter.call(input,'How much did I spend today?');input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));const button=[...document.querySelectorAll('button')].find(item=>item.innerText.trim()==='Ask ORBIT');if(!button)return false;button.click();return true})()`);
if (!submitted) throw new Error("Could not submit a Business Assistant question.");
await pause(900);
const result = await evaluate("document.body.innerText.slice(-1600)");
if (!result.includes("350.00") || !result.includes("EXPENSE") || !result.includes("1 saved records")) {
  throw new Error(`Expected persisted expense total and source evidence. Page text: ${result}`);
}
console.log(JSON.stringify({
  browserQuery: "How much did I spend today?",
  persistedAmountShown: "350.00",
  supportingRecordShown: "One persisted EXPENSE record in the requested date range",
  result: "PASS",
}, null, 2));
socket.close();
