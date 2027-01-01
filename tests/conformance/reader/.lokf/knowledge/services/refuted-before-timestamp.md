---
type: Service
id: https://example.test/knowledge/services/refuted-before-timestamp
title: Tax Service
description: Adds the tax to each order.
timestamp: "2026-02-03T05:00:00Z"
verified:
  - by: human:ada
    at: "2026-01-15T09:00:00Z"
refuted:
  - by: human:grace
    at: "2026-01-20T09:00:00Z"
    reason: The tax goes by the country of delivery, not by the shop.
---

# Tax Service

An older concept, with a `timestamp` and no `generated`. The edit it records came after the confirmation and the refutation, so the concept reads as edited since, and the refutation does not show.
