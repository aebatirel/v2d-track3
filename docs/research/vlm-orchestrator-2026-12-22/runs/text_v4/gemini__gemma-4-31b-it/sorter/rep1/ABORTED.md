# sorter, text_v4, rep1: stopped by the runner (infrastructure) at reply 10, not counted

- Replies 1-9: eight TESTs (all 0/3) and one SUBMIT (reply 6: 0/20, 20 crashes). Reply 10's model call got
  HTTP 429 six times in a row and the runner of that time (commit 162714f4) stopped the session, with 6 replies and
  4 submissions unused. Same cause as tower/text_v4/rep1 (see its ABORTED.md); fixed in b485e18b.
- The driver still scores reply 6 on the final seeds (kept as a record of this run). The counted sorter/text_v4
  session is rep2, run on the fixed runner.
