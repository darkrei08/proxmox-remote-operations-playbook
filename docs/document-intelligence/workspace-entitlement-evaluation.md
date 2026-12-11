# Google Workspace entitlement evaluation (WF11-FU, deferred decision record)

**Status:** Recorded (issue #103, evaluation 2026-12-11). **Effect:** the WF-11
non-assumption statement is retained; nothing is enabled by this note. **NOT RUN:**
no purchase was made, no API was enabled, no admin console was accessed, and no
credential was recorded.

## Findings

| # | Finding | Source (official) |
|---|---|---|
| 1 | Google Workspace editions include Gemini features inside Workspace apps (Gmail, Docs, Meet, NotebookLM). The former Gemini add-ons became included at no additional cost from 2025-02-01 for Business/Enterprise editions. "AI Expanded Access" is the current optional add-on for higher tiers. | [Google Workspace pricing](https://workspace.google.com/pricing); [Google Workspace terms: user features](https://workspace.google.com/terms/user_features); [AI Expanded Access - Gemini for Google Workspace](https://knowledge.workspace.google.com/admin/generative-ai/workspace-with-gemini/ai-expanded-access) |
| 2 | Workspace-integrated Gemini is **not** a Google Cloud entitlement. Google Cloud services relevant to a future OCR provider adapter (Document AI, Vertex AI) require a separate Google Cloud project linked to an active Cloud Billing account. Google Cloud billing is a different billing account from Workspace billing, and billing linkage is required even for Free Tier usage. Document AI usage is charged to the linked billing account, and its pricing is usage-based per 1000 pages. | [Create a Cloud Billing account](https://docs.cloud.google.com/billing/docs/how-to/create-billing-account); [Manage your Cloud Billing account](https://docs.cloud.google.com/billing/docs/how-to/manage-billing-account); [Document AI setup: enable billing](https://docs.cloud.google.com/document-ai/docs/setup); [Document AI pricing](https://cloud.google.com/products/document-ai/pricing) |

## Operator's actual entitlements

**NOT VERIFIED.** This evaluation accessed no subscription or admin-console
evidence, so it deliberately does not assume any Workspace edition or entitlement
for the operator. Finding 1 describes what Google publishes generally; it proves
nothing about any particular subscription.

## Decision record

The WF-11 non-assumption statement is **retained** (see
[cloud-provider-policy.md](cloud-provider-policy.md) and the "Google / Azure
cloud OCR" row in [roadmap-and-implementation-plan.md](roadmap-and-implementation-plan.md)).
A future Google provider adapter stays disabled by default and requires **both**:

1. a separate Google Cloud Billing account decision (finding 2: Cloud billing
   is a different billing account from Workspace billing); and
2. separate institutional authorisation, regardless of Workspace findings.

This ticket makes no purchase, enables no API, and records no credential.

## What would change this decision

A new ticket, not this one, backed by (a) admin-console evidence of the actual
Workspace edition and its entitlements, and (b) a separately authorised Google
Cloud Billing setup linked to a dedicated project.
