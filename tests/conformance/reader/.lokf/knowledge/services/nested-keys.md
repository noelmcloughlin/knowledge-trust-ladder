---
type: Service
id: https://example.test/knowledge/services/nested-keys
title: Nested Keys
description: A key of another producer inside an event.
generated:
  by: process:ktl-librarian
  at: "2026-01-01T05:00:00Z"
verified:
  - by: process:ktl-librarian
    at: "2026-01-02T05:00:00Z"
    x-acme-ticket:
      by: human:ada
      at: "2026-01-03T05:00:00Z"
---

# Nested Keys

Its one event is the librarian's. The `by` and `at` under `x-acme-ticket` belong to that key's value, as OKF 0.3 lets any producer add one, and are no event of their own.
