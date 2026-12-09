# Quartermaster — Talking Points & Objection Handling

| Likely Objection | Response | Proof Point |
|---|---|---|
| "Is this available in GCC High?" | The demonstrated path runs on Fabric GCC High and Azure Government Foundry/App Service. It uses custom tools, not Fabric Data Agent or Fabric IQ. | [Availability and verified deployment](service-availability.md) |
| "Where does our CUI go when the AI processes it?" | This demonstration contains no CUI and is not approved to receive it. Production data requires a separately approved processing boundary, residency, retention and access design. | [Production backlog](customer-deployment.md#production-backlog-not-mvp-claims) |
| "How is this different from Palantir Foundry?" | Microsoft Foundry is the agent platform used here. Quartermaster is a bounded supply-chain reference MVP, not a claim of feature parity with Palantir Foundry. | [Implemented architecture](architecture/government-agent-replacement.md) |
| "How does this support CMMC / NIST 800-171?" | It demonstrates scoped access, managed identity and traceable evidence; it does not confer certification or establish a customer's control compliance. | [Scope and acceptance boundary](customer-deployment.md#scope-and-acceptance-boundary) |
| "Can we trust the AI's answers?" | Tool results are scope-checked, model facts must match those results, and displayed conclusions are rendered from evidence. Automated tests and live scenarios pass; a broader repeatable quality evaluation and independent security assessment remain outstanding. | [Bounded answer flow](../foundry/agents/README.md#bounded-answer-flow) and [remaining work](customer-deployment.md#remaining-mvp-validation-and-documentation-work) |
