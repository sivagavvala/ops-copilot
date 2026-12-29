# Database Access Request

## When to use
User needs temporary read or write access to a production or staging database.

## Access levels
- **Read-only**: For audits, debugging, reporting. Approved automatically for staging, requires manager approval for production.
- **Read-write**: For data fixes and migrations. Requires manager + DBA approval. Max 4 hours.

## Steps
1. Submit a request at https://access.internal/database
2. Select the database (e.g., `prod-orders`, `prod-users`, `staging-payments`).
3. Choose access level (read-only or read-write).
4. Specify duration (max 48 hours for read-only, max 4 hours for read-write).
5. Provide a business justification (required for production access).
6. Wait for approval:
   - Staging read-only: auto-approved.
   - Production read-only: manager approval (SLA: 2 hours).
   - Any read-write: manager + DBA approval (SLA: 4 hours).

## Connecting after approval
Once approved, you'll receive credentials via the access portal (never by email).
```
psql -h db-proxy.internal -U your-username -d database-name
```
Access expires automatically at the requested time. No cleanup needed.

## Policies
- Never share database credentials. Each user gets their own temporary credentials.
- All queries on production databases are logged and auditable.
- Bulk DELETE or UPDATE operations require a separate change request.

## Escalation
Urgent production access (active incident): page the DBA on-call. They can grant emergency 1-hour read-only access.
