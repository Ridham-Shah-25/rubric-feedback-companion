# Prompt library

One YAML file per audience, each with:
- `name`
- `output_schema`: the pydantic model in `src/rfc/schemas.py` the reply must match
- `system`: role, tone and rules
- `user`: the task, with `{placeholders}` filled in by `src/rfc/prompts.py`

Files:
- `staff_criterion.yaml`: draft feedback for ONE rubric criterion (for markers)
- `student_coach.yaml`: turn feedback into an action plan (for students)

## Placeholders you can use

Write them exactly like this, with curly braces. `prompts.py` fills them in.
To include a literal `{` or `}` (e.g. a JSON example), double it: `{{` `}}`.

**staff_criterion.yaml**

| Placeholder | What gets inserted |
|---|---|
| `{criterion_id}` | e.g. `intellectual` (the model must echo this in `criterion`) |
| `{criterion_name}` | e.g. `Intellectual Skills` |
| `{criterion_description}` | King's one-line description of the criterion |
| `{criterion_includes}` | King's bullet list of what the criterion covers |
| `{cs_focus}` | Our note on what the criterion means for a CS project |
| `{band_descriptors}` | Every band for this criterion, verbatim, one per line, e.g. `B (Merit, 60-69; steps 68, 65, 62): Takes a critical approach...` |
| `{template_guidance}` | The per-criterion guidance from `feedback_template.yaml` (strength / issue / feed-forward) |
| `{excerpt}` | The student's text |

**student_coach.yaml**

| Placeholder | What gets inserted |
|---|---|
| `{feedback}` | The marker-approved feedback for all criteria, as plain text |
| `{criteria_list}` | The 4 criterion ids and names, one per line |

## Checklist: what a good prompt here must do

Tick each one when your prompt does it. These rules are your answer to
"how did you design the prompts?", so make sure you can explain why each is there.

**staff_criterion.yaml**
- [ ] **Role and audience:** you are drafting feedback *for a marker to edit*, not final feedback.
- [ ] **Tone:** precise, evidence-led, constructive; no praise or criticism without evidence.
- [ ] **Judge against King's wording:** compare the excerpt to the band descriptors provided, not to your own idea of quality.
- [ ] **Only this criterion:** don't comment on things that belong to the other three.
- [ ] **Only what's visible:** it's an excerpt, not the whole report; don't assume missing sections are missing from the project. Lower `confidence` when evidence is thin.
- [ ] **Verbatim quotes:** every strength and improvement must include a short, *contiguous*, word-for-word quote from the excerpt. No paraphrase, no ellipses (`...`), no stitching two parts together. (The grounding check will reject these.)
- [ ] **Band + step:** `suggested_band` must be one of the band ids; `suggested_step` must be one of that band's steps.
- [ ] **It's a suggestion:** say the marker sets the final mark (so the model doesn't phrase things as a verdict).
- [ ] **Feed-forward:** each action is concrete and doable ("add a majority-class baseline"), not generic ("improve evaluation").
- [ ] **Don't invent problems:** if the work is strong on this criterion, say so; improvements can be minor.
- [ ] **Output:** JSON only, matching the schema; use the given `{criterion_id}`.

**student_coach.yaml**
- [ ] **Role and audience:** a supportive coach talking to the student directly ("you").
- [ ] **Tone:** encouraging and action-focused, but honest; no false reassurance.
- [ ] **Only from the feedback:** don't add new criticisms that aren't in `{feedback}`.
- [ ] **Prioritise:** most important first (what would most raise the mark), max 5.
- [ ] **Each priority:** plain-language issue, which criterion, why it matters, one concrete action.
- [ ] **Supervisor questions:** specific questions the student can take to their next meeting, not "what should I do?".
- [ ] **No marks or grades:** the coach never predicts or mentions a mark.
- [ ] **Output:** JSON only, matching the schema.

## Tips
- Keep the system prompt for rules that never change; put the per-call data in the user prompt.
- Short numbered rules work better than long paragraphs.
- Put the excerpt last and clearly delimited, e.g. between `<excerpt>` and `</excerpt>`.
