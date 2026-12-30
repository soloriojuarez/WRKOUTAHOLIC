# Working rules for this project

- Teach while building. Explain each step simply and say why a choice was made.
- Get approval before running the Azure data move, committing or pushing.
- Keep the SQLite app working. `db.py`, `app.py` and `workouts.db` do not depend on Azure.
- Secrets belong only in `.env`. Never commit, print or ask for them in chat.
- Never commit `resume_work/` or `docs/private/`. The GitHub repo is public.
- When `app.py` starts using a new project file, add it to `HELPERS` in `app.py`.
- After publishing to `main`, open the live demo and check that it loads.

## Keeping the docs accurate

- Update the matching file in `docs/` in the same change as the code.
- Mark work **Verified** only after running it, and say how and when. Otherwise use **Written, not run** or **Planned**.
- Answer questions about the project from the current code first, then the docs. If they disagree, trust the code and fix the docs.
- Record decisions in `docs/DECISIONS.md`. Do not invent the owner's reasons; ask.
- Refer to functions by name, not line number, because line numbers go stale.
- Update `docs/private/INTERVIEW_PREP.md` and `docs/private/LEARNING_LOG.md` as work is finished. Record a learning gap only when there is evidence for it.

## Checks

```bash
python3 -m unittest
python3 validation/trend_false_alarms.py   # after changing inference.py
python3 validation/query_speed.py          # after changing schema.sql or a query
```
