# BIGvision Backend Phase 10 Handoff

## Scope Delivered
This delivery implemented the Cloud Integration, Discovery, Resource Persistence, Application Registration, Dashboard Read APIs, Worker Scaffolding, Architecture Hardening, and Security Hardening tracks across Phase 1 to Phase 9.

The implementation preserved the existing project structure and followed the layering rule:

Routes -> Services -> Integrations -> Database.

No business logic was added to API routes.

## Cross-Cutting Design Decisions
1. Service-first business logic: routes perform request parsing, auth dependency checks, and response mapping only.
2. Mongo repository/store pattern: each domain collection has a dedicated store service with index initialization and parsing helpers.
3. Async-first architecture: all core write/read paths in new modules use async functions.
4. Typed contracts: request/response/document models are defined with Pydantic schemas per domain.
5. Security-first admin controls: privileged operations require admin checks using both JWT role claims and Mongo user role checks.
6. Secret protection: cloud client secrets are encrypted at rest via configured encryption key.
7. Auditable admin actions: privileged actions are persisted in admin_audit_logs and also logged.
8. Backward compatibility: existing route prefixes and existing mock/legacy endpoints were preserved where needed.

## File-by-File Explanation

### Core and Dependency Layer
- app/core/config.py
  - Added settings needed for integration security and cloud auth scope:
  - integration_secret_encryption_key
  - azure_management_scope
  - Purpose: environment-driven security and cloud auth configuration.

- app/core/security.py
  - Added role claim support in access token creation.
  - Added secret encryption and decryption helpers for integration secrets.
  - Purpose: centralize JWT and cryptographic helpers in one location.

- app/core/service_errors.py
  - Added typed service exceptions with explicit HTTP status semantics.
  - Purpose: remove string-based error mapping and standardize service-to-route error contracts.

- app/api/deps.py
  - Added get_current_admin_user and CurrentAdminUser.
  - Enforces admin from both token role and Mongo role.
  - Purpose: single reusable admin authorization dependency.

- app/api/error_handlers.py
  - Added shared mapper from ServiceError to HTTPException.
  - Purpose: remove duplicated endpoint error handling logic.

### Router and App Bootstrap
- app/api/v1/router.py
  - Added router registration for:
  - applications endpoints
  - integrations endpoints
  - dashboard endpoints
  - Purpose: expose new domain endpoints through existing protected API wiring.

- app/main.py
  - Added startup index initialization for:
  - cloud_integrations
  - discovered_resources
  - applications
  - admin_audit_logs
  - Purpose: deterministic index creation for all new collections.

### Schemas
- app/schemas/integrations.py
  - Added request, response, and document schemas for cloud integrations.
  - Supports Azure connect/test and GCP connect/test structure.

- app/schemas/discovery.py
  - Added discovery scan request/response schemas and discovered resource model.
  - Added discovered resource Mongo document model.

- app/schemas/applications.py
  - Added registration/update/document/list/response schemas for applications collection.
  - Added stricter validation constraints in Phase 9 hardening.

- app/schemas/dashboard.py
  - Added typed response models for dashboard resources and summary APIs.

- app/schemas/admin_audit.py
  - Added admin audit document model used by admin_audit_logs collection.

### Integrations Layer
- app/integrations/__init__.py
  - Package scaffold.

- app/integrations/azure/__init__.py
  - Azure package scaffold.

- app/integrations/azure/auth.py
  - Adapter for Azure credential validation that delegates to centralized AzureAuthService.

- app/integrations/azure/aks.py
  - AKS scanner module.

- app/integrations/azure/container_apps.py
  - Container Apps scanner module.

- app/integrations/azure/sql.py
  - SQL Servers scanner module.

- app/integrations/azure/vm.py
  - Virtual Machines scanner module.

- app/integrations/azure/function_apps.py
  - Function Apps scanner module.

- app/integrations/azure/key_vaults.py
  - Key Vaults scanner module.

- app/integrations/azure/certificates.py
  - Certificates scanner module.

- app/integrations/azure/app_services.py
  - App Services scanner module.

- app/integrations/azure/storage_accounts.py
  - Storage Accounts scanner module.

- app/integrations/gcp/__init__.py
  - GCP package scaffold.

- app/integrations/gcp/auth.py
  - GCP auth structure placeholder (not implemented behavior).

- app/integrations/gcp/discovery.py
  - GCP discovery structure placeholder (returns empty for now).

### Service and Store Layer
- app/services/azure_auth_service.py
  - Single source of truth for Azure client secret credential validation.
  - Purpose: prevent duplicated Azure auth logic across modules.

- app/services/cloud_integration_store.py
  - Mongo store for cloud_integrations collection.
  - Handles create/list/delete and index management.

- app/services/cloud_integration_service.py
  - Business logic for Azure connect/test, GCP connect/test behavior, list, delete.
  - Integrates encryption, auth validation, admin audit, typed errors.

- app/services/discovered_resource_store.py
  - Mongo store for discovered_resources collection.
  - Implements idempotent upsert by provider+subscription+resource_id.
  - Supports find and list operations for downstream workflows.

- app/services/discovery_service.py
  - Orchestrates provider scanning and selected resource type routing.
  - Persists discovered resources and writes discovery admin audit events.

