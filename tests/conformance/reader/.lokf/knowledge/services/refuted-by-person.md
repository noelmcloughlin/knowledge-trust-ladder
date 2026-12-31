---
type: Service
id: https://example.test/knowledge/services/refuted-by-person
title: Returns Service
description: Takes back an order that a customer returns.
generated:
  by: process:ktl-librarian
  at: "2026-01-01T05:00:00Z"
verified:
  - by: human:ada
    at: "2026-01-06T09:00:00Z"
refuted:
  - by: human:grace
    at: "2026-01-20T09:00:00Z"
    reason: The source gives a return 30 days, and this concept says 14.
  - by: process:acme-checker
    at: "2026-01-22T05:00:00Z"
    reason: The return window in the source is not the one given here.
---

# Returns Service

A person confirmed it, and another person refuted the same text afterwards. The confirmation is current, so the rung stays, and the refutation shows beside it. A program refuted it later still, and the label names the person's refutation, with its day.
