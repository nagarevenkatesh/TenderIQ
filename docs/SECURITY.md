# Confidential tender data and GitHub cleanup

Tender files, extracted page images, OCR intermediates, reports, databases, and authentication keys are runtime data. Keep them outside the repository or under ignored storage paths. Root `.gitignore` excludes analysis storage, the known derived page image, sample input folders, database files, and the generated authentication secret.

The working-tree copies under `backend/storage/analyses/`, `sample_documents/`, and `backend/annex_f_page.png` were removed after SHA-256 verification confirmed all 89 analysis files across 12 folders matched the eight-file sample pack byte-for-byte. Git reports those tracked paths as deletions; the next reviewed commit will remove them from the current tree. `backend/storage/auth_secret.key` remains in the local working tree so current authentication continues with the same key, and its removal is staged in the Git index; `.gitignore` prevents it from being re-added. Git history has not been rewritten, and repository visibility has not been changed.

## Make the GitHub repository private

1. Sign in to GitHub with repository administrator access.
2. Open `nagarevenkatesh/TenderIQ` → **Settings** → **General**.
3. In **Danger Zone**, select **Change repository visibility** → **Make private** and complete GitHub's confirmation steps.
4. Review collaborators, GitHub Actions artifacts, releases, forks, and any public mirrors separately.

## Remove confidential paths from every Git revision

First coordinate a maintenance window, make a restricted backup, tell collaborators to stop pushing, and rotate any credential that was present in the repository. The checked-in authentication signing key must be treated as compromised; replacing the local file may invalidate existing sessions. Never share the backup.

On a secured machine with `git-filter-repo` installed, use a fresh mirror clone. Review the path list before running the filter:

```powershell
git clone --mirror https://github.com/nagarevenkatesh/TenderIQ.git TenderIQ-cleanup.git
cd TenderIQ-cleanup.git
git filter-repo --sensitive-data-removal --invert-paths `
  --path backend/storage/analyses/ `
  --path sample_documents/ `
  --path backend/annex_f_page.png `
  --path backend/storage/auth_secret.key
git log --all -- backend/storage/analyses/ sample_documents/ backend/annex_f_page.png backend/storage/auth_secret.key
git rev-list --objects --all | Select-String -Pattern 'backend/storage/analyses|sample_documents|annex_f_page.png|auth_secret.key'
```

The verification commands should show no matching file history. Inspect all rewritten refs, tags, and repository contents before publishing the rewrite. History rewriting changes commit IDs and can remove remote refs. Only after an authorized repository administrator approves the exact rewrite and confirms the backup, publish rewritten refs with `git push --force --mirror`. Coordinate collaborator reclones, open pull requests, release assets, forks, CI artifacts, and caches afterward. Do not run the force push from the TenderIQ agent task.

## Safe checkout cleanup

The first broad cleanup attempt was blocked by automatic review because the folder might contain user uploads. A read-only SHA-256 inventory confirmed the stored copies matched the confidential sample pack, after which only those exact copies and the named derived page image were removed. The generated authentication key was preserved to avoid changing active sessions. Keep application source and legitimate user analysis data.
