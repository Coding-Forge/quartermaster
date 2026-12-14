import { createRoot } from "react-dom/client";
import App from "./App";
import I5Workspace from "./I5Workspace";
import { isI5Scenario } from "./i5Fixtures";
import "./style.css";

const query = new URLSearchParams(window.location.search);
const workspaces = query.getAll("workspace");
const workspace = workspaces[0] ?? "";
const scenarios = query.getAll("scenario");
const scenario = scenarios[0] ?? "baseline";
const root = createRoot(document.getElementById("root")!);
if (workspaces.length > 1 || workspace !== "" && workspace !== "offline-i5") {
  root.render(<main><h1>Unsupported workspace mode</h1><p>Unsupported workspace mode. No workspace was opened.</p></main>);
} else if (workspace !== "offline-i5") {
  root.render(<App />);
} else if (scenarios.length > 1 || !isI5Scenario(scenario)) {
  root.render(<main className="i5-workspace"><h1>Offline I5 inspection</h1>
    <p className="i5-warning">Offline synthetic fixture — not authenticated / no live connection</p>
    <p>Unsupported offline fixture scenario. No inspection session was started.</p></main>);
} else {
  root.render(<I5Workspace scenario={scenario} />);
}
