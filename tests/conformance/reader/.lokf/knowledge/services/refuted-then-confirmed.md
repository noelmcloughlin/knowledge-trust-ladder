---
type: Service
id: https://example.test/knowledge/services/refuted-then-confirmed
title: Pricing Service
description: Sets the price of each product.
generated:
  by: process:ktl-librarian
  at: "2026-01-01T05:00:00Z"
verified:
  - by: human:ada
    at: "2026-01-06T09:00:00Z"
refuted:
  - by: process:acme-checker
    at: "2026-01-04T05:00:00Z"
    reason: The price list in the source has one more column.
---

# Pricing Service

A program refuted it, and a person confirmed the same text afterwards. The text was not edited between the two, so both show: the confirmation does not end the refutation.
