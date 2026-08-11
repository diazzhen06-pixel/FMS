# IPO Activity Diagram - AI-Assisted Facility Management

This activity diagram presents the interaction of the requester, the AI-assisted facility-management system, and the technician using the Input-Process-Output (IPO) model.

```mermaid
flowchart LR
    classDef input fill:#e8f1ff,stroke:#2563eb,color:#172554,stroke-width:1.5px;
    classDef process fill:#fff7df,stroke:#d97706,color:#451a03,stroke-width:1.5px;
    classDef output fill:#eaf8ef,stroke:#16a34a,color:#052e16,stroke-width:1.5px;
    classDef decision fill:#f4e8ff,stroke:#9333ea,color:#3b0764,stroke-width:1.5px;
    classDef terminal fill:#1f2937,stroke:#111827,color:#ffffff,stroke-width:1.5px;

    subgraph I[INPUT]
        direction TB
        S((Start)):::terminal
        RQ[Requester registers or logs in]:::input
        SC[Scan asset/location QR code]:::input
        MC[Enter maintenance concern<br/>and attach image or file]:::input
        SUB[Submit service request]:::input
        TU[Technician enters findings,<br/>updates, and completion evidence]:::input
    end

    subgraph P[PROCESS]
        direction TB
        AUTH{Credentials verified?}:::decision
        VAL[Validate request data<br/>and uploaded files]:::process
        AI[AI analyzes concern,<br/>classifies issue, and suggests priority]:::process
        TKT[Create ticket and assign<br/>tracking number]:::process
        ROUTE[Route ticket to an<br/>appropriate technician]:::process
        WORK[Technician inspects asset<br/>and performs maintenance]:::process
        RES{Issue resolved?}:::decision
        REWORK[Add diagnosis or message<br/>and continue corrective work]:::process
        VERIFY[Requester/system verifies<br/>resolution and records feedback]:::process
        CLOSE[Close ticket and archive<br/>history and attachments]:::process
    end

    subgraph O[OUTPUT]
        direction TB
        ERR[Authentication or validation<br/>message]:::output
        ACK[Ticket confirmation,<br/>priority, and reference number]:::output
        NOTIFY[Status notifications and<br/>requester-technician messages]:::output
        REPORT[Resolution report,<br/>service history, and audit trail]:::output
        DASH[Updated dashboards and<br/>facility-maintenance analytics]:::output
        E((End)):::terminal
    end

    S --> RQ --> AUTH
    AUTH -- No --> ERR --> RQ
    AUTH -- Yes --> SC --> MC --> SUB --> VAL
    VAL -- Invalid --> ERR
    VAL -- Valid --> AI --> TKT --> ACK --> ROUTE
    ROUTE --> NOTIFY --> WORK
    WORK --> TU --> RES
    RES -- No --> REWORK --> NOTIFY
    RES -- Yes --> VERIFY --> CLOSE --> REPORT --> DASH --> E
```

## IPO summary

| Input | Process | Output |
|---|---|---|
| Login or registration details | Authenticate the user | Access confirmation or error message |
| QR code identifying the asset/location | Retrieve and link asset information | Identified asset and location |
| Concern description, category, image, or document | Validate and use AI to classify and prioritize the concern | Ticket number, suggested priority, and acknowledgement |
| Technician findings, messages, status, and evidence | Route, diagnose, repair, verify, and close the ticket | Notifications, resolution report, service history, and analytics |

The AI recommendation supports triage and prioritization; authorized facility personnel retain responsibility for assignment, safety decisions, and final closure.
