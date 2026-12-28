# SAMPLE Escalation and Closure Policy

> **SAMPLE POLICY** — For student prototype demonstration only. Not issued by any government body.

## ESC-1.1 Overdue Case Escalation
Last reviewed: 2026-10-10
Criteria: When an open case passes its target date without reaching Awaiting confirmation or Closed, the overdue check moves the case to Escalated status and increases its escalation level by one step (Level 1: Area Supervisor, Level 2: Department Lead, Level 3: Operations Admin — all Sample roles). Every escalation records an immutable event in the audit log.

## ESC-1.2 Reopened Case Escalation
Last reviewed: 2026-10-10
Criteria: When a citizen reviews an "after" proof photo and selects "No, still broken", the case status changes to Reopened, immediately escalates by one level, and returns to the officer queue so a different inspection or repair attempt can occur.

## ESC-1.3 Proof of Fix Requirement Before Closure
Last reviewed: 2026-10-10
Criteria: Officers cannot close a case with a single click. They must upload an "after" photo that does not match the "before" photo hash. An AI visual comparison gives advice only (never auto-closes). The citizen then confirms whether the problem is actually fixed.

## ESC-1.4 Unconfirmed Closure After Waiting Period
Last reviewed: 2026-10-10
Criteria: If a case stays in Awaiting confirmation for 3 days (72 hours on the demo clock) with no citizen reply, an officer may close it as "unconfirmed" only by providing a written reason. The status page clearly displays that the closure was unconfirmed.
