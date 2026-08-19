# Person 2 implementation guide

## 1. Responsibility boundary

Person 2 owns the product and workspace layer:

- tender creation and overview
- requirement management and assignments
- required-document matrix
- deadline timeline
- bid-document uploads
- issue and clarification tracking
- compliance dashboard and source viewer
- final submission-readiness screen
- compliance matrix export

Person 1 owns document parsing, extraction, classification, matching, numeric
validation, certificate validation, reference validation, consistency checks,
and the final `PASS`, `MISSING`, `REVIEW`, or `FAIL` decision.

## 2. Small implementation pieces

### Piece A: shared domain model

Implemented in `backend/app/models.py`:

- `Tender`
- `Requirement` and `RequirementCondition`
- `RequiredDocument`
- `TenderDeadline`
- `BidDocument`
- `Issue`
- `ComplianceRun`

These records are the contract between the workspace and the intelligence
engine. Person 2 does not need to understand how Person 1 produced a decision.

### Piece B: workspace aggregation

`GET /api/tenders/{tender_id}/workspace` returns one frontend-ready object with:

- tender metadata
- overview counts
- requirements and checks
- required and uploaded documents
- deadlines
- issues
- blockers, warnings, and readiness score

This keeps every screen synchronized after an update.

### Piece C: requirement work management

`PATCH /api/tenders/{tender_id}/requirements/{requirement_id}` updates:

- owner
- work status
- due date
- internal comment

The frontend performs the update and reloads the shared workspace response.

### Piece D: documents

`POST /api/tenders/{tender_id}/bid-documents` stores the uploaded file and its
document type. In production, replace the local filesystem path with an object
storage key while preserving this API.

### Piece E: issues

The issue endpoints create and update clarification questions. An issue can be
linked to one extracted requirement.

### Piece F: readiness

`POST /api/tenders/{tender_id}/submission-check` creates an auditable snapshot.
Mandatory failed or missing requirements become blockers. Review items and open
issues become warnings.

### Piece G: export

`GET /api/tenders/{tender_id}/export.xlsx` downloads the formatted Excel compliance matrix with
the requirement source, owner, evidence, status, and comment.

## 3. Person 1 integration contract

### Send extracted tender structure

```http
POST /api/integrations/person1/extraction
Content-Type: application/json
```

```json
{
  "tender_id": 1,
  "requirements": [
    {
      "external_id": "REQ-31",
      "category": "References",
      "text": "Provide three public-sector references from the previous five years.",
      "mandatory": true,
      "source_document": "tender.pdf",
      "source_section": "Section 5.1",
      "source_page": 24,
      "conditions": [
        {
          "label": "At least three references",
          "operator": "gte",
          "expected_value": "3"
        }
      ]
    }
  ],
  "required_documents": [
    {
      "name": "Three project references",
      "source_section": "Section 5.1",
      "mandatory": true
    }
  ],
  "deadlines": [
    {
      "kind": "SUBMISSION",
      "label": "Bid submission",
      "due_at": "2026-09-24T12:00:00",
      "source_section": "Section 2.2"
    }
  ]
}
```

Requirements are upserted by `external_id`. Required documents are upserted by
name. Deadlines are replaced because a new extraction represents the current
tender schedule.

### Send compliance decisions

```http
POST /api/integrations/person1/compliance
Content-Type: application/json
```

```json
{
  "tender_id": 1,
  "results": [
    {
      "requirement_external_id": "REQ-31",
      "status": "FAIL",
      "reason": "Reference 2 is below the required project value.",
      "evidence_document": "references.docx",
      "evidence_page": 3
    }
  ]
}
```

The UI immediately reflects the new decision after its next workspace refresh.

## 4. Connection flow

```text
1. Person 2 creates tender
2. User uploads tender documents
3. Person 1 parses documents
4. Person 1 posts extraction payload
5. Person 2 shows requirements, documents, and deadlines
6. User uploads bid evidence
7. Person 1 analyzes evidence
8. Person 1 posts compliance payload
9. Person 2 shows findings and readiness
10. User exports the final compliance matrix
```

## 5. Production replacements

The prototype uses SQLite and local uploads. For the funded version:

- replace SQLite with PostgreSQL
- replace local uploads with MinIO or EU-hosted S3
- add authenticated user and tenant IDs to every workspace query
- run Person 1 processing asynchronously through a queue
- add immutable audit events for changes and compliance runs
- scan uploads and enforce file size and MIME restrictions
