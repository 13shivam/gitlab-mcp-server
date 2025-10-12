#!/bin/bash
set -e

echo "🔍 Validating GitHub Actions workflows..."

# Check if actionlint is installed
if ! command -v actionlint &> /dev/null; then
    echo "⚠️  actionlint not found. Install with: brew install actionlint"
    echo "Skipping workflow validation..."
    exit 0
fi

# Validate all workflow files
for workflow in .github/workflows/*.yml; do
    echo "Checking $workflow..."
    actionlint "$workflow"
done

echo "✅ All workflows are valid!"
