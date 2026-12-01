# E01-LOCK01
Workflow commit 13125856fb1b722c8a4d25de8c4b70fbd9fa2e1e.
Run 46569152651 (queued).
Seven controlled sequence cases against actual chart_events, mocked feature generation and peak evaluator. No full formula validation.
Shared distributed lease not implemented. Existing workflow concurrency is not a shared writer lock. Next implement CAS-backed lease and fencing before claiming lock acceptance.