- app/services/application_store.py
  - Mongo store for applications collection.
  - Enforces global resource_id uniqueness and CRUD operations.

- app/services/application_service.py
  - Registration workflow logic (discovered -> register), list, update, delete.
  - Enforces discovered resource existence and duplicate prevention.
  - Emits persistent admin audit events.

- app/services/dashboard_service.py
  - Read-only dashboard aggregation logic from Mongo-backed stores.
  - No direct cloud calls.

- app/services/admin_audit.py
  - Shared audit utility used by privileged service operations.
  - Persists to admin_audit_logs and logs structured entries.

- app/services/admin_audit_store.py
  - Mongo store for admin_audit_logs collection.
  - Adds indexing and recent-log retrieval.

### API Endpoint Layer
- app/api/v1/endpoints/integrations.py
  - Added integrations APIs:
  - POST /integrations/azure/connect
  - POST /integrations/azure/test
  - POST /integrations/gcp/connect
  - POST /integrations/gcp/test
  - GET /integrations
  - DELETE /integrations/{id}
  - Uses admin dependency and typed service error mapping.

- app/api/v1/endpoints/discovery.py
  - Added POST /discovery/scan.
  - Preserved existing overview GET endpoint.
  - Uses admin dependency and passes actor email for audit.

- app/api/v1/endpoints/applications.py
  - Added applications APIs:
  - GET /applications
  - POST /applications/register
  - PUT /applications/{id}
  - DELETE /applications/{id}
  - Uses auth/admin dependencies and typed service error mapping.

- app/api/v1/endpoints/dashboard.py
  - Added read-only dashboard APIs:
  - GET /dashboard/resources
  - GET /dashboard/summary

### Worker Scaffolding
- app/workers/ping_worker.py
  - Read-only scaffold that inspects applications and filters ping-enabled.

- app/workers/ssl_worker.py
  - Read-only scaffold that inspects applications and filters ssl-enabled.

- app/workers/kubernetes_worker.py
  - Read-only scaffold that inspects applications and filters kubernetes-enabled.

- app/workers/sql_worker.py
  - Read-only scaffold that inspects applications and filters sql-enabled.

- app/workers/logs_worker.py
  - Read-only scaffold that inspects applications and filters logs-enabled.

- app/workers/__init__.py
  - Exported scaffold worker run_once functions without changing monitor scheduler behavior.

### Tests
- app/tests/test_integrations.py
  - Covers integration lifecycle and admin-role enforcement.

- app/tests/test_azure_auth_service.py
  - Covers centralized Azure auth service success/failure behavior.

- app/tests/test_discovery_scan.py
  - Covers scan behavior by provider and resource selection plus admin enforcement.

- app/tests/test_discovered_resource_store.py
  - Covers discovered_resources upsert idempotency and status expectations.

- app/tests/test_applications.py
  - Covers registration workflow, duplicate prevention, update/delete lifecycle, admin restrictions.

- app/tests/test_dashboard.py
  - Covers dashboard resources and summary API outputs and auth requirement.

- app/tests/test_worker_scaffolds.py
  - Verifies worker scaffolds remain read-only and only filter eligible applications.

- app/tests/test_admin_audit.py
  - Verifies privileged actions persist audit events.

## Collection-Level Design
1. cloud_integrations
- provider, tenant_id, subscription_id, client_id, client_secret (encrypted), status, last_connection, created_at, updated_at.
- Unique identity index on provider+tenant_id+subscription_id+client_id.

2. discovered_resources
- resource_id, name, resource_type, provider, subscription, resource_group, region, metadata, status, discovered_at.
- Upsert identity index on provider+subscription+resource_id.

3. applications
- application_name, resource_id, provider, resource_type, cluster_name, namespace, url, database,
  monitoring_enabled, ping_enabled, ssl_enabled, logs_enabled, sql_enabled, kubernetes_enabled,
  status, created_at, updated_at.
- Global uniqueness on resource_id.

4. admin_audit_logs
- actor_email, action, target, metadata, created_at.
- Indexed for actor/action/target + created_at sorting.

## Security Design Summary
1. Admin guardrails are dependency-based and reusable.
2. Secrets are encrypted at rest and never exposed in list responses.
3. Privileged actions are auditable and persisted.
4. Input constraints are enforced in schemas.
5. Dashboard paths are read-only from Mongo stores.

## Known Intentional Boundaries
1. GCP connect/test/discovery remains structure-first and intentionally not implemented.
2. Worker modules are scaffolds and intentionally do not execute monitoring.
3. Existing monitor scheduler remains unchanged to avoid behavior regression.

## Verification Summary
The implemented suites were repeatedly validated with pytest from backend root using PYTHONPATH=.

Final validated suite set included:
- app/tests/test_admin_audit.py
- app/tests/test_worker_scaffolds.py
- app/tests/test_dashboard.py
- app/tests/test_applications.py
- app/tests/test_discovered_resource_store.py
- app/tests/test_discovery_scan.py
- app/tests/test_integrations.py
- app/tests/test_azure_auth_service.py
- app/tests/test_auth.py

Last run result: 28 passed.
