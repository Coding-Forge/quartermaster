import { createAuth } from "./auth.js";
import { presentAnswer } from "./answer.js";
import { presentMaterial } from "./material.js";
import { checkExploration, ExplorationCheckError } from "./exploration-check.js";
import { askExploration, ExplorationQuestionError, renderExplorationTable } from "./exploration-questions.js";
import { getExplorationSchema, ExplorationSchemaError, renderExplorationSchema } from "./exploration-schema.js";

const examples = {
  overview: "What can you tell me about our supplies?",
  exposure: "Which programs are exposed if DEMO-SUP-001 slips 60 days? Use the snapshot 2026-12-01.",
  obsolescence: "Which sole-source parts on DEMO-PROG-001 reach end of life within 18 months of 2026-12-01?",
  "supplier-risk": "What drives DEMO-SUP-001's risk as of 2026-12-01?",
};
const element = (id) => document.getElementById(id);
let auth;
let signedIn = false;
let busy = false;
let assisted = false;
let explorationCheckEnabled = false;
let explorationQuestionsEnabled = false;
let clarificationContext = [];

class DisplayError extends Error {}

function exploring() {
  return explorationQuestionsEnabled && element("question-mode").value === "explore";
}

function controls() {
  if (!signedIn || !explorationQuestionsEnabled) element("question-mode").value = "supply";
  const explore = exploring();
  element("signin").hidden = signedIn;
  element("signin").disabled = busy || !auth;
  element("signout").hidden = !signedIn;
  element("signout").disabled = busy;
  element("submit").disabled = busy || !signedIn;
  element("question").disabled = busy;
  element("snapshot").disabled = busy || !assisted || explore;
  element("new-question").disabled = busy;
  element("question-mode-controls").hidden = !explorationQuestionsEnabled || !signedIn;
  element("question-mode").disabled = busy || !signedIn;
  element("question-examples").hidden = explore;
  element("assisted-controls").hidden = !assisted || explore;
  element("question").maxLength = explore ? 1000 : 4000;
  element("question").placeholder = explore
    ? "Which supplier provides each part for Program 001?"
    : "Include the snapshot date and identifiers needed for your question.";
  element("question-intro").textContent = explore
    ? "Ask for recorded fields or counts in the configured validation warehouse."
    : assisted
      ? "Ask a broad supply question or choose an example. If details are missing, Quartermaster will ask a follow-up."
      : "Start with an example or enter a complete, independent question.";
  element("question-help").textContent = explore
    ? "1,000 characters maximum. Ask for recorded fields or counts for one program. Counts can be grouped by one text field; requests can also match one text field to an explicit value."
    : assisted
      ? "4,000 characters maximum. Only clarification replies carry context; completed questions stand alone."
      : "4,000 characters maximum. Each question stands alone.";
  element("submit").textContent = explore ? "Explore warehouse" : "Ask question";
  element("exploration-check").hidden = !explorationCheckEnabled || !signedIn;
  element("run-exploration-check").disabled = busy || !explorationCheckEnabled || !signedIn;
  element("exploration-panel").hidden = !explore || !signedIn;
  element("show-exploration-schema").disabled = busy || !explorationQuestionsEnabled || !signedIn;
  element("exploration-panel").setAttribute("aria-busy", String(busy));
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
  element("clarification").hidden = true;
  for (const id of ["clarification-answer", "clarification-help", "clarification-request"]) element(id).textContent = "";
}

function resetClarification() {
  clarificationContext = [];
}

function clearExplorationSchema() {
  element("exploration-schema").replaceChildren();
  element("exploration-schema").hidden = true;
  element("exploration-schema-status").textContent = "";
  element("exploration-schema-status").hidden = true;
}

function clearExplorationResult() {
  element("exploration-table").replaceChildren();
  element("exploration-source").textContent = "";
  element("exploration-status").textContent = "";
  for (const id of ["exploration-results", "exploration-source", "exploration-status"]) element(id).hidden = true;
}

function readyStatus() {
  if (exploring()) return "Ready. Ask about recorded data or show available data.";
  return assisted ? "Ready. Ask about your supplies or choose an example." : "Ready. Submit a complete synthetic question.";
}

function error(message) {
  element("error").textContent = message;
  element("error").hidden = false;
}

