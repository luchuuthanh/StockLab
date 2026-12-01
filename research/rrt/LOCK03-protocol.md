# LOCK03 GitHub single-ref protocol
All cooperating writers must use one dedicated branch per resource.
The branch head is the CAS version. A lease record and product changes must be committed on the same branch, with the previous head as parent. Publish only using a non-force ref update with expected old SHA. Never use unconditional update_file for protected products.
Acquire: read head and lease; reject active lease; create candidate commit with incremented token, owner and expiry; CAS publish. On rejection reread, never blindly retry.
Write: read head; verify owner/token/expiry; create product commit with that head as parent; CAS publish. A takeover changes head and invalidates stale candidate commits. Release similarly.
Expiry is cooperative client-side; GitHub does not enforce TTL or owner. A writer with direct branch permission can bypass this protocol. Strict expiry at publish time and mandatory enforcement require a trusted gateway. Do not claim production lock until all writers are routed through it.
