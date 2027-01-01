---
type: Service
id: https://example.test/knowledge/services/refuted-by-automation
title: Invoice Worker
description: Writes an invoice for each paid order.
generated:
  by: process:ktl-librarian
  at: "2026-01-01T05:00:00Z"
verified:
  - by: process:ktl-librarian
    at: "2026-01-02T05:00:00Z"
refuted:
  - by: process:acme-checker
    at: "2026-01-09T05:00:00Z"
    reason: The queue this concept names is not in the source.
---

# Invoice Worker

Automation checked it, and another program refuted the same text afterwards. No person's event is on it, so the refutation is automation's.
