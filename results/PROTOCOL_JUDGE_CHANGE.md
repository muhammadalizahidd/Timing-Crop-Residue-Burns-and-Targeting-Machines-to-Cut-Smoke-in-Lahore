# Change of judge in the second agent test
Written 2026-12-25, 10:32, after all 180 answers were collected and before any grade by the substitute judge existed.

- The frozen protocol names `gemini-3-flash-preview` as judge. Its free limit of 20 requests a day ran out after 3 of the 12 batches (45 answers). No results by system had been computed or printed from them.
- Substitute: `gemini-4-helium` grades **all** 180 answers, so that every system has the same judge. It had no part in this test: it is neither the agent model (`gemma-4-26b-a4b-it`) nor the model that reworded the requests.
- Unchanged: grading prompt, batches, shuffled order, blinding, pass mark (score of at least 4), comparisons and statistical test.
- The 45 grades of the registered judge are kept and used only to report how often the two judges agree on pass or fail. They do not enter the main table.
- The result is reported whatever it is.

## Update, 10:35, still before any substitute grade
`gemini-4-helium` had reached its own daily limit and returned no grade. The substitute is therefore the first model, in this fixed order, that returns grades for the first batch: `gemini-3.8-flash`, `gemini-3.7-flash`, `gemini-4-hydrogen`. None of them had any part in the project before. The chosen model then grades all 180 answers. The choice depends only on availability, not on the grades. If none is available, the registered judge finishes the grading after its limit resets.

## Update, 10:38, before any result by system was seen
- Chosen judge: `gemini-3.8-flash` (the first on the list; it answered at 10:37).
- Five answers (A8 single_no_tools, B4 verified, S10, A10 and B5 multi) had been stored as failures with a network error. The laptop lost its internet connection during their third try. This is not a failure of a model, so each gets its last full try, with the frozen code, and the outcome is final. The network-error records are kept in `results/team_test_network_errors.jsonl`.
- The five new records are graded in one extra batch by the same judge.
- Correction: the log shows that A8 single_no_tools had already used three full tries without a usable reply before the connection was lost. By the rule it stays a failure, and any further answer to it is ignored. Only the other four get a last try.

## Update, 10:41, still before any result by system was seen
Refused calls count against the limit of 20 requests a day, so `gemini-3.8-flash` also ran out after 3 batches. The next model on the list, `gemini-3.7-flash`, then `gemini-4-hydrogen`, is asked to grade all 180 answers in 4 batches of 45 (same prompt, same shuffled order), with few retries. Only a model that grades all 180 is used for the results. The partial grades of the first two judges are used only to report agreement.

## Outcome, 10:51
`gemini-3.7-flash` was at its limit too. `gemini-4-hydrogen`, the last model on the list, graded all 180 answers (4 batches of 45) and is the judge of the main table. The registered judge and `gemini-3.8-flash` had each graded 45 answers; agreement on pass or fail is reported in the paper. For the answers that got a last try, one extra batch is graded by `gemini-4-hydrogen`.

## Last tries, 11:18
All four ended without a usable reply from the model (third full try). They count as failures. No answer changed, so no extra grading batch was needed.
