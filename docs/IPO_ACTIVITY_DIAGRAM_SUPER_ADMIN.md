# IPO Activity Diagram - Super Admin of AI-Assisted Facility Management

This diagram presents the activities of the Super Admin in managing an AI-assisted facility management system, its users, technicians, maintenance records, files, security, and reports through the Input-Process-Output (IPO) model.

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
        LOGIN[Super Admin enters<br/>login credentials]:::input
        SELECT[Select administrative<br/>activity or module]:::input
        USER[Enter user, technician, role,<br/>department, or permission data]:::input
        CONFIG[Enter system, security,<br/>asset, or workflow settings]:::input
        FILE[Upload, import, edit, archive,<br/>or request export of data]:::input
        REPORTREQ[Select report, date range,<br/>filters, or backup action]:::input
        CONFIRM[Confirm administrative action]:::input
    end

    subgraph P[PROCESS]
        direction TB
        AUTH{Credentials and<br/>access verified?}:::decision
        LOAD[Load dashboard, alerts,<br/>system status, and key metrics]:::process
        VALIDATE[Validate fields, files,<br/>permissions, and dependencies]:::process
        AI[AI detects anomalies, summarizes<br/>trends, and recommends actions]:::process
        ACTION{Selected operation}:::decision
        ACCOUNTS[Create or update requester,<br/>technician, and admin accounts]:::process
        ACCESS[Apply roles, permissions,<br/>departments, and access controls]:::process
        SYSTEM[Update assets, categories,<br/>priorities, SLA, and configuration]:::process
        DATA[Import, export, archive,<br/>restore, or back up system data]:::process
        ANALYTICS[Generate maintenance,<br/>technician, and facility analytics]:::process
        SAVE[Save changes in the database]:::process
        AUDIT[Record actor, action, time,<br/>and result in the audit log]:::process
        LOGOUT{Log out?}:::decision
    end

    subgraph O[OUTPUT]
        direction TB
        ERROR[Authentication, validation,<br/>or permission error]:::output
        DASH[Administrative dashboard,<br/>alerts, and system overview]:::output
        RESULT[Action confirmation and<br/>updated system records]:::output
        NOTIFY[Notifications to affected<br/>requesters and technicians]:::output
        REPORT[Reports, AI insights,<br/>and performance analytics]:::output
        EXPORT[Exported file, backup,<br/>or recovery result]:::output
        HISTORY[Updated audit trail and<br/>administrative history]:::output
        E((End)):::terminal
    end

    S --> LOGIN --> AUTH
    AUTH -- No --> ERROR --> LOGIN
    AUTH -- Yes --> LOAD --> DASH --> SELECT
    SELECT --> USER
    SELECT --> CONFIG
    SELECT --> FILE
    SELECT --> REPORTREQ
    USER --> VALIDATE
    CONFIG --> VALIDATE
    FILE --> VALIDATE
    REPORTREQ --> VALIDATE
    VALIDATE -- Invalid --> ERROR --> SELECT
    VALIDATE -- Valid --> AI --> ACTION
    ACTION -- Users and technicians --> ACCOUNTS
    ACTION -- Roles and access --> ACCESS
    ACTION -- System configuration --> SYSTEM
    ACTION -- Files and data --> DATA
    ACTION -- Reports and analytics --> ANALYTICS
    ACCOUNTS --> CONFIRM
    ACCESS --> CONFIRM
    SYSTEM --> CONFIRM
    DATA --> CONFIRM
    ANALYTICS --> CONFIRM
    CONFIRM --> SAVE --> AUDIT
    AUDIT --> RESULT
    RESULT --> NOTIFY
    RESULT --> REPORT
    RESULT --> EXPORT
    NOTIFY --> HISTORY
    REPORT --> HISTORY
    EXPORT --> HISTORY
    HISTORY --> LOGOUT
    LOGOUT -- No --> DASH
    LOGOUT -- Yes --> E
```

## IPO summary

| Input | Process | Output |
|---|---|---|
| Super Admin credentials | Authenticate identity and verify administrative privileges | Dashboard access or authentication error |
| User, requester, technician, role, and department details | Validate data and manage accounts, roles, permissions, and assignments | Updated accounts, permissions, and notifications |
| Asset, category, priority, SLA, workflow, and security settings | Validate dependencies and update system configuration | Saved configuration and confirmation message |
| Maintenance records, uploaded files, and import/export commands | Validate, store, retrieve, archive, back up, or restore data | Updated records, exported files, backups, or recovery results |
| Report filters, date ranges, and performance criteria | Use AI to summarize trends, flag anomalies, and generate analytics | Reports, maintenance insights, technician performance, and facility analytics |
| Confirmation of a management action | Save the transaction and record it in the audit log | Audit trail and administrative history |

AI recommendations support analysis and decision-making. The Super Admin remains responsible for access control, configuration approval, data governance, and final administrative actions.
