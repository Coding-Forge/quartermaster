// Test-only settlement observer; selected ONLY for the managed entry's ./api
// import by server.mjs. Every method/result still comes from the real client.
// No production flag, network substitution, policy grant or auth path is added.
import { flushSync } from "react-dom";
import { ManagedClient as ActualManagedClient } from "../../src/managed/api";
import type { RecordReference, RecordSelection } from "../../src/managed/model";
export { loadManagedWebConfig } from "../../src/managed/api";

function processed(recordId: string, outcome: "fulfilled" | "rejected") {
  // The promise observer and the workspace consumer share the same real
  // result promise. Queue behind its consumer continuations, then enter a new
  // browser task and flush pending React updates before acknowledging completion.
  // This is a processing barrier, not a time-based delay.
  queueMicrotask(() => queueMicrotask(() => {
    const channel = new MessageChannel();
    channel.port1.onmessage = () => {
      try {
        flushSync(() => {});
        const audit = window as typeof window & {
          __managedRecordCompletions?: { recordId: string; outcome: string }[];
        };
        audit.__managedRecordCompletions ??= [];
        audit.__managedRecordCompletions.push({ recordId, outcome });
      } finally {
        channel.port1.close();
        channel.port2.close();
      }
    };
    channel.port2.postMessage(null);
  }));
}

export class ManagedClient extends ActualManagedClient {
  override record(selection: RecordSelection, reference: RecordReference) {
    const result = super.record(selection, reference);
    void result.then(
      () => processed(reference.recordId, "fulfilled"),
      () => processed(reference.recordId, "rejected"),
    );
    return result;
  }
}
