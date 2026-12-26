# Real-time Monitor

An educational demo that shows fictional orders updating live. **This repository is public**, including its pull requests and history.

## How we work

These rules are shared with the owner's other projects, so keep this section general.

- Work on a branch and open a pull request. Never commit straight to `main`, and never force-push shared history.
- Keep each pull request to one goal. Say what changed, why, what you tested and what you did not.
- Merge only when every check passes. Never skip or weaken a check to make it pass.
- Merge with a merge commit, made by the repository owner. Do not squash or rebase.
- Show the owner a preview of anything visible before it goes live. Check it at phone and desktop sizes.
- Ask the owner before making anything public, deleting anything, spending money or changing who has access.
- Never commit passwords, keys, `.env` files, email addresses or private links. If a secret gets in, tell the owner so it can be revoked. Removing it from the files is not enough.
- Add a dependency only when it is needed, from a well-known source, and commit the lockfile. Pin GitHub Actions to a full commit.
- Prefer simple, readable code. Comments explain why.
- Report results honestly. A check that did not run did not pass.

## This repository

- Use invented orders and simulated data only. Never add real company or client data, proprietary code, internal links or personal information. If unsure, leave it out and ask the owner.
- Do not describe an unfixed security problem in a file, commit or pull request. Tell the owner privately.
- `main` is a directory of the work. The application is on separate branches with different layouts, listed in `START-HERE.md` on `main`. Check which branch a task belongs to before you start, and open the pull request into that branch.
- If the branch has an `AGENTS.md`, follow it too. For branch flow and engineering detail, `AGENTS.md` wins.
- On `review/simulator-desk-kdb`, `python run_monitor.py test` runs the Python, .NET and frontend tests and builds the frontend. The same command runs on every pull request into that branch.
- A secret scan runs on pull requests into any branch that has this file's workflows.
- Run the application on your own computer only. Its API has no login.
