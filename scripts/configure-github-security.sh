#!/usr/bin/env bash

set -euo pipefail

# BEAD_IT - GitHub Security Configuration
# Owner: Owl Eyes Consulting LLC

REPO="${1:?Usage: $0 OWNER/BEAD_IT}"

gh auth status

echo "Configuring security for ${REPO}"

VISIBILITY="$(gh api "repos/${REPO}" --jq '.visibility')"
if [[ "$VISIBILITY" != "private" ]]; then
    echo "ERROR: BEAD_IT must be a private repository."
    exit 1
fi

SECRET_CONFIG='{
  "security_and_analysis": {
    "secret_scanning": {
      "status": "enabled"
    },
    "secret_scanning_push_protection": {
      "status": "enabled"
    }
  }
}'

if printf '%s' "${SECRET_CONFIG}" |
    gh api --method PATCH "repos/${REPO}" --input -
then
    echo "Secret scanning configuration accepted."
else
    echo "WARNING: Secret scanning or push protection is unavailable."
    echo "Check repository permissions and GitHub Secret Protection licensing."
fi

if gh api --method PUT "repos/${REPO}/vulnerability-alerts"; then
    echo "Vulnerability alerts enabled."
else
    echo "WARNING: Vulnerability alerts could not be enabled."
fi

if gh api --method PUT "repos/${REPO}/automated-security-fixes"; then
    echo "Automated security fixes enabled."
else
    echo "WARNING: Automated security fixes could not be enabled."
fi

for BRANCH in main develop; do
    PROTECTION='{
      "required_status_checks": {
        "strict": true,
        "contexts": ["BEAD_IT Security Gate"]
      },
      "enforce_admins": true,
      "required_pull_request_reviews": {
        "dismiss_stale_reviews": true,
        "require_code_owner_reviews": true,
        "required_approving_review_count": 1,
        "require_last_push_approval": true
      },
      "restrictions": null,
      "required_linear_history": true,
      "allow_force_pushes": false,
      "allow_deletions": false,
      "block_creations": false,
      "required_conversation_resolution": true
    }'

    echo "Configuring protection for ${BRANCH}"
    if printf '%s' "${PROTECTION}" |
        gh api --method PUT "repos/${REPO}/branches/${BRANCH}/protection" --input -
    then
        echo "Branch protection accepted for ${BRANCH}."
    else
        echo "WARNING: Branch protection failed for ${BRANCH}."
    fi
done

gh api "repos/${REPO}" --jq '.security_and_analysis'
echo "BEAD_IT security configuration completed."
