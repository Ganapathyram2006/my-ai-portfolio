# News Headline Categorizer & Daily Brief

## Problem and Dataset Source
Readers face too many headlines in a day. This app categorises them, flags clickbait and satire, and writes a short cited brief. The data is synthetic, created by generate_data.py. All outlets, people and companies are fictional.

## AI Workflow and Prompts
1. Pandas validates the file, removes duplicates and filters one date.
2. prompts/classify.txt classifies headlines in batches of 20.
3. Pandas picks up to 5 newest eligible headlines per category.
4. prompts/brief.txt writes the brief.
5. Python checks cited IDs, numbers, opinion words and length.

## Model Used
openai/gpt-oss-20b through the Groq API.

## Test Results
See test-log.md. (Add your results here after testing.)

## Improvement and Re-test
(Describe the change you made, and the before and after results.)

## Responsible AI Checks
- AI output can be wrong; every brief sentence links to its cited headlines.
- Headline text is treated as data in both prompts.
- Counts and filters are computed in pandas.
- The checks do not prove a sentence is true to its source. Numbers written as words are not checked, and the opinion-word list is limited.
- Use synthetic data only.

## Live App Link
(Add after deployment.)
