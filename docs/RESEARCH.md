# DeployEase — Research Notes

Current lean (see [DECISIONS.md](./DECISIONS.md) D8):
- **Primary candidate:** A — Prompt-injection-resistant log assistant (DeployBot) for beginner PaaS.
- **Secondary candidate:** B — Freeze-first idle ladder + adaptive timeout on commodity hardware.
- **Final selection:** Week 12.

## Week 8 — DeployBot Tier 0 Evaluation (Failure Corpus v1)

- **Catalogue size:** **28** deterministic regex rules (`backend/app/deploybot/catalogue.yaml`).
- **Corpus:** `benchmarks/deploy-success/corpus/` (20 sanitized logs + `labels.csv`):
  - 5 broken sample apps (`sample-apps/broken/*`)
  - 1 real DeployEase failure (`saharacare-ai`: `Build tool not available: docker`)
  - 14 synthetic beginner failure logs modeled on common CI/build errors
- **Script:** `scripts/eval_deploybot_tier0.py`
- **Measured result (2026-12-13, Python 3.13):**
  - Total cases: **20**
  - Coverage (matched ≥ 1 rule): **20 / 20 (100.0%)**
  - Top-1 accuracy (exact `true_rule_id`): **20 / 20 (100.0%)**
- **Honest caveat:** Corpus v1 is small and partially authored alongside the rule catalogue, so 100% is a sanity baseline, not a generalization claim. Real unseen-repo evaluation (30+ repos + LogSage 367-case dataset) happens in Weeks 20–22 (**E5, E6**).

See [BRIEF.md](./BRIEF.md) section 10 for the reading list and experiments E1–E8.
