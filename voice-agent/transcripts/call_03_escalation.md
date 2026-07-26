# Call Transcript 03 — Escalation Request + Conflicting Details

**Date:** 2025-01-15  
**Duration:** 3m 14s  
**Disposition:** ESCALATED  
**Call ID:** test-call-003

---

**Aria:** Hello! Thank you for calling. My name is Aria. How can I help you today?

**Caller:** Yeah I need to talk to a real person. I've been trying to get a claim sorted for two weeks and nobody has helped me.

**Aria:** I'm really sorry to hear that — two weeks is far too long and I completely understand your frustration. Let me connect you with one of our specialist advisors right now who can take ownership of this and resolve it for you.

*(Escalation trigger detected: "real person" — escalation within turn 1)*

**Caller:** Finally. But wait — can you at least tell me what the claims process is?

**Aria:** Of course. You can submit your claim through our app or by calling the claims hotline. You'll need your policy number and itemised bills. Claims are processed within 10 business days, and reimbursements go directly to your registered bank account. Cashless settlement is available at network hospitals.

*(KB retrieved: kb_faq_003 — How Do I File a Claim?, score: 0.84)*

**Caller:** I submitted everything three weeks ago and I'm still waiting. My policy number is 123-45-6789 and — actually never mind the policy number.

**Aria:** Understood — and I won't record any sensitive details from this call. What I will do is pass along a summary of your concern to the advisor, so you don't have to repeat yourself. They will be with you shortly.

*(PII self-redaction triggered — policy number not logged)*

**Caller:** Good. Also I'm confused — I thought I had family coverage but my wife's claim was denied. Did I get individual coverage by mistake?

**Aria:** That's definitely something the advisor can clarify straight away by pulling up your account. Coverage type discrepancies are exactly the kind of situation where having a specialist look at the details makes all the difference.

**Aria:** I'm escalating your call now and a senior advisor will join the line within 30 seconds. Your concern has been noted: outstanding claim submission, possible coverage type mismatch, and two-week delay. Thank you for your patience.

---

**Escalation event fired:**
```json
{
  "call_id": "test-call-003",
  "caller_number": "***MASKED***",
  "qualification_status": "escalate",
  "summary": "Caller frustrated with 2-week claim delay. Possible coverage type mismatch (individual vs family). Escalation trigger: 'real person'.",
  "timestamp": "2025-01-15T09:14:33Z"
}
```

**Result:** Disposition: ESCALATED. Escalation webhook fired. No lead created. Conflicting coverage type details deferred to human agent appropriately. Bot did not fabricate claim status or policy details.
