import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Background, Controls, MarkerType, Position, ReactFlow, useNodesState } from "@xyflow/react";
import type { Viewport } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { Catalog } from "./api";

export type Selection = { kind: "entity" | "relationship"; id: string };

export function Diagram({ catalog, select }: { catalog: Catalog; select: (value: Selection) => void }) {
  const [expanded, setExpanded] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const viewport = useRef<Viewport | undefined>(undefined);
  const initialNodes = useMemo(() => catalog.entity_types.map((entity, index) => ({
    id: entity.id,
    position: { x: index % 2 * 340, y: Math.floor(index / 2) * 200 },
    sourcePosition: Position.Right,
    targetPosition: Position.Left,
    ariaLabel: `Entity type: ${entity.name}`,
    data: { label: <><strong>{entity.name}</strong><span>{entity.properties.length} properties</span></> },
  })), [catalog]);
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  useEffect(() => { setNodes(initialNodes); }, [initialNodes, setNodes]);
  useEffect(() => {
    if (!expanded) return;
    const element = dialog.current!;
    const previousOverflow = document.body.style.overflow;
    element.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      element.close();
      document.body.style.overflow = previousOverflow;
    };
  }, [expanded]);
  const edges = useMemo(() => catalog.relationship_types.map(relationship => ({
    id: relationship.id,
    source: relationship.source.entity_type_id,
    target: relationship.target.entity_type_id,
    label: relationship.name,
    ariaLabel: `Relationship: ${relationship.name}`,
    markerEnd: { type: MarkerType.ArrowClosed, color: "#42637b" },
    style: { stroke: "#42637b", strokeWidth: 2 },
    interactionWidth: 30,
  })), [catalog]);
  const content = <div className="diagram-body">
    <p className="hint">Drag boxes to arrange the view. Pan, zoom or use Fit view to explore. Connections and definitions are protected.</p>
    <div className="canvas">
      <ReactFlow nodes={nodes} edges={edges} onNodesChange={onNodesChange} forceColorMode="light"
        fitView={!viewport.current} defaultViewport={viewport.current} minZoom={0.25} maxZoom={1.5}
        onMoveEnd={(_, value) => { viewport.current = value; }}
        nodesDraggable nodesConnectable={false} edgesReconnectable={false}
        deleteKeyCode={null}
        onNodeClick={(_, node) => select({ kind: "entity", id: node.id })}
        onEdgeClick={(_, edge) => select({ kind: "relationship", id: edge.id })}>
        <Background gap={24} color="#cbd5df" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
    <p className="diagram-note">Layout changes are temporary and never saved to the catalog. No business records or live Fabric queries.</p>
  </div>;
  return <section className="diagram" aria-label="Read-only ontology diagram">
    <div className="panel-title"><h2>Relationship map</h2><span className="badge">Definitions protected</span>
      <button className="secondary" aria-haspopup="dialog" onClick={() => setExpanded(true)}>Expand map</button>
    </div>
    {!expanded && content}
    <dialog ref={dialog} className="graph-dialog" aria-labelledby={titleId}
      onCancel={event => { event.preventDefault(); setExpanded(false); }}>
      <div className="panel-title"><h2 id={titleId}>Relationship map</h2>
        <button className="secondary" onClick={() => setExpanded(false)}>Collapse map</button>
      </div>
      {expanded && content}
    </dialog>
  </section>;
}
