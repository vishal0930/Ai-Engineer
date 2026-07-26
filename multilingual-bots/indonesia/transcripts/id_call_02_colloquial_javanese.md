# Indonesia Transcript 02 — Colloquial Bahasa + Javanese Accent

**Date:** 2025-01-16  
**Duration:** 3m 55s  
**Market:** Indonesia  
**Sector:** Consumer Finance (installment reminder)  
**Language Register Detected:** Colloquial Bahasa Indonesia  
**Regional Accent:** Javanese-accented Indonesian (Solo/Yogyakarta)  
**Disposition:** PAYMENT ARRANGED  
**ASR Provider:** OpenAI Whisper-1 (id + en)  
**Accent WER Note:** Javanese accent — estimated WER ~11% (degraded vs Jakarta ~6%)

---

**Dika:** Halo! Ini Dika dari [Finance Co]. Bisa ngobrol sama Mas Budi sebentar?

**Caller:** Iya ini Budi. Eh, soal cicilan ya? Aku lagi susah nih sekarang.

**Dika:** Oke, nggak apa-apa Mas Budi, kita cari solusi bareng ya. Cicilan bulan ini berapa yang belum dibayar?

**Caller:** Iya satu bulan, Rp 1.200.000. Udah jatuh tempo kemarin.

**Dika:** Paham, Mas. Kalau belum kebayar hari ini, mulai besok ada denda 0,5% per hari dari Rp 1.200.000 — sekitar Rp 6.000 per hari. Tapi kita ada opsi lain — mau dengerin dulu?

*(KB retrieved: kb_product_005 — denda calculation, score: 0.83)*

**Caller:** Opsi apa tuh?

**Dika:** Bisa kita reschedule pembayaran, atau kalau ada sebagian yang bisa dibayar sekarang, kita tahan dulu dendanya. Kira-kira bisa bayar berapa hari ini, Mas?

**Caller:** Mmm... mungkin bisa setengahnya, Rp 600.000 dulu.

**Dika:** Oke bagus! Kalau Mas bayar Rp 600.000 hari ini, sisanya Rp 600.000 bisa kita jadwalkan 2 minggu lagi. Denda cuma dihitung dari sisa yang belum lunas. Mau gue buatkan jadwalnya?

**Caller:** Iya mau. Tapi gimana cara bayarnya?

**Dika:** Bisa transfer ke rekening BCA, Mandiri, atau BRI — nomor rekeningnya gue kirim ke WhatsApp Mas sekarang. Atau bisa juga bayar di Alfamart dan Indomaret pakai kode bayar.

**Caller:** Alfamart lebih gampang buat aku.

**Dika:** Siap! Kode bayar-nya gue generate sekarang dan langsung gue kirim ya. Berlaku 24 jam. Ada pertanyaan lain?

**Caller:** Nggak ada, makasih.

**Dika:** Sama-sama Mas Budi! Kalau ada kendala, langsung hubungi kami ya. Selamat siang!

---

**Javanese accent observations:**
- "tuh" instead of "itu" — correctly transcribed by Whisper
- "kebayar" (colloquial Javanese-influenced "bisa dibayar") — correctly transcribed
- "aku" instead of "saya" — detected as colloquial, bot matched with "gue" (Jakarta colloquial)
- Slight vowel flattening on "susah" — transcribed correctly
- ASR error observed: "jadwalkan" transcribed as "jadwal kan" (split) — minor, did not affect meaning

**Finance terms used naturally:**
- cicilan, jatuh tempo, denda, reschedule

**Register matching:**
- Caller used Javanese-influenced colloquial → bot matched colloquial Jakarta register ("gue", "nih", "ya")
- No unexpected formal register switches ✅
- No unexpected English switches ✅

**Disposition:** PAYMENT ARRANGED — partial payment Rp 600K today, Rp 600K in 2 weeks
