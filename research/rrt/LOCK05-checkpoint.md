# LOCK05
Gateway f8fbb7cdde386be1b1a46178c9ccf5cd4f92c726; test workflow fda549da68332cf6f1a0caf951b0c3d58afff9cc; run 46569768434 status queued.
Tests use in-memory CAS backend and simulated clock, TTL 600 seconds. No GitHub backend implementation, no mandatory enforcement, expiry check not atomic with backend CAS. To enforce, restrict direct writes and use a trusted gateway with atomic publish validation; do not change permissions without owner approval. No main edits, standard public runner.
