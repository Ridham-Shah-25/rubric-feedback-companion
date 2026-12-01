# Data

**All data here is synthetic. No real student work or feedback is used.**

- `rubric_sample.yaml`: sample CS project rubric, 5 criteria x 4 bands (clearly labelled)
- `feedback_template.yaml`: strength -> issue -> feed-forward action
- `excerpts/`: 10 synthetic project excerpts (300-500 words), 1-3 planted weaknesses each
- `ground_truth.json`: the weaknesses planted in each excerpt; the eval measures against this
- `cache/`: saved model outputs replayed by the cached provider

Citations in the excerpts are mostly fictional (e.g. "Okafor and Lindqvist (2019)"),
except well-known works such as Nielsen (1994), ELIZA (Weizenbaum, 1966) and
ALICE (Wallace, 2009). The credit-card dataset in excerpt 10 is a real public
dataset described accurately; the other datasets are invented.