async function clearSession() {
  signedIn = false;
  resetClarification();
  clearExplorationSchema();
  clearExplorationResult();
  element("question-mode").value = "supply";
  await auth.clear().catch(() => {});
}

element("signin").addEventListener("click", async () => {
  busy = true;
  clearResult();
  clearExplorationSchema();
  controls();
  element("status").textContent = "Complete sign-in in the Government Entra window.";
  try {
    await auth.signIn();
    resetClarification();
    signedIn = true;
    element("status").textContent = readyStatus();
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
  clearExplorationSchema();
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

element("run-exploration-check").addEventListener("click", async () => {
  if (busy || !explorationCheckEnabled || !signedIn) return;
  const status = element("exploration-check-status");
  status.hidden = false;
  status.textContent = "Running the signed-in exploration check...";
  busy = true;
  controls();
  try {
    const token = await auth.token().catch(() => null);
    if (!token) throw new ExplorationCheckError("Sign in again before running the exploration check.");
    await checkExploration(token);
    status.textContent = "Passed: Program 001 only. Programs 002 and 003 returned no rows. The base table and unassigned view were rejected.";
  } catch (failure) {
    status.textContent = `Exploration check failed. ${failure instanceof ExplorationCheckError ? failure.message : "The service returned an unexpected response."}`;
  } finally {
    busy = false;
    controls();
  }
});

element("show-exploration-schema").addEventListener("click", async () => {
  if (busy || !explorationQuestionsEnabled || !signedIn) return;
  clearExplorationSchema();
  const status = element("exploration-schema-status");
  status.hidden = false;
  status.textContent = "Checking the views and columns available to your account...";
  busy = true;
  controls();
  try {
    const token = await auth.token().catch(() => null);
    if (!token) throw new ExplorationSchemaError("Sign in again before viewing available data.");
    const views = await getExplorationSchema(token);
    if (views.length) {
      renderExplorationSchema(element("exploration-schema"), views);
      element("exploration-schema").hidden = false;
      status.textContent = "Available views and columns in the configured exploration database. Refresh this list after access changes. Ask for listed fields or counts for one explicit program. Counts can be grouped by one listed text field; requests can also match one listed text field to an explicit value.";
    } else {
      status.textContent = "No supported views are currently available to your account in the configured exploration database.";
    }
  } catch (failure) {
    status.textContent = failure instanceof ExplorationSchemaError
      ? failure.message : "Available data could not be loaded. Try again later.";
  } finally {
    busy = false;
    controls();
  }
});

async function submitExploration() {
  if (busy || !explorationQuestionsEnabled || !signedIn) return;
  clearExplorationSchema();
  clearExplorationResult();
  const question = element("question").value.trim();
  if (!question || question.length > 1000) {
    error("Enter an exploration question of 1 to 1,000 characters.");
    return;
  }
  const status = element("exploration-status");
  const results = element("exploration-results");
  const table = element("exploration-table");
  const source = element("exploration-source");
  status.hidden = false;
  status.textContent = "Checking the validation warehouse...";
  busy = true;
  controls();
  try {
    const token = await auth.token().catch(() => null);
    if (!token) throw new ExplorationQuestionError("Sign in again before exploring.");
    const result = await askExploration(token, question);
    status.textContent = result.answer;
    if (result.evidence) {
      if (result.evidence.rows.length) {
        renderExplorationTable(table, result.evidence);
        results.hidden = false;
      }
      source.textContent = `Source: ${result.evidence.view}.${result.evidence.truncated ? " Results were truncated." : ""}`;
      source.hidden = false;
    }
  } catch (failure) {
    status.textContent = failure instanceof ExplorationQuestionError
      ? failure.message : "The exploration request could not complete. Try again later.";
  } finally {
    busy = false;
    controls();
  }
}

element("question-mode").addEventListener("change", () => {
  if (busy) return;
  resetClarification();
  clearResult();
  clearExplorationSchema();
  clearExplorationResult();
  controls();
  element("status").textContent = signedIn ? readyStatus() : "Sign in with your approved Government Entra account.";
});

for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    if (busy) return;
    clearResult();
    resetClarification();
    element("question").value = assisted
      ? examples[button.dataset.example].replaceAll("2026-12-01", element("snapshot").value)
      : examples[button.dataset.example];
    element("question").focus();
  });
}

