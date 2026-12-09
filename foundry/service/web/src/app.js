import { createAuth } from "./auth.js";
import { presentAnswer } from "./answer.js";
import { presentMaterial } from "./material.js";

const examples = {
  exposure: "Which programs are exposed if DEMO-SUP-001 slips 60 days? Use the snapshot 2026-12-01.",
  obsolescence: "Which sole-source parts on DEMO-PROG-001 reach end of life within 18 months of 2026-12-01?",
  "supplier-risk": "What drives DEMO-SUP-001's risk as of 2026-12-01?",
};
const element = (id) => document.getElementById(id);
let auth;
let signedIn = false;
let busy = false;

class DisplayError extends Error {}

function controls() {
  element("signin").hidden = signedIn;
  element("signin").disabled = busy || !auth;
  element("signout").hidden = !signedIn;
  element("signout").disabled = busy;
  element("submit").disabled = busy || !signedIn;
  element("question").disabled = busy;
  element("identity").textContent = signedIn ? "Signed in with Government Entra" : "Signed out";
  element("question-form").setAttribute("aria-busy", String(busy));
}

function clearResult() {
  element("result").hidden = true;
  for (const id of ["answer", "answer-context", "answer-limitations", "technical-answer", "request-id", "evidence", "material-summary", "material-limitations"]) element(id).textContent = "";
  element("answer-facts").replaceChildren();
  element("material-cards").replaceChildren();
  element("material-missing").replaceChildren();
  element("material-readiness").hidden = true;
  element("material-notice").hidden = true;
  for (const details of element("result").querySelectorAll("details")) details.open = false;
  element("error").hidden = true;
  element("error").textContent = "";
}

function error(message) {
  element("error").textContent = message;
  element("error").hidden = false;
}

async function clearSession() {
  signedIn = false;
  await auth.clear().catch(() => {});
}

element("signin").addEventListener("click", async () => {
  busy = true;
  clearResult();
  controls();
  element("status").textContent = "Complete sign-in in the Government Entra window.";
  try {
    await auth.signIn();
    signedIn = true;
    element("status").textContent = "Ready. Submit a complete synthetic question.";
  } catch {
    await clearSession();
    element("status").textContent = "Signed out.";
    error(auth.signInError || "Sign-in was not completed. Allow popups and check the approved SPA redirect and delegated API permission.");
  } finally {
    busy = false;
    controls();
  }
});

element("signout").addEventListener("click", async () => {
  busy = true;
  clearResult();
  element("question").value = "";
  controls();
  try {
    await auth.clear();
    signedIn = false;
    window.location.reload();
  } catch {
    error("The session could not be cleared. Retry or stop the local application process.");
  } finally {
    busy = false;
    controls();
  }
});

for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    if (busy) return;
    clearResult();
    element("question").value = examples[button.dataset.example];
    element("question").focus();
  });
}

