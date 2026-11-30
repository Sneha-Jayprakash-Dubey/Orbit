// Dependency-free CDP smoke test for an isolated ORBIT Compose instance.
// Start Chrome with a dedicated profile and --remote-debugging-port=9223 first.
const baseUrl = process.env.ORBIT_SMOKE_URL ?? "http://localhost:18080";
const email = process.env.ORBIT_SMOKE_EMAIL;
const password = process.env.ORBIT_SMOKE_PASSWORD;
if (!email || !password) throw new Error("Set ORBIT_SMOKE_EMAIL and ORBIT_SMOKE_PASSWORD to fictional test credentials.");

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
  const response = await call("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (response.error || response.result.exceptionDetails) {
    throw new Error(response.error?.message ?? response.result.exceptionDetails.text);
  }
  return response.result.result.value;
}
const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
await call("Page.enable");
await call("Runtime.enable");
await call("Page.navigate", { url: baseUrl });
await pause(900);

const registration = await evaluate(`(() => {
  const form = document.querySelector(".auth-card form");
  if (!form) return "no-registration-form";
  const inputs = [...form.querySelectorAll("input")];
  if (inputs.length < 4) return "registration-fields-missing";
  const values = [${JSON.stringify(email)}, ${JSON.stringify(password)}, "ORBIT Isolated Browser Smoke", "Retail"];
  for (let i = 0; i < 4; i++) {
    const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(inputs[i]), "value").set;
    setter.call(inputs[i], values[i]);
    inputs[i].dispatchEvent(new Event("input", { bubbles: true }));
    inputs[i].dispatchEvent(new Event("change", { bubbles: true }));
  }
  form.requestSubmit();
  return "submitted";
})()`);
if (registration !== "submitted") throw new Error(`Registration did not start: ${registration}`);
await pause(1200);

const commandSubmitted = await evaluate(`(() => {
  const input = document.querySelector("#transcript");
  const button = document.querySelector("[data-testid=voice-review-command]");
  if (!input || !button) return false;
  const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value").set;
  setter.call(input, "expense Rs 350 for electricity on 2026-11-30");
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.dispatchEvent(new Event("change", { bubbles: true }));
  button.click();
  return true;
})()`);
if (!commandSubmitted) throw new Error("Could not enter the typed expense command in the composer.");
await pause(1000);
const review = await evaluate("document.body.innerText.slice(-2200)");
if (!review.includes("350") || !review.toLowerCase().includes("electricity")) {
  throw new Error(`Expected expense fields were not shown in review. Page text: ${review}`);
}

const confirmed = await evaluate(`(() => {
  const button = [...document.querySelectorAll("button")].find((item) => item.innerText.trim() === "Confirm and save record");
  if (!button || button.disabled) return false;
  button.click();
  return true;
})()`);
if (!confirmed) throw new Error("The reviewed draft did not expose an enabled confirmation control.");
await pause(1200);
const finalText = await evaluate("document.body.innerText.slice(-2600)");
if (!finalText.toLowerCase().includes("electricity")) {
  throw new Error(`The confirmed expense was not visible after commit. Page text: ${finalText}`);
}
console.log(JSON.stringify({
  mode: "typed-entry browser smoke; microphone not tested",
  registration: "passed",
  reviewIncludedCommand: true,
  confirmationSubmitted: true,
  persistedRecordVisible: true,
  tail: finalText.slice(-700),
}, null, 2));
socket.close();
