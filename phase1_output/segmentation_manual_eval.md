# Manual evaluation of the rule-based sentence segmenter

Sample file: `segmentation_manual_eval.tsv` (random sample drawn by `05_segment.py`, seeded per source).
Each item was read in context and judged correct / incorrect.

## A. Boundaries the rule-based segmenter PLACED (precision) - 100 random items

| Result | Count |
|---|---|
| Correct sentence boundary | 97 |
| Wrong boundary | 3 |
| **Precision** | **97 %** |

Errors:
1. `ಓಹ್, ಮನಿ ! ⟂ ಮನಿ !` - a film title ("Oh, Money! Money!") containing '!'.
2. `ಛಾಪು ಮೂಡಿಸಿದ ಡಾ! ⟂ ರಾಜ್‌ಕುಮಾರ್` - typo in the source: `ಡಾ!` typed instead of `ಡಾ.` (Dr.).
3. `ಜ್ಞಾಪಿಸಿಕೊಳ್ಳು ! ⟂ ”` - closing quotation mark separated from the sentence by a space.

## B. Naive boundaries the rule-based segmenter REJECTED - 100 random items

| Result | Count |
|---|---|
| Correctly rejected (really not a sentence end) | 98 |
| Wrongly rejected (was a real sentence end) | 2 |
| **Accuracy of the exception rules** | **98 %** |

Errors:
1. `ಒಂದನೇ ಬ್ಲಾಕ್. ⟂ ಇಲ್ಲಿ ಹಲವಾರು ...` - "ಬ್ಲಾಕ್" (block) is 2 aksharas ending in virama, so the initials rule
   mistook it for an initial like `ಎಸ್.`.
2. `... ಮತ್ತು ಗ್ರಾಂ. ⟂ ಎರಡು ವ್ಯವಸ್ಥೆ...` - "ಗ್ರಾಂ." (gram) is in the abbreviation list but here it ends the sentence.

Typical correctly protected cases: `ಡಾ. ⟂ ಶಿವರಾಮ`, `700 ರೂ. ⟂ ಶುಲ್ಕವನ್ನು`, `ಕ್ರಿ.ಶ. ⟂ ೭೧ ರಲ್ಲಿ`, `ಬಿ. ಎಸ್. ⟂ ಯಡಿಯೂರಪ್ಪ`,
`ಎಂ. ⟂ ಎಸ್ ಧೋನಿ`, `ಐ.ಪಿ.ಎಸ್. ⟂ ಅಧಿಕಾರಿಗಳಿಗೆ`, `5 ಕಿ.ಮೀ. ⟂ ದೂರದಲ್ಲಿ`, `(ಸೆ. ⟂ 25)`.

## Inference
- The naive splitter would have produced ~223,000 wrong cuts; the rules remove them with ~98 % accuracy.
- Remaining errors come from (a) abbreviations that can also end a sentence (`ಗ್ರಾಂ.`, `ರೂ.`), which cannot be
  decided by a rule and need a statistical model (e.g. Punkt, or a classifier trained on our annotated sample),
  and (b) typos / formatting errors in the source text.
