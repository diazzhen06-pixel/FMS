# IPO Activity Diagram - Property Custodian

This diagram presents the Property Custodian's activities in managing institutional assets, QR-code identification, and asset verification for maintenance tickets through the Input-Process-Output (IPO) model.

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
        LOGIN[Enter Property Custodian<br/>login credentials]:::input
        SELECT[Select dashboard, asset,<br/>QR, or verification activity]:::input
        ASSET[Enter asset identity, category,<br/>location, condition, and photo]:::input
        QR[Select activate, deactivate,<br/>replace, or print QR label]:::input
        TICKET[Open a ticket awaiting<br/>asset verification]:::input
        VERIFY[Select link existing asset,<br/>register new asset, or location concern]:::input
        CONFIRM[Confirm custody or<br/>verification action]:::input
    end

    subgraph P[PROCESS]
        direction TB
        AUTH{Identity and role<br/>verified?}:::decision
        LOAD[Load asset inventory, health,<br/>locations, and pending verifications]:::process
        ACTION{Selected activity}:::decision
        VALIDATE[Validate required fields,<br/>uniqueness, files, and references]:::process
        REGISTER[Create or update<br/>the asset record]:::process
        GENERATE[Generate secure QR token<br/>and scannable asset label]:::process
        MANAGE[Activate, deactivate, replace,<br/>or prepare QR label for printing]:::process
        MATCH[Compare reported asset details<br/>with the official asset registry]:::process
        AI[AI suggests possible asset match,<br/>condition risk, and routing context]:::process
        DECIDE{Verification decision}:::decision
        LINK[Link ticket to an<br/>existing registered asset]:::process
        NEW[Register a new asset and<br/>link it to the ticket]:::process
        LOCATION[Classify report as a<br/>location-based concern]:::process
        SAVE[Save asset or ticket changes]:::process
        AUDIT[Record custody action,<br/>time, actor, and result]:::process
    end

    subgraph O[OUTPUT]
        direction TB
        ERROR[Authentication or<br/>validation message]:::output
        DASH[Property dashboard, asset<br/>health, and attention indicators]:::output
        RECORD[Registered or updated<br/>asset inventory record]:::output
        LABEL[Active printable QR label<br/>or updated QR status]:::output
        VERIFIED[Verified asset link or<br/>location classification]:::output
        NOTIFY[Maintenance Officer notified<br/>that ticket is ready for review]:::output
        HISTORY[Updated custody history,<br/>asset metrics, and audit trail]:::output
        E((End)):::terminal
    end

    S --> LOGIN --> AUTH
    AUTH -- No --> ERROR --> LOGIN
    AUTH -- Yes --> LOAD --> DASH --> SELECT --> ACTION
    ACTION -- Asset management --> ASSET --> VALIDATE
    VALIDATE -- Invalid --> ERROR --> SELECT
    VALIDATE -- Valid --> REGISTER --> GENERATE --> RECORD
    ACTION -- QR management --> QR --> MANAGE --> LABEL
    ACTION -- Ticket verification --> TICKET --> MATCH --> AI --> VERIFY --> DECIDE
    DECIDE -- Link existing --> LINK --> VERIFIED
    DECIDE -- Register new --> NEW --> GENERATE --> VERIFIED
    DECIDE -- Location concern --> LOCATION --> VERIFIED
    RECORD --> CONFIRM --> SAVE
    LABEL --> CONFIRM
    VERIFIED --> CONFIRM
    CONFIRM --> SAVE --> AUDIT
    AUDIT --> NOTIFY --> HISTORY --> E
```

## IPO summary

| Input | Process | Output |
|---|---|---|
| Custodian credentials | Authenticate the user and verify the Property Custodian role | Property dashboard access or authentication error |
| Asset code, name, category, location, condition, responsible office, and photo | Validate and create or update the official asset record | Registered asset and updated inventory metrics |
| QR lifecycle action | Generate, activate, deactivate, replace, or prepare the secure QR label | Printable QR label or updated QR status |
| Unregistered-asset or location-based maintenance ticket | Compare the report with the registry and review AI-assisted match suggestions | Proposed asset match and verification context |
| Link, register, or location-classification decision | Update the ticket and asset registry, then record the decision | Verified ticket ready for Maintenance Officer review |

AI suggestions assist matching and risk identification. The Property Custodian remains responsible for official asset identity, custody records, QR lifecycle actions, and verification decisions.
