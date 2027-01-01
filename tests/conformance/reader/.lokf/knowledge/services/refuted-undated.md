---
type: Service
id: https://example.test/knowledge/services/refuted-undated
title: Coupon Service
description: Takes a coupon off the price of an order.
generated:
  by: process:ktl-librarian
  at: "2026-01-01T05:00:00Z"
refuted:
  by: process:acme-checker
  reason: The source no longer holds a coupon table.
---

# Coupon Service

`refuted` is a single mapping, which a reader takes as a list of one event, and it does not give a time. An edit is not known to have followed it, so it shows, without a day.
