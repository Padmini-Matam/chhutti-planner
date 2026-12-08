# Understand

## Problem

Indian college students can be barred from exams if attendance falls below 75%, counted per subject or across all subjects depending on the university. Most attendance apps estimate how many classes a student can skip, but do not plan actual leave dates against a real timetable and university-specific rules. Chhutti will help students plan leave while showing the attendance impact for each subject.

## User personas

- **Aarav, hostel student:** 2nd year, Computer Science, 6 subjects including 2 labs, at a JNTU-affiliated college with a per-subject 75% rule. He wants to travel home from 20–27 Dec 2026 for his cousin’s wedding and needs to see which classes he would miss.
- **Meera, day scholar:** 3rd year, Mechanical Engineering, 7 subjects including 2 labs, at Stanley College of Engineering and Technology for Women (autonomous, Osmania University). Attendance is counted across all subjects, a lab counts as 3 periods, and the portal shows only her total attendance. She missed classes for 6 days, 3–8 Nov 2026, due to illness and has a medical certificate.

## Classmate interview questions

1. The last time you tracked attendance, how did you record it for each subject?
2. The last time you considered missing classes or travelling home, when did you decide and what did you check?
3. The last time you checked your university’s attendance rules, where did you find them, including lab rules?
4. The last time you worried about exam eligibility, what happened and what did you do?
5. The last time you planned leave, how did you find which classes fell on those dates?
6. The last time you entered a timetable into an app or site, how many minutes did setup take?
7. Do you know your current attendance percentage per subject or overall? How did you last check it?
8. The last time illness or on-duty leave affected attendance, what proof or approval did you use?

## Assumptions to validate

| Assumption | How to test it | Pass if |
| --- | --- | --- |
| Students can get their current attendance figures, per subject or total. | Interview classmates and ask them to show how they currently get their attendance figures. | At least 5 of 8 classmates can show or retrieve current attendance figures. |
| Students know the rules that apply to their course and university. | Ask interviewees to explain the rules and compare their answers with official guidance. | At least 5 of 8 can identify an official source for their rules. |
| Entering a timetable is acceptable if it produces a useful leave plan. | Show a simple prototype and observe whether classmates enter a sample timetable. | At least 5 of 8 enter a sample timetable within 10 minutes. |
| Students plan festival travel or other leave early enough to use a planner. | Ask about their last planned absence and when they made the decision. | At least 4 of 8 planned leave at least one week ahead. |
| A forecast for specific leave dates is more useful than a simple skip count. | Compare both formats in interviews and ask which they would act on. | At least 5 of 8 choose the specific-date forecast. |
| Students will use medical or on-duty leave rules if those rules are represented clearly. | Ask students with relevant experience to walk through a sample case. | At least 3 of 8 have used or would rely on medical/OD rules. |
| Students need a clear warning when a planned leave risks exam eligibility. | Test sample plans with classmates and ask what action they would take. | At least 5 of 8 can identify a risky subject and the next action. |

## University rules

| University | Theory minimum % | Lab minimum % | Per subject or aggregate | Lab hours weighted | Condonation band | Medical/OD minimum % | Rounding | Exam cutoff date | Source (official link) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Stanley College (Autonomous, OU), 2023–24 regs | 75 | Same as theory (no separate rule) | Aggregate per semester | Yes: a lab counts as 3 periods (confirmed by a 2026 graduate) | 65–75%, medical grounds, ₹2000 fee | 65% with medical certificate; OD absences removed from the total (max 4 weeks per semester, prior permission) | Not stated | Per college almanac | https://www.stanley.edu.in/_files/ugd/d15c6e_70850352057e42f1b20071753139de4f.pdf |

**Notes from a 2026 Stanley graduate (admitted 2022, so the 2021–22 regulations applied):** the college portal shows only total attendance, not per subject. Teachers sometimes check shortages informally before exams. Current students (admitted 2023 or later) follow the 2023–24 regulations above.

## Interview log

| Date | Classmate (initials) | Year/Branch | Key answers | Assumptions affected |
| --- | --- | --- | --- | --- |
| 8 Dec | Student 1 | 4th yr AI&DS | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 2 | 4th yr IT | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 3 | 4th yr CSE | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 4 | 3rd yr AI&ML | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 5 | 3rd yr EEE | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 6 | 1st/2nd yr | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 7 | 1st/2nd yr | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 8 | 1st/2nd yr | Recorded as a group summary, see 02_findings.md | — |
| 8 Dec | Student 9 | 1st/2nd yr | Recorded as a group summary, see 02_findings.md | — |

Interviews were done by phone or in person on 8 Dec. Answers were not recorded per person; findings describe what most of the 9 said. Next round: record answers per person and include students from other colleges.

