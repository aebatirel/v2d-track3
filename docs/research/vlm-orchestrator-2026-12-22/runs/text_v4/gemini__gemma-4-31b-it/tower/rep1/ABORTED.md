# tower, text_v4, rep1: stopped by the runner (infrastructure), not counted

- Replies 1-5: five TESTs, each 2/3 (practice scene 3: `dropped`). No SUBMIT yet.
- Reply 6: the model call got HTTP 429 (the Gemini free tier's per-minute token quota) six times in a row; the
  runner of that time (commit 162714f4) stopped the session after 6 failed attempts (`state.json`: `stopped`).
  Cause: four parallel sessions of ~15k-token requests, and retries that bypassed the cross-run queue, so they
  raced each other for the same minute's quota.
- Fixed in b485e18b (a 429 retry takes a turn in the queue, up to 12 times). With no submission, nothing of this
  run can be scored. It is kept as it is; the counted tower/text_v4 session is rep2, run on the fixed runner.
