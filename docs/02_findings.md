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


## Validate: student testing of v1.1.0 (23 Dec 2026)

Three students tried the live app on their own phones and laptops: CSE 5th semester, AI&DS 4th semester and AI&ML 2nd semester (recorded without names).

| # | What students said | What it showed | Action |
|---|---|---|---|
| V1 | Typing the whole week's timetable takes too long; asked to upload an Excel sheet or a photo | Manual entry is the biggest setup cost | P14b: Excel/CSV upload with a template. Photo reading rejected for now: unreliable, and it would mean sending the image to an outside service, breaking the privacy promise |
| V2 | Should all 70 students in a class type the same timetable? | "Share with classmates" / "Import class timetable" already existed but nobody found it | P14a: import/share shown first on the Timetable step and mentioned on Welcome |
| V3 | No Submit/Next button after setup step 1 | The stepper was only a visual guide (a gap the P12 build had noted) | P14a: working Next/Back buttons, progress shown, Done goes to Overview |
| V4 | How do I know my data is stored, and how do I change it? | Nothing is stored by design, but the app didn't explain the backup file clearly | P14a: clear copy; backup card at the end of setup; "change anything in Setup at any time" |
| V5 | There's no field for my name | Deliberate (no personal data), but unexplained | P14a: "No name or account needed" |
| V6 | Is it only for Stanley? | Custom college rules already existed ("My college's rules") but Welcome didn't say so | P14a: Welcome says it works with your college's own rules and points to custom entry |

**Outcome:** all three said they would use it, and called out privacy as a reason: *"having it private is super… We all will definitely use it."* Assumption A7 (students need this) moves from Not tested to **Pass** for this group. Remaining risk: setup effort, addressed by V1–V3.