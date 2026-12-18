import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { WebConfig } from "../pilot/api";
import { ManagedClient, loadManagedWebConfig } from "./api";
import { ManagedWorkspace } from "./ManagedWorkspace";
import "../style.css";
import "./managed.css";

const createService = (token: () => Promise<string>) => new ManagedClient(token);

function ManagedEntry() {
  const [config, setConfig] = useState<WebConfig | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    void loadManagedWebConfig().then(
      value => { if (active) setConfig(value); },
      () => { if (active) setError(true); },
    );
    return () => { active = false; };
  }, []);
  if (config) return <ManagedWorkspace config={config} createService={createService} />;
  return <main className="managed-workspace"><h1>Managed ontology</h1>
    {error ? <p role="alert">Managed sign-in configuration or contract unavailable. No alternate backend was selected. Contact the operator.</p>
      : <p role="status">Verifying the same-origin managed contract and Government sign-in configuration…</p>}
  </main>;
}

createRoot(document.getElementById("root")!).render(<ManagedEntry />);
