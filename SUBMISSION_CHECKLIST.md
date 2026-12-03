# Pre-submission checklist: T Parmita · Problem 4

**Hard deadline:** Sunday, 5:00 PM IST. Any commit after the cutoff on the submitted branch leads to **automatic disqualification**.

## A. Put the code on GitHub (use git; GitHub's web upload is limited to 100 files at a time)
1. Install git and sign in to GitHub. Open https://github.com/parmitat/voice-assistant.
   - Under **Settings → General → Danger Zone**, make it **Public**, or add the reviewer handles from your coordinator under **Settings → Collaborators**.
   - Optional: rename the repo to `yubi-challenge-sentinel-trace` to match the required `yubi-challenge-/` schema. GitHub redirects the old URL. If you rename it, update the link in SUBMISSION.md.
2. Unzip `yubi-challenge-sentinel-trace.zip` and open a terminal **inside** the folder:
   ```bash
   git init -b main
   git add .
   git commit -m "SentinelTrace: Problem 4 submission"
   git remote add origin https://github.com/parmitat/voice-assistant.git
   git push -u origin main          # if the repo already has commits: git push -u origin main --force
   ```
   Do **not** use the Emergent "Save to GitHub" button for this repo. It pushes the development workspace layout (`backend/`, `frontend/`), not this Yubi-conformant `src/` + `tests/` layout.

## B. Fill in the commit hash (the last change before the freeze)
3. Run `git rev-parse HEAD` and copy the 40-character SHA. Call this the **code commit**.
4. In `SUBMISSION.md`, replace `[FILL_AFTER_PUSH — 7-40 character SHA]` with that SHA.
5. Run:
   ```bash
   git commit -am "Fill target commit hash" && git push
   git rev-parse HEAD
   ```
   The new SHA is the **final commit**. It differs from the code commit only by the SHA line in SUBMISSION.md.
6. **Stop pushing.** Nothing more goes onto `main` after this.

## C. Verify from a clean clone (do this before the deadline)
```bash
git clone https://github.com/parmitat/voice-assistant.git verify && cd verify
make run        # about 10 s: seed, audits, I1–I12, 18 adversarial, held-out evaluation, benchmark
make test       # expect: 64 passed
```
If Docker is installed: `docker build -t sentinel-trace . && docker run --rm sentinel-trace`.
The Dockerfile is the only part **not executed** during development (no Docker daemon was available), so run it once yourself if you can.

## D. Send this to your campus coordinator
1. **Candidate:** T Parmita · CEG, Anna University · 2023103537
2. **Problem:** Problem 4 – AI Voice Agent Safety & Invariant Verification
3. **Repository:** https://github.com/parmitat/voice-assistant (public, or reviewer access granted)
4. **Frozen commit SHA:** the **final commit** SHA from step 5, the exact commit the evaluators will check out

## E. Prepare for the live defence (20% of the score)
Be ready to explain:
- **Risk score:** why it is capped at 100, why duplicate findings are collapsed first, and why it is a heuristic, not a probability.
- **Idempotency:** how unique indexes give I8 without multi-document transactions.
- **History preservation:** why audits store policy versions (I11).
- **Concurrency results:** why threads were slower than sequential (the GIL) and why processes gave only 1.5× (result pickling).
- **Held-out misses:** each miss and false positive in SUBMISSION.md §6, how you would fix it, and why it was **not** tuned on the held-out set (that would be overfitting).
- **10× scale plan:** queue, stateless workers, bulk writes, partitioned storage.
- **Live changes:** try adding a policy (for example, a legal-threat escalation, HOLDOUT-28) through the Policy page or the rule JSON. You may be asked to do this during the session.
