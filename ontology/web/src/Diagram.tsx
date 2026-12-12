import { useMemo } from "react";
import { Background, Controls, MarkerType, Position, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { Catalog } from "./api";

export type Selection = { kind: "entity" | "relationship"; id: string };

export function Diagram({ catalog, select }: { catalog: Catalog; select: (value: Selection) => void }) {
  const nodes = useMemo(() => catalog.entity_types.map((entity, index) => ({
    id: entity.id,
    position: { x: index % 2 * 340, y: Math.floor(index / 2) * 200 },
    sourcePosition: Position.Right,
    targetPosition: Position.Left,
    ariaLabel: `Entity type: ${entity.name}`,
    data: { label: <><strong>{entity.name}</strong><span>{entity.properties.length} properties</span></> },
  })), [catalog]);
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
  return <section className="diagram" aria-label="Read-only ontology diagram">
    <div className="panel-title"><h2>Relationship map</h2><span className="badge">Read only</span></div>
    <p className="hint">Select a type or relationship to inspect its definition. Pan and zoom to explore.</p>
    <div className="canvas">
      <ReactFlow nodes={nodes} edges={edges} fitView minZoom={0.25} maxZoom={1.5}
        nodesDraggable={false} nodesConnectable={false} edgesReconnectable={false}
        deleteKeyCode={null}
        onNodeClick={(_, node) => select({ kind: "entity", id: node.id })}
        onEdgeClick={(_, edge) => select({ kind: "relationship", id: edge.id })}>
        <Background gap={24} color="#cbd5df" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
    <p className="diagram-note">Definitions and mappings only. No business records or live Fabric queries.</p>
  </section>;
}
