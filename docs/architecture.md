# System architecture and workflow

```mermaid
flowchart TD
    UI[Streamlit session] --> MODE{Input mode}
    MODE -->|Chat| A[LLM orchestrator, up to 8 steps per turn]
    MODE -->|Structured form| T1
    A --> LOOKUP[Search product catalogue]
    LOOKUP --> C{Product, date and unit clear?}
    C -->|No| CL[Record clarification and ask the user]
    C -->|Yes| T1[Read stock, demand and receipts. Flag stale data]
    T1 --> T2[Project daily inventory]
    T2 --> N{Shortage?}
    N -->|No| NO[No order required]
    N -->|Yes| T3[Compare cost, delivery date and budget]
    T3 --> E{Eligible supplier?}
    E -->|No| NE[No eligible supplier]
    E -->|Yes| DR[Versioned draft with data fingerprint]
    DR --> HITL{User decision}
    HITL -->|Reject| STOP[Invalidate draft]
    HITL -->|Wait| WAIT[Keep pending without logging]
    HITL -->|Explicit approval| CHECK{Pending version matches?}
    CHECK -->|No| BLOCK[Block stale or duplicate approval]
    CHECK -->|Yes| FRESH{Data unchanged?}
    FRESH -->|No| T2
    FRESH -->|Yes| LOG[Log one test requisition and close draft]
```

Each session uses a private copy of one scenario. The model receives tool outputs and treats supplier notes as untrusted text. Python handles all calculations. A chat approval requires an explicit user message and a draft from an earlier turn. Button approval passes the displayed version directly. When a recalculation creates a replacement draft, it requires a new decision.

The evaluation runner starts an isolated agent per scenario. Live mode uses the configured API. Scripted mode supplies tool calls without network access. The baseline accepts structured requests only. The reference calculator independently checks the catalogue.
