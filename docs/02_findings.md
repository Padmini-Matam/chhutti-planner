# Findings

## Who was interviewed

Nine Stanley College students across 1st–4th year and 6 branches. Interviews were by phone or in person on 8 Dec; answers were recorded as a group summary.

## Assumptions

- **Current attendance figures — Fail.** Most of the 9 do not know their percentage and must ask each lecturer, so they cannot show or retrieve it.
- **Knowing university rules — Fail.** Most of the 9 said nobody reads the university or lab rules.
- **Timetable setup is acceptable — Not tested (warning sign).** No prototype was tried, but most said setup in apps takes too long; each class already shares one timetable image as its WhatsApp group display picture.
- **Students plan leave early — Not tested.** The group summary says leave decisions are guesses based on past absences, but does not say when decisions are made.
- **Specific-date forecasts beat skip counts — Not tested.** No prototype or comparison was tested.
- **Students use medical/OD rules — Pass.** Students pay the condonation fee, which at Stanley is granted on medical grounds.
- **Students need warnings about exam risk — Not tested (need suggested).** No sample plan was shown; the evidence only suggests the need.

## Top pain points (paraphrased)

- “We don’t know our current attendance percentage; we ask each lecturer.”
- “Leave decisions are guesses based on past absences.”
- “Timetable setup in apps takes too long.”
- “When short, we come on Sundays for make-up classes or pay the condonation fee.”
- “Teachers change or cancel classes without telling us.”

## Design changes for Chhutti

- Let students start without exact attendance numbers: offer estimate mode and a ready message asking the class in-charge for the figure.
- Support daily one-tap tracking from today forward (moved to post-MVP in the plan: without a server it needs browser storage; see the persistence decision in 03_plan.md).
- Make a shared class timetable a must-have; classes already share one timetable image.
- Let a student mark a class as cancelled.
- Show the condonation fee and Sunday make-up classes as the real cost of a risky leave plan.

## Discovered but out of scope for v1

Students raised live updates when teachers change, swap, or cancel classes. This needs teachers to adopt the tool, plus accounts and a server.

## Limitations

One college only; answers recorded as a group summary; no prototype tested yet.
