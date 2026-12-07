# Milestone 8 Test Report

**Test Module:** `tests/test_milestone8_logistics_notifications_audit.py`  
**Mode:** Automated offline suite using mocked Firebase Auth (`verify_id_token`, `verify_session_cookie`) and `InMemoryRTDB`. Live Firebase RTDB execution requires configuring real `.env` credentials.

## Commands Executed

1. `.\.venv\Scripts\python.exe manage.py check`
   - Result: `System check identified no issues (0 silenced).`
2. `.\.venv\Scripts\python.exe manage.py test tests -v 2`
   - Result: **47 tests ran in 1.138s — OK** (43 regression tests from Milestones 1–7 + 4 new Milestone 8 tests).

## Milestone 8 Coverage Matrix

| Test Case | What Was Verified |
|---|---|
| `test_assign_transporter_validation_indexes_and_authorisation` | Third-party buyer blocked (`403`); assigning non-transporter rejected (`400`); valid assignment atomically populates `/transportJobs/{jobId}`, `/indexes/transportJobsByTransporter`, `/indexes/transportJobsByOrder`, syncs `orderStatus` to `transport_assigned` + farmer/buyer order indexes, and delivers transporter notification. |
| `test_transporter_cross_job_isolation_and_delivery_state_machine` | Unassigned transporter (`uid_transporter_2`) sees 0 jobs and receives `403` on detail & status update; assigned transporter enforces explicit transitions (`assigned` → `picked_up` → `in_transit` → `delivered`), requires `proofOfDeliveryRef` before `delivered`, prevents skipping/reversing, sets timestamps, and synchronizes `orders.orderStatus`. |
| `test_notifications_ownership_mark_read_and_admin_only_audit_logs` | Farmer cannot read/mark transporter's notifications (`404` owner isolation), `read-all` resets `unreadCount` to 0; farmer, buyer, transporter, and FPO operator all receive `403` on `GET /api/audit/events/`, while admin retrieves filtered `transport.*` audit events (`200`). |
| `test_web_views_transporter_notifications_and_admin_audit_logs` | Cookie-authenticated Django template checks on `/transporter/jobs/`, `/transporter/jobs/<job_id>/`, `/notifications/`, non-admin `403` on `/admin-panel/audit-logs/`, and admin `200` on `/admin-panel/audit-logs/`. |
