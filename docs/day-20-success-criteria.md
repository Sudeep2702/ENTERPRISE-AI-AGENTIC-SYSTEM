# Day 20 Success Criteria

## Primary Outcome

By Day 20, SENTINEL should support one live, demoable workflow from risk detection to decision approval.

## Demo Flow

1. A demand increase appears for a selected SKU.
2. Inventory coverage drops below a safe threshold.
3. Supplier risk is evaluated from available signals.
4. The orchestrator produces a decision card.
5. The user approves or rejects the recommendation.
6. The UI updates to reflect the new status and projected impact.

## Success Criteria

- The frontend is navigable and visually credible for an internal demo.
- The backend exposes working endpoints for forecast, inventory, supplier risk, and decision actions.
- All three MVP agents return explainable outputs.
- The orchestrator combines agent outputs into one recommendation payload.
- The approval workflow updates recommendation state successfully.
- An audit trail records user decisions.
- The application runs locally end to end.
- A deployed version is available for stakeholder review, if deployment time is available.

## Quality Bar

- The recommendation must read like a business decision, not a raw model output.
- The UI must clearly distinguish what is simulated and what is externally sourced.
- Every major screen should show meaningful data, not placeholders, by Day 20.
- The demo should be stable enough to walk through without manual fixes.

## Non-Goals for Day 20

- Enterprise-grade security and governance
- Production-scale integrations
- Full autonomous execution
- Complex multi-agent frameworks beyond what the MVP requires
