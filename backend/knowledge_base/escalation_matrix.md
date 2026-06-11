# Escalation Matrix

## P0 — Critical

A P0 incident is declared when the CRM is completely unavailable (system down), a data breach is confirmed or suspected, or production data has been lost or corrupted. The support team responds immediately (within 15 minutes of detection or report), 24/7/365. The VP of Engineering and the Director of Security are notified within 15 minutes by phone and PagerDuty alert. A cross-functional incident response team is assembled, and a written incident report is delivered to the customer within 4 hours. Updates are provided every 60 minutes until the incident is resolved.

## P1 — High

P1 covers major feature outages (e.g., reporting engine, API, or email sync completely down), a confirmed SLA breach, or a security vulnerability that has been identified but not yet exploited. Initial response occurs within 1 hour during business hours. The support manager is notified within 2 hours if the issue is not resolved. The customer's account manager is looped in to provide proactive communication. P1 incidents are reviewed in the weekly leadership standup, and a post-mortem is required within 5 business days.

## P2 — Medium

P2 includes minor bugs that affect a single feature or a subset of users, feature requests, and performance issues that do not prevent core CRM usage. Initial response is provided within 4 business hours. The team lead of the relevant engineering squad is notified if the issue requires a code change or configuration update. P2 tickets are triaged in the next sprint planning session. Customers receive a status update at least once every 3 business days until the issue is resolved or the feature request is scheduled.

## P3 — Low

P3 encompasses general inquiries, documentation corrections, how-to questions, and enhancement suggestions that have no immediate impact on system functionality. Initial response occurs within 24 business hours. P3 tickets are handled by the first-line support team. No automatic notifications to management or engineering are triggered. Customers may convert a P3 to a higher priority by providing additional context demonstrating business impact, subject to supervisor approval.

## Special Escalation Rules

Certain situations trigger mandatory escalation regardless of the assigned priority. Public social media posts or forum threads criticizing the platform must be escalated to the VP of Marketing within 2 hours, who coordinates a public response. Any mention of legal action, subpoenas, or regulatory complaints must be escalated to the Legal team within 1 hour, and all related communications are routed through Legal thereafter. VIP customer issues — defined as accounts with annual contract value over $100,000 — are automatically flagged and escalated to the Director of Customer Success, who provides concierge-level handling until resolution.
