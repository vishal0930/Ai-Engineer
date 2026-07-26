# Philippines Transcript 02 — Objection + Escalation (Formal Tagalog)

**Date:** 2025-01-16  
**Duration:** 3m 38s  
**Market:** Philippines  
**Sector:** Life Insurance / Bancassurance  
**Language Register Detected:** Formal Tagalog → escalation in Tagalog  
**Disposition:** ESCALATED  
**ASR Provider:** OpenAI Whisper-1 (tl + en)

---

**Maya:** Magandang hapon po! Ako po si Maya mula sa [Bank] Insurance. Gusto ko pong ipagbigay-alam ang aming bagong life insurance na produkto. May ilang sandali po ba kayong mapagbibigyan?

**Caller:** Hmm... oo nga. Pero hindi ako interesado sa insurance. Nag-ipon na lang ako.

**Maya:** Naiintindihan ko po iyan. Ang pag-ipon ay isang mahalagang hakbang. Ang insurance po ay hindi kapalit ng ipon — ito ay proteksyon para hindi maubos ang inyong ipon kapag may hindi inaasahang mangyari, tulad ng pagkakasakit o aksidente. Hindi po ba nais ninyong panatilihing buo ang inyong ipon?

*(KB retrieved: kb_faq_001 — FAQ Pricing Objections, score: 0.79)*

**Caller:** Okay, punto mo. Pero ang mga insurance kumpanya ay kilala sa hindi pagbabayad ng claims. Hindi ko kaya 'yun.

**Maya:** Razbonable po ang pag-aalala ninyo — mayroon talagang ganyang mga kaso sa ibang kumpanya. Sa amin, ang claims approval rate ay naka-publish sa aming website, at ang mga claims ay pinoproseso sa loob ng 10 araw ng trabaho. Ibibigay ko rin po sa inyo ang direktang numero ng aming claims department.

*(KB returned score 0.38 — below threshold. Fallback triggered.)*

**Maya:** Para sa mas detalyadong impormasyon tungkol sa aming claims track record, mas mainam pong makipag-usap sa aming senior advisor na may access sa lahat ng datos. Gusto po ba ninyong i-connect kayo sa kaniya?

**Caller:** Oo sige, gusto ko ng mas mataas na tao na makausap.

**Maya:** Walang problema po. Iko-connect na po kita sa aming senior advisor agad-agad. Huwag na kayong mag-alala — hindi na kayo kailangang ulitin ang lahat ng aming napag-usapan, ipapadala ko na po ang buod ng ating pag-uusap.

*(Escalation trigger detected: "mas mataas na tao" — escalated within turn 2 of trigger)*

---

**Escalation event:**
```json
{
  "call_id": "ph-test-002",
  "market": "ph",
  "language_register": "formal_tagalog",
  "disposition": "escalate",
  "trigger_phrase": "mas mataas na tao na makausap",
  "summary": "Caller objected to insurance concept (prefers savings). Claims trust objection. Requested senior agent.",
  "timestamp": "2025-01-16T14:38:22Z"
}
```

**Code-switching observations:**
- Caller used formal Tagalog throughout
- Bot maintained formal register with "po/opo" consistently
- No unexpected English-only responses
- One fallback triggered (claims track record — no KB data above threshold)
- Escalation delivered fully in Tagalog matching caller's register ✅

**Disposition:** ESCALATED — escalation message in Tagalog, no register mismatch
