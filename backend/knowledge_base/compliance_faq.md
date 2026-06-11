# Compliance FAQ

## GDPR Compliance

Yes, ExampleCRM is fully GDPR-compliant. A Data Processing Agreement (DPA) is available upon request and is automatically included with all Enterprise contracts. Customer data is stored exclusively in data centers located in the European Union (Frankfurt, Germany, and Dublin, Ireland). Users may exercise their right to erasure ("right to be forgotten") by submitting a request through the Privacy section of account settings; data is permanently deleted within 30 days. Data portability under Article 20 is supported via the export functionality, which allows customers to download all contacts, deals, and activity logs in CSV or JSON format at any time.

## Certifications and Audits

ExampleCRM holds SOC 2 Type II certification, audited annually by an independent third party. The certification covers security, availability, and confidentiality trust service criteria. Our latest audit report is available to Enterprise customers under a non-disclosure agreement. We also undergo annual penetration testing by a certified external firm; a summary of findings is available on request. Compliance documentation, including our SOC 2 report and DPA, can be requested from the Security team at security@example.com.

## Data Encryption

All data is encrypted at rest using AES-256 encryption, managed through AWS Key Management Service with automatic key rotation. Data in transit is protected by TLS 1.3 across all subdomains and API endpoints. We enforce perfect forward secrecy (PFS) and support only strong cipher suites. Internal database backups are also encrypted using the same AES-256 standard. Customers using on-premise or hybrid deployment (Enterprise plan) receive their own encryption keys with optional HSM integration.

## Data Retention

Activity logs and audit trails are retained for 90 days on Standard and Professional plans and 365 days on Enterprise plans. Billing records, including invoices and payment history, are retained for 7 years to comply with tax and accounting regulations. Customer account data (contacts, deals, notes) is retained for the duration of the subscription plus 90 days post-cancellation, after which it is permanently purged. Deletion requests are processed within 30 days, and backup copies are purged within 90 days.

## HIPAA Compliance

HIPAA compliance is available exclusively on the Enterprise plan. This includes a signed Business Associate Agreement (BAA), audit logging of all PHI access, role-based access controls, and automatic session timeouts. Enterprise customers handling protected health information must enable HIPAA mode during onboarding. PHI is stored in isolated database instances and is never co-mingled with non-PHI data. ExampleCRM undergoes an annual HIPAA risk assessment, and a summary report is available to covered entities upon request.
