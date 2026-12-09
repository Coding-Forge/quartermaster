# Quartermaster — Demo Script

> Synthetic data only. No CUI.

| Step | Duration | What to Show | Key Message | Presenter Notes |
|---|---|---|---|---|
| 1 | 2 min | Synthetic scope and architecture | Evidence, not an operational forecast | State fixed snapshot 2026-12-01 and synthetic-only boundary |
| 2 | 2 min | Hosted Government browser sign-in | Server controls user/program access | Use the approved account and network; do not share credentials |
| 3 | 4 min | Supplier delay and material cards | Allocated supply makes the answer actionable | 20 stock + 60 PO; 60-day scenario gives 30 days beyond buffer, not a program slip |
| 4 | 3 min | Sole-source EOL example | Known dates and unknowns stay explicit | 18 months returns Part 001, EOL 2027-06-01 |
| 5 | 3 min | Supplier indicators and source evidence | Traceable counts, not a predictive score | 1/1 sole-source, 0/1 EOL, 0/1 overdue open POs |
| 6 | 2 min | Authorization limits and customer foundation | Reusable MVP, not production certification | Show deployment/runbook and explicitly name production gaps |

## Pre-Demo Checklist

Repeat these operational checks before each presentation; they are not open
implementation tasks:

- Fabric capacity running
- Expected synthetic Gold tables verified; material Gold has six rows
- Agent responding; available test results on hand
- Browser tabs staged
- Real hosted SPA sign-in and the three example questions checked
- Approved ingress policy and Program 001 entitlement retained
- No customer data, tokens, private user mappings or administrative credentials displayed

## Current customer MVP - December 9, 2026

Open **https://quartermaster-api-app.azurewebsites.us/**, select **Sign in**,
then use the three example buttons. Browser sign-in and the material-readiness
answer have passed a real operator acceptance check. Each question is
independent and can incur model charges.

For Supplier delay, explain the material result directly: Part 001 needs
80 EA by 2027-01-15; 20 EA stock and 60 EA from PO 009 are allocated.
Baseline material readiness is 2026-12-31. The 60-day scenario gives 2027-03-01:
45 days after need-by, a 15-day milestone buffer, and 30 days beyond it.
Expand Source evidence to show both dependency and material evidence.
Do not translate this into a 30-day program delivery slip.

Do not demo a Power BI dashboard, predictive scoring, alternate suggestions or
contract RAG: these are not implemented. Customer access changes require
separate approval; a working sign-in alone is not program authorization.
Use the [customer deployment/runbook](customer-deployment.md) for setup,
acceptance, rollback and production gaps.

## Sample Agent Prompts
- "Which programs are exposed if DEMO-SUP-001 slips 60 days? Use the snapshot 2026-12-01."
- "Which sole-source parts on DEMO-PROG-001 reach end of life within 18 months of 2026-12-01?"
- "What drives DEMO-SUP-001's risk as of 2026-12-01?"

Outstanding MVP work is tracked in the
[deployment/runbook](customer-deployment.md#remaining-mvp-validation-and-documentation-work).
