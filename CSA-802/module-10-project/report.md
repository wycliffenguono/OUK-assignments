---
title: "Module 10: Cloud Security Governance Framework"
---

# 1. Purpose

This document sets out a security governance framework for a medium-sized company moving its systems to the cloud (AWS, Azure or Google Cloud). The company keeps sensitive customer data and must follow GDPR, HIPAA and CCPA. The framework covers risk assessment, policies, roles and compliance.

# 2. Scope and Assumptions

- About 250 employees, 20,000 customer records, and a mix of web apps and internal tools.
- The company chooses one main cloud provider per workload and uses managed services (databases, storage, logging).
- Some systems hold health data (HIPAA), and many customers are in the EU (GDPR) or California (CCPA).
- The company has a small IT team of 6 people.

# 3. Risk Assessment

Risks are rated by likelihood and impact (High, Medium, Low). The company reviews this list every quarter and after any major change.

## 3.1 Technical risks

| Risk | Example | Likelihood | Impact | Treatment |
| --- | --- | --- | --- | --- |
| Cloud misconfiguration | Public storage bucket, open database port | High | High | Use infrastructure as code, enable provider config scanners, require review before deploy |
| Weak access control | Shared admin accounts, no MFA | High | High | Enable MFA everywhere, use SSO, least privilege roles |
| Unencrypted data | Backups without encryption | Medium | High | Encrypt data at rest and in transit by default |
| Missing logging | No audit trail for admin actions | Medium | Medium | Turn on cloud audit logs and central logging |
| Insecure APIs | Keys in source code, no rate limits | Medium | High | Secret manager, key rotation, API gateway rate limits |
| Weak backup | No tested restore | Medium | High | Daily backups, test restore every quarter |

## 3.2 Human-factor risks

| Risk | Example | Likelihood | Impact | Treatment |
| --- | --- | --- | --- | --- |
| Phishing | Fake cloud login email | High | High | Training every 6 months, phishing simulation, MFA |
| Insider threat | Employee copies customer data | Medium | High | Least privilege, access reviews, logging of data exports |
| Shadow IT | Team opens new cloud account | Medium | Medium | Cloud account request process, monthly cloud inventory check |
| Accidental deletion | Admin deletes production data | Medium | High | Deletion protection, backups, two-person approval for destructive actions |

## 3.3 Third-party risks

| Risk | Example | Likelihood | Impact | Treatment |
| --- | --- | --- | --- | --- |
| Vendor data breach | SaaS tool stores customer data | Medium | High | Security review before sign-up, data processing agreement, limit data shared |
| Vendor outage | Payment or email provider down | Medium | Medium | Status monitoring, fallback plan, exit plan |
| API key leak | Partner key exposed | Medium | High | Scoped keys, rotation schedule, monitoring of unusual use |

# 4. Security Policies and Procedures

## 4.1 Data protection

- Classify data as Public, Internal, Confidential and Restricted.
- Keep Restricted data (health data, full customer profiles) in approved systems only.
- Collect only data the business needs.
- Delete customer data within 30 days of a valid deletion request.

## 4.2 Access control

- Use single sign-on with MFA for all staff accounts.
- Require admin access only when needed, approved by the security lead, and time-limited.
- Review user roles every 3 months and remove access when staff leave within 24 hours.
- Use separate cloud accounts for development, testing and production.

## 4.3 Encryption

- Encrypt all data at rest using cloud-managed keys; use customer-managed keys for Restricted data.
- Enforce TLS 1.2 or higher for all traffic.
- Never store secrets in code. Use a secret manager and rotate keys every 90 days.

## 4.4 Incident response

1. Detect: alerts from cloud monitoring and staff reports.
2. Triage: security lead rates severity within 1 hour.
3. Contain: remove access, isolate affected systems.
4. Recover: restore from clean backups.
5. Report: tell management and affected users; notify regulators within 72 hours for GDPR and without unreasonable delay for HIPAA.
6. Review: write a short post-incident report within 5 working days.

## 4.5 Change management

- All cloud infrastructure changes go through code review.
- Production changes need approval from another team member.
- Run automated checks for public storage, open ports and missing encryption before deploy.

## 4.6 Backup and recovery

- Back up critical databases daily and keep copies for 30 days.
- Test restore quarterly.
- Keep recovery time goal under 4 hours for critical systems.

# 5. Governance Structure

| Role | Responsibility |
| --- | --- |
| CISO (can be part-time) | Owns the security program, reports to management, approves policies |
| Cloud Security Engineer | Sets up cloud controls, monitoring, encryption, identity, responds to incidents |
| Compliance Officer | Tracks GDPR, HIPAA and CCPA duties, runs audits, handles data requests |
| IT Operations Lead | Runs day-to-day cloud use, backups and patches |
| Department Managers | Make sure staff follow policies and complete training |
| All Staff | Complete training, report incidents, protect accounts |

## Oversight and monitoring

- Security steering group meets monthly: CISO, Compliance Officer, IT Operations Lead.
- A risk dashboard tracks open risks, failed scans, open incidents and training completion.
- Internal audit every year and a third-party review every two years.
- A simple whistleblowing channel reports suspected insider actions.

# 6. Compliance and Legal Considerations

## 6.1 GDPR (EU customers)

- Record what personal data is held and why (data inventory).
- Have a legal basis for processing, usually consent or contract.
- Data processing agreements with all vendors.
- Support rights: access, correction, deletion, data export.
- Report data breaches within 72 hours.
- Store EU data in EU regions where possible.

## 6.2 HIPAA (US health data)

- Sign business associate agreements with cloud providers and vendors that touch health data.
- Restrict access to health data to staff who need it.
- Keep audit logs of access for at least 6 years.
- Encrypt health data at rest and in transit.
- Have a written breach notification procedure.

## 6.3 CCPA (California residents)

- Tell users what data is collected and how it is used.
- Give users a way to opt out of sale or sharing of personal data.
- Allow deletion and correction requests.
- Verify identity before acting on a request.

## 6.4 Audits and monitoring

- Monthly automated compliance scan of cloud accounts.
- Quarterly access review and data inventory update.
- Annual internal audit and policy review.
- Keep audit evidence for at least 6 years where HIPAA applies.

# 7. Implementation Plan

| Phase | Time | Work |
| --- | --- | --- |
| 1. Baseline | Weeks 1 to 4 | Inventory cloud accounts and data, enable MFA and audit logs, fix public storage and open ports |
| 2. Controls | Weeks 5 to 10 | Set up SSO, secret manager, encryption with managed keys, backup and restore tests |
| 3. Policies | Weeks 8 to 12 | Publish policies, train staff, set up incident response plan and contacts |
| 4. Monitoring | Weeks 10 to 14 | Build risk dashboard, start monthly scans and quarterly access reviews |
| 5. Audit | Month 4 onward | Run first internal audit, review risks quarterly, adjust framework |

# 8. Conclusion

The framework gives the company a clear way to move to the cloud without losing control of customer data. Most actions are low cost: MFA, SSO, encryption, logging, backups and simple written policies. Regular reviews keep the framework useful as the company and regulations change.
