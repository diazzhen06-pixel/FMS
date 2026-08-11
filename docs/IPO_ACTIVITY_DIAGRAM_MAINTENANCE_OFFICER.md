# IPO Activity Diagram - Maintenance Officer

This diagram presents the Maintenance Officer's activities in reviewing facility-maintenance tickets, evaluating AI-assisted triage, assigning technicians, and approving completed work through the Input-Process-Output (IPO) model.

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
        LOGIN[Enter Maintenance Officer<br/>login credentials]:::input
        SELECT[Select ticket from<br/>facility ticket queue]:::input
        REVIEW[Enter category, severity,<br/>priority, and officer remarks]:::input
        ASSIGN[Select an available<br/>Facility Technician]:::input
        DECISION[Submit review, assignment,<br/>rejection, or completion decision]:::input
        UPDATE[Receive technician findings,<br/>status, and completion evidence]:::input
    end

    subgraph P[PROCESS]
        direction TB
        AUTH{Identity and role<br/>verified?}:::decision
        LOAD[Load facility tickets,<br/>status counts, and priorities]:::process
        CHECK[Validate ticket, asset,<br/>location, and evidence]:::process
        AI[AI analyzes risks, suggests<br/>priority, and recommends action]:::process
        ACCEPT{Accept AI<br/>recommendation?}:::decision
        OVERRIDE[Record official priority<br/>and required justification]:::process
        VALIDATE[Validate review decision<br/>and technician availability]:::process
        ROUTE{Officer action}:::decision
        CREATE[Create or update work order<br/>and assign technician]:::process
        MONITOR[Monitor inspection, repair,<br/>materials, and escalations]:::process
        COMPLETE{Work satisfactorily<br/>completed?}:::decision
        RETURN[Return or reassign work order<br/>with corrective remarks]:::process
        APPROVE[Approve completion for<br/>requester confirmation]:::process
        AUDIT[Save changes and record<br/>the action in the audit log]:::process
    end

    subgraph O[OUTPUT]
        direction TB
        ERROR[Authentication, validation,<br/>or permission message]:::output
        DASH[Officer dashboard and<br/>prioritized facility queue]:::output
        TRIAGE[Official category, severity,<br/>priority, and review remarks]:::output
        ORDER[Assigned work order and<br/>technician notification]:::output
        STATUS[Updated ticket status and<br/>stakeholder notifications]:::output
        RESULT[Approved completion or<br/>corrective-work instruction]:::output
        HISTORY[Updated maintenance history,<br/>metrics, and audit trail]:::output
        E((End)):::terminal
    end

    S --> LOGIN --> AUTH
    AUTH -- No --> ERROR --> LOGIN
    AUTH -- Yes --> LOAD --> DASH --> SELECT --> CHECK
    CHECK -- Invalid --> ERROR --> SELECT
    CHECK -- Valid --> AI --> REVIEW --> ACCEPT
    ACCEPT -- Yes --> VALIDATE
    ACCEPT -- No --> OVERRIDE --> VALIDATE
    VALIDATE -- Invalid --> ERROR
    VALIDATE -- Valid --> ROUTE
    ROUTE -- Assign --> ASSIGN --> CREATE --> ORDER --> MONITOR
    ROUTE -- Reject --> DECISION --> AUDIT
    ROUTE -- Save review --> TRIAGE --> AUDIT
    MONITOR --> UPDATE --> COMPLETE
    COMPLETE -- No --> RETURN --> STATUS --> MONITOR
    COMPLETE -- Yes --> APPROVE --> RESULT --> AUDIT
    CREATE --> STATUS
    AUDIT --> HISTORY --> E
```

## IPO summary

| Input | Process | Output |
|---|---|---|
| Officer credentials | Authenticate the user and verify the Maintenance Officer role | Officer dashboard access or authentication error |
| Facility ticket, asset details, location, requester report, and evidence | Validate the request and review AI-assisted risk and priority analysis | Prioritized facility ticket and recommended action |
| Official category, severity, priority, and remarks | Compare the officer decision with the AI recommendation and require justification for an override | Recorded triage decision and audit entry |
| Selected available Facility Technician | Validate availability and create or update the work order | Technician assignment and notification |
| Technician findings, progress, material needs, and completion evidence | Monitor work and decide whether to return, reassign, escalate, or approve it | Updated status, corrective instruction, or approved completion |

AI output is advisory. The Maintenance Officer retains authority over official prioritization, technician assignment, escalation, rejection, and completion approval.