element("new-question").addEventListener("click", () => {
  if (busy) return;
  resetClarification();
  clearResult();
  element("question").value = "";
  element("status").textContent = signedIn ? readyStatus() : "Sign in with your approved Government Entra account.";
  element("question").focus();
});

element("snapshot").addEventListener("change", () => {
  if (clarificationContext.length) element("question").value = "";
  resetClarification();
  clearResult();
  element("status").textContent = signedIn ? readyStatus() : "Sign in with your approved Government Entra account.";
});

element("question-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy || !signedIn) return;
  clearResult();
  if (exploring()) {
    await submitExploration();
    return;
  }
  const question = element("question").value.trim();
  if (!question || question.length > 4000) {
    clearResult();
    error("Enter a question of 1 to 4,000 characters.");
    return;
  }
  if (assisted && !element("snapshot").checkValidity()) {
    error("Select a valid snapshot date.");
    return;
  }
  const context = [...clarificationContext];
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
      body: JSON.stringify({
        question,
        ...(assisted ? { snapshot_date: element("snapshot").value, clarification_context: context } : {}),
      }),
      credentials: auth.requestOptions?.credentials || "omit",
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(180000),
    });
    if (!response.ok) {
      const messages = {
        401: "Your session was rejected. Sign in again.",
        403: "Your account cannot access the requested program or its Fabric data.",
        422: "The question was rejected. Use a complete question of at most 4,000 characters.",
        429: "The pilot is busy. Wait before submitting again.",
        502: "The service could not verify an answer. No unverified data was returned.",
        503: "The evidence service is unavailable. Try again later.",
      };
      if (response.status === 401) await clearSession();
      let correlation = "";
      if ([502, 503].includes(response.status)) {
        const body = await response.json().catch(() => ({}));
        const match = typeof body.detail === "string"
          && body.detail.match(/Request ID: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i);
        if (match) correlation = ` Request ID: ${match[1]}`;
      }
      throw new DisplayError((messages[response.status] || "The request failed. Try again later.") + correlation);
    }
    const result = await response.json();
    if (typeof result.answer !== "string" || !result.answer.trim()
        || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(result.request_id)) {
      throw new DisplayError("The service returned an unexpected response.");
    }
    if (["clarification", "unsupported"].includes(result.status)) {
      if (result.tool_result !== null) throw new DisplayError("The service returned an unexpected response.");
      const continuing = assisted && result.status === "clarification";
      if (continuing && context.length >= 6) {
        resetClarification();
        throw new DisplayError("Please start a new question with the details collected so far; the clarification limit was reached.");
      }
      clarificationContext = continuing
        ? [...context, { role: "user", content: question }, { role: "assistant", content: result.answer }] : [];
      element("clarification-title").textContent = result.status === "clarification" ? "A little more detail" : "Supported questions";
      element("clarification-answer").textContent = result.answer;
      element("clarification-help").textContent = continuing
        ? "Your next reply continues this question. Use Start a new question to change topics."
        : "Submit a new question using the supported capabilities.";
      element("clarification-request").textContent = `Request ID: ${result.request_id}`;
      element("clarification").hidden = false;
      element("question").value = "";
      element("status").textContent = continuing ? "Waiting for your clarification." : "Question guidance ready.";
      if (assisted && /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(result.snapshot_date)) element("snapshot").value = result.snapshot_date;
      element("question").focus();
      return;
    }
    if (!result.tool_result || typeof result.tool_result !== "object"
        || (result.status !== undefined && result.status !== "answered")) {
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
    resetClarification();
    if (assisted && /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(result.snapshot_date)) element("snapshot").value = result.snapshot_date;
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
    assisted = config.assisted_questions === true;
    explorationCheckEnabled = config.exploration_check === true;
    explorationQuestionsEnabled = config.exploration_questions === true;
    if (assisted) {
      if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(config.default_snapshot)) throw new Error("Invalid snapshot configuration.");
      element("overview-example").hidden = false;
      element("snapshot").value = config.default_snapshot;
      element("scope-notice").textContent = "Synthetic demonstration only. No CUI or real supplier data. Program access remains server-controlled. The selected snapshot is not live data. No delivery forecasts or composite risk scores. Clarification context stays in this tab and is sent only to interpret follow-up replies.";
    }
    auth = await createAuth(config);
    signedIn = auth.signedIn === true;
    element("status").textContent = signedIn
      ? readyStatus()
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
