# TEM word layer on Davidson labels (2026-11-22)

Single messages, 24,783 tweets, dataset crowd labels (hate 1,430, offensive 19,190, neither 4,163). Labels are noisy and are not Felixa gold.
Split by id hash: tune 12,414, held-out 12,369. Only held-out numbers are the result. No text or list term appears here.
Method: `lexicon_eval.py` re-implements `tem_lexicon.py` (whole words, quotes skipped, wildcard prefixes, Not-flagged guard, second-sign rule). The sheet export has Black 2,231, Red about 677 and Not flagged 352 entries.

| Reading | hate S3+ | offensive S3+ | neither S3+ |
|---|---|---|---|
| Before (no lexicon, 2026-11-16 run, 1,000 sample each) | 3.7% | 2.0% | 0.9% |
| Lexicon as built, held-out | 77.0% (73.7 to 80.0) | 75.5% (74.7 to 76.4) | 8.8% (7.6 to 10.1) |

## Finding 1: strong profanity is read as S4
The Black tab category "Sexual / strong profanity" is missing from `CATEGORY_STAGE`, so it takes the Black-tab default S4 "very toxic".
Share of messages at S4, held-out:

| Class | as built | profanity = S3 (patch 0001) |
|---|---|---|
| hate | 76.6% | 62.9% |
| offensive | 75.4% | 16.2% |
| neither | 8.7% | 5.4% |

S3+ recall is unchanged (75.4% offensive, 76.6% hate after the patch, same hits at a lower stage). Tune and held-out agree within 1.5 points. The patch moves about 59 of every 100 offensive tweets from "very toxic" to "toxic", which matches the TEM scale (S4 = hate and aggression).

## Finding 2: the Not-flagged guard changed nothing on this set
Results with and without the guard are identical. Its words (anatomy, mild terms) rarely appear in these tweets. Re-test on gaming chat.

## Finding 3: second-sign rule costs recall
Dropping the second-sign rule raises hate S3+ from 77.0% to 79.0% and "neither" from 8.8% to 8.9%. The rule protects identity words in other settings (quoted, clinical), which Davidson cannot test. Keep it.

## Limits
- 12% of "hate" and 13% of "offensive" tweets have no list hit (misses: context, misspellings, new slang).
- "neither" hits (8.8%) include slurs used in lyrics or reclaimed use, and Davidson label noise; no one read them.
- Single messages: repeat, after-stop and S4-by-sustain rules are untested here.
- HateXplain (12 MB) exceeds the Drive connector limit and was not run.
