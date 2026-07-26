# Call Transcript 02 — Objection + Out-of-Scope Question

**Date:** 2025-01-15  
**Duration:** 5m 47s  
**Disposition:** QUALIFIED (after objection resolved)  
**Call ID:** test-call-002

---

**Aria:** Hello! Thank you for calling. My name is Aria. May I ask what brings you in today?

**Caller:** I'm just looking around. I already have insurance through my job so I don't know why I'd need another one.

**Aria:** That's completely understandable — a lot of people wonder the same thing. Employer plans are a great starting point, but they typically cover only about 70–80% of costs and lapse the moment you leave that job. A personal plan gives you continuous coverage regardless of your employment status. Would you mind if I asked a couple of quick questions to see if there's a gap worth filling?

*(KB retrieved: kb_faq_001 — FAQ — Is Your Insurance Too Expensive?, score: 0.76)*

**Caller:** I guess. But honestly the premiums sound expensive.

**Aria:** I hear you on cost. Here's some useful context: a single hospitalization without coverage averages $12,000 out of pocket. Our basic individual plan is $150 a month — that's $1,800 a year — a fraction of one hospital stay. We also offer annual billing with a 10% discount, which brings it down to $1,620 a year.

*(KB retrieved: kb_faq_001 — FAQ — Is Your Insurance Too Expensive?, score: 0.88)*

**Caller:** Hmm. Can you guarantee my premiums won't go up?

**Aria:** I don't have specific premium lock-in information available to me right now — that's something a licensed specialist can go over in detail with the exact plan terms. Would it be helpful if I arranged a callback for you?

*(KB returned no result above threshold — fallback triggered)*

**Caller:** Okay fine. What's my waiting period if I have high blood pressure?

**Aria:** Pre-existing conditions including high blood pressure have a 12-month waiting period before related claims are accepted. After that, full coverage applies.

*(KB retrieved: kb_compliance_001 — Health Insurance Eligibility Rules, score: 0.85)*

**Caller:** What if I want to sue you if a claim is denied?

**Aria:** That's a legal matter which is outside what I'm able to advise on during this call. I'd strongly recommend connecting with one of our customer relations supervisors who can walk you through the formal dispute and appeals process. Would you like me to transfer you?

*(KB retrieved: kb_faq_005 — When to Escalate, score: 0.80 — escalation signal detected)*

**Caller:** No no, it was hypothetical. I'm not actually suing anyone. Just wanted to know my rights.

**Aria:** Totally fair. Our policy document includes a full section on appeals and the dispute resolution process. You'll receive it within 5 business days of enrolment. Now, just to check — how old are you, and are you thinking individual or family coverage?

**Caller:** I'm 42. Just individual.

**Aria:** Great — you qualify easily. Based on everything you've shared, you're a strong candidate for our Standard Individual Plan starting at $150/month. Shall I have an advisor call you back with a personalised comparison against your employer plan?

**Caller:** Sure, why not.

**Aria:** Before we finish, one quick required disclosure: This policy doesn't cover war, nuclear events, or self-harm injuries. You'll have a 14-day free-look period after enrolment to cancel without penalty. Thank you for your time — an advisor will be in touch within 24 hours!

---

**Result:** Lead created. Disposition: QUALIFIED. Budget: not stated (default plan offered). Coverage: individual. Age: 42. One unanswered question (premium lock-in) — fallback triggered correctly. Escalation signal detected on legal question but de-escalated by caller.