element("question-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy || !signedIn) return;
  const question = element("question").value.trim();
  if (!question || question.length > 4000) {
    clearResult();
    error("Enter a question of 1 to 4,000 characters.");
    return;
  }
  busy = true;
  clearResult();
  controls();
  element("status").textContent = "Checking authorized evidence. This may take a few minutes...";
  try {
    let token;
    try {
      token = await auth.token();
    } catch {
      await clearSession();
      throw new DisplayError("Your session needs sign-in. Sign in again, then resubmit the question.");
    }
    const response = await fetch("/ask", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...auth.requestOptions?.headers,
      },
      body: JSON.stringify({ question }),
      credentials: auth.requestOptions?.credentials || "omit",
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(180000),
    });
    if (!response.ok) {
      const messages = {
        401: "Your session was rejected. Sign in again.",
        403: "No program access is configured for this caller.",
        422: "The question was rejected. Use a complete question of at most 4,000 characters.",
        429: "The pilot is busy. Wait before submitting again.",
        503: "The evidence service is unavailable. Try again later.",
      };
      if (response.status === 401) await clearSession();
      let correlation = "";
      if (response.status === 503) {
        const body = await response.json().catch(() => ({}));
        const match = typeof body.detail === "string"
          && body.detail.match(/Request ID: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i);
        if (match) correlation = ` Request ID: ${match[1]}`;
      }
      throw new DisplayError((messages[response.status] || "The request failed. Try again later.") + correlation);
    }
    const result = await response.json();
    if (typeof result.answer !== "string" || !result.tool_result
        || typeof result.tool_result !== "object"
        || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(result.request_id)) {
      throw new DisplayError("The service returned an unexpected response.");
    }
    const presentation = presentAnswer(result);
    const material = presentMaterial(result);
    element("answer").textContent = presentation.conclusion;
    element("answer-facts").replaceChildren(...presentation.facts.map((fact) => {
      const item = document.createElement("li");
      item.textContent = fact;
      return item;
    }));
    element("answer-support").hidden = presentation.facts.length === 0;
    element("answer-context").textContent = presentation.context;
    element("answer-limitations").textContent = material
      ? "The supplier delay remains hypothetical. The material-readiness assessment below uses allocated inventory and supply, but does not calculate a program delivery slip."
      : presentation.limitation;
    element("answer-caveat").hidden = !presentation.limitation;
    element("technical-answer").textContent = result.answer;
    element("technical-summary").hidden = presentation.conclusion === result.answer;
    element("material-notice").hidden = Boolean(material) || !Array.isArray(result.tool_result.programs);
    if (material) {
      element("material-summary").textContent = material.summary;
      element("material-limitations").textContent = material.limitation;
      element("material-cards").replaceChildren(...material.cards.map((card) => {
        const article = document.createElement("article");
        article.className = "material-card";
        const title = document.createElement("h4");
        title.textContent = card.title;
        const facts = document.createElement("ul");
        facts.replaceChildren(...card.facts.map((fact) => {
          const item = document.createElement("li");
          item.textContent = fact;
          return item;
        }));
        article.append(title, facts);
        return article;
      }));
      element("material-missing").replaceChildren(...material.missing.map((fact) => {
        const item = document.createElement("li");
        item.textContent = fact;
        return item;
      }));
      element("material-readiness").hidden = false;
    }
    const evidence = material
      ? { dependency_exposure: result.tool_result, material_readiness: result.material_readiness }
      : result.tool_result;
    element("evidence").textContent = JSON.stringify(evidence, null, 2);
    element("request-id").textContent = `Request ID: ${result.request_id}`;
    element("result").hidden = false;
    element("status").textContent = "Answer ready. A new question will not use this question as context.";
  } catch (failure) {
    element("status").textContent = "No answer returned.";
    error(failure instanceof TypeError || failure.name === "TimeoutError"
      ? "The request could not complete. Check connectivity before submitting again; it may still be running on the server."
      : failure instanceof DisplayError ? failure.message : "The service returned an unexpected response.");
  } finally {
    busy = false;
    controls();
  }
});

async function initialize() {
  try {
    const response = await fetch("/web-config", { cache: "no-store", credentials: "omit", redirect: "error" });
    if (!response.ok) throw new Error("Configuration unavailable.");
    const config = await response.json();
    if (!config.enabled) {
      element("status").textContent = "Browser sign-in is not configured. An operator must approve a browser client and SPA redirect before live use.";
      return;
    }
    auth = await createAuth(config);
    signedIn = auth.signedIn === true;
    element("status").textContent = signedIn
      ? "Ready. Submit a complete synthetic question."
      : "Sign in with your approved Government Entra account.";
    if (config.mode === "local-pilot") {
      element("connection-mode").textContent = "Local application connected to the existing hosted API. Government sign-in opens in a separate browser window; Entra tokens stay in the local Python process.";
    }
  } catch {
    error("Browser sign-in could not initialize. Check configuration and reload.");
    element("status").textContent = "Sign-in unavailable.";
  } finally {
    controls();
  }
}

initialize();
