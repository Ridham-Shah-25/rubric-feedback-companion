# Weakness plan (you fill this in)

Each excerpt is a 300–500 word extract from a synthetic MSc CS project report.
Pick 1–3 weaknesses per excerpt from the menu (or add your own). Claude writes
the excerpts to this spec and builds `ground_truth.json` from it.

Rules of thumb:
- Spread across all 4 criteria; each weakness used at least once, most used ~2x.
- One excerpt should be a **strong control** with no planted weakness
  (tests whether the model invents problems).
- Make each weakness **visible in the text** — something a marker could quote.
- Vary the project topic so the model can't pattern-match (ML, web app,
  security, HCI, systems, NLP...).

## Menu

| ID | Criterion | Weakness | What it looks like in the text |
|---|---|---|---|
| K1 | knowledge | Thin / outdated related work | Cites 2–3 old sources, ignores obvious recent work |
| K2 | knowledge | Summarises literature without positioning | "X did A. Y did B. Z did C." — never says how this project differs |
| K3 | knowledge | Misused terminology | e.g. calls precision "accuracy", or "AI" for a rules engine |
| K4 | knowledge | Factual error about a core concept | e.g. claims k-means needs labelled data |
| I1 | intellectual | Vague, untestable aim | "The aim is to explore how AI can improve education" |
| I2 | intellectual | No baseline / comparison | Reports 91% with nothing to compare against |
| I3 | intellectual | Evaluation on training data (leakage) | Tests on the same data used to train/tune |
| I4 | intellectual | Conclusion not supported by results | Small or mixed results → "clearly demonstrates" |
| I5 | intellectual | Method not justified vs alternatives | "We used a transformer" — no reason given |
| P1 | practical | Claims without testing | "The system is robust" — no tests reported |
| P2 | practical | Unjustified technology / architecture choice | Picks a microservice stack for a single-user tool, no rationale |
| P3 | practical | Data processing flaw | Drops all rows with missing values without checking bias |
| P4 | practical | Tiny / unrepresentative user study | 3 friends, then generalises to all users |
| G1 | professional | No limitations or future work | Ends on success with no critical reflection |
| G2 | professional | Ethics / data protection ignored | Scrapes personal data or user study with no consent mentioned |
| G3 | professional | Poor structure / informal style | Chatty tone, results mixed into method, no signposting |

## Topic ideas

Pick any, or use your own. Typical MSc CS project areas:

| Area | Example topics |
|---|---|
| Machine learning | Phishing email classifier · Predicting hospital readmissions · Credit-card fraud detection |
| NLP / LLMs | Sentiment analysis of product reviews · LLM chatbot for university FAQs · Summarising legal documents |
| Web / mobile | Student timetable planner web app · Food-waste sharing app · Volunteer scheduling platform |
| HCI | Accessibility of a mobile banking app · VR interface for museum tours · Usability of a smart-home dashboard |
| Security | Browser extension that detects phishing pages · Password-strength meter evaluation · Anomaly detection in network logs |
| Systems / data | Load-balancing simulation for edge servers · Caching strategy for a REST API · Data pipeline for IoT sensor readings |
| Recommender / data mining | Book recommender for a library · Customer segmentation with clustering · Music playlist generator |

Tip: also vary **which section** of the report each excerpt is from
(introduction, literature review, methodology, implementation, evaluation,
conclusion). Some weaknesses only show up in certain sections, e.g. I3
(training-data leakage) in evaluation, K2 (summarising without positioning)
in the literature review.

## Your plan

| # | Topic | Weaknesses (IDs) | Notes |
|---|---|---|---|
| 01 | Predicting hospital readmissions | I1, P3 | Aims + data preparation |
| 02 | Food-waste sharing app | P1, G3 | Implementation and testing |
| 03 | LLM chatbot for university FAQs | K1, P2 | Background + architecture |
| 04 | AI agent for tracking job applications | P4, I4 | Evaluation + conclusion |
| 05 | Password-strength meter evaluation | K3, I5 | Methodology + results |
| 06 | Music playlist generator | K4, I3 | Method + evaluation |
| 07 | Caching strategy for a REST API | P1, P4 | Evaluation (P4 = unrepresentative benchmark workload) |
| 08 | Usability of a smart-home dashboard | K2, G1, I5 | Literature review + method + conclusion |
| 09 | Browser extension that detects phishing pages | I2, G2 | Implementation + evaluation |
| 10 | Credit-card fraud detection | (control: none) | Evaluation |

Coverage: all 16 weaknesses used at least once; 19 planted in total.
Rows 03, 06, 09 adjusted (2026-12-01) so every weakness is covered.
