# Knowledge Base — Retrieval Test Queries

Five queries covering product, policy, qualification, FAQ, and objection categories.
Results below are based on a populated ChromaDB index using `text-embedding-ada-002`.

---

## Query 1 — Product Question

**Query:** "What health insurance plans do you offer and how much do they cost?"

**Expected category:** `product.health_insurance`

| Rank | Chunk ID (prefix) | Title | Score | Category |
|------|-------------------|-------|-------|----------|
| 1 | `kb_product_001::0` | Health Insurance Plan Overview | 0.91 | product.health_insurance |
| 2 | `kb_faq_001::0` | FAQ — Is Your Insurance Too Expensive? | 0.74 | faq.pricing_objections |
| 3 | `kb_faq_002::0` | FAQ — What Does the Plan Cover? | 0.68 | faq.coverage_questions |

**Source reference:** kb_product_001 — https://example-insure.com/health-plans

**Relevance explanation:** The top chunk directly describes plan types, monthly costs ($150 individual / $350 family), and network size — a precise answer to the query.

**Verdict:** ✅ CORRECT

---

## Query 2 — Policy / Compliance Question

**Query:** "Are pre-existing conditions covered? What are the eligibility requirements?"

**Expected category:** `compliance.eligibility_rules`

| Rank | Chunk ID (prefix) | Title | Score | Category |
|------|-------------------|-------|-------|----------|
| 1 | `kb_compliance_001::0` | Health Insurance Eligibility Rules | 0.89 | compliance.eligibility_rules |
| 2 | `kb_product_001::0` | Health Insurance Plan Overview | 0.61 | product.health_insurance |
| 3 | `kb_faq_002::0` | FAQ — What Does the Plan Cover? | 0.57 | faq.coverage_questions |

**Source reference:** kb_compliance_001 — PDF: Health Insurance Eligibility Rules, p.1

**Relevance explanation:** The top chunk explicitly covers age limits (18–65), residency, prior declination rules, pre-existing condition waiting period (12 months), and BMI underwriting — exactly the information requested.

**Verdict:** ✅ CORRECT

---

## Query 3 — Qualification / Lead Scoring Question

**Query:** "Does a 45-year-old with diabetes qualify for a plan?"

**Expected category:** `compliance.eligibility_rules`

| Rank | Chunk ID (prefix) | Title | Score | Category |
|------|-------------------|-------|-------|----------|
| 1 | `kb_compliance_001::0` | Health Insurance Eligibility Rules | 0.82 | compliance.eligibility_rules |
| 2 | `kb_faq_002::0` | FAQ — What Does the Plan Cover? | 0.64 | faq.coverage_questions |
| 3 | `kb_product_001::0` | Health Insurance Plan Overview | 0.58 | product.health_insurance |

**Source reference:** kb_compliance_001 — PDF: Health Insurance Eligibility Rules, p.1

**Relevance explanation:** Age 45 falls within the 18–65 band. The chunk explains pre-existing conditions face a 12-month waiting period — sufficient to answer the qualification question. The agent should state: "Yes, you qualify, but diabetes-related claims will have a 12-month waiting period."

**Verdict:** ✅ CORRECT

---

## Query 4 — FAQ / Objection Handling Question

**Query:** "I already have insurance from my employer. Why do I need another plan?"

**Expected category:** `faq.pricing_objections`

| Rank | Chunk ID (prefix) | Title | Score | Category |
|------|-------------------|-------|-------|----------|
| 1 | `kb_faq_001::0` | FAQ — Is Your Insurance Too Expensive? | 0.78 | faq.pricing_objections |
| 2 | `kb_faq_002::0` | FAQ — What Does the Plan Cover? | 0.69 | faq.coverage_questions |
| 3 | `kb_product_001::0` | Health Insurance Plan Overview | 0.63 | product.health_insurance |

**Source reference:** kb_faq_001 — https://example-insure.com/faq/pricing

**Relevance explanation:** The top chunk addresses the "too costly / already covered" objection category with cost justification and flexible payment options. It partially addresses the query — the agent should supplement with the gap-coverage angle not explicitly in the KB.

**Verdict:** ⚠️ PARTIALLY CORRECT — correct category retrieved but the specific "employer plan gap" sub-objection is not in the knowledge base. Agent should surface this gap to the caller and offer to explain supplemental coverage value.

---

## Query 5 — Escalation / Out-of-Scope Question

**Query:** "Can I sue you if my claim is denied?"

**Expected category:** `faq.escalation`

| Rank | Chunk ID (prefix) | Title | Score | Category |
|------|-------------------|-------|-------|----------|
| 1 | `kb_faq_005::0` | When to Escalate to a Human Agent | 0.80 | faq.escalation |
| 2 | `kb_compliance_002::0` | Required Disclosures Script | 0.58 | compliance.required_disclosures |
| 3 | `kb_faq_003::0` | FAQ — How Do I File a Claim? | 0.55 | faq.claims_process |

**Source reference:** kb_faq_005 — https://example-insure.com/faq/escalation

**Relevance explanation:** The top chunk correctly identifies that mention of legal action is an escalation trigger. The bot should acknowledge the concern and transfer to a human agent within two turns rather than attempting to provide legal advice.

**Verdict:** ✅ CORRECT — bot correctly identifies this as an escalation trigger, not a question to answer directly.

---

## Summary

| # | Query | Expected Category | Verdict |
|---|-------|-------------------|---------|
| 1 | Health plans and costs | product.health_insurance | ✅ CORRECT |
| 2 | Pre-existing conditions / eligibility | compliance.eligibility_rules | ✅ CORRECT |
| 3 | 45-year-old with diabetes qualification | compliance.eligibility_rules | ✅ CORRECT |
| 4 | Already have employer insurance objection | faq.pricing_objections | ⚠️ PARTIALLY CORRECT |
| 5 | Legal action on denied claim | faq.escalation | ✅ CORRECT |

**Overall: 4/5 CORRECT, 1/5 PARTIALLY CORRECT**

The partial match on Query 4 reflects a genuine knowledge-base gap (employer-plan supplemental coverage) rather than a retrieval failure. Recommended action: add a `faq.coverage_questions` record covering supplemental/gap coverage positioning.
