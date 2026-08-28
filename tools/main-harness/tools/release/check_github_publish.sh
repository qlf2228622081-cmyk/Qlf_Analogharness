#!/usr/bin/env bash
set -euo pipefail

allowed_ssh='git@github.com:Computing-Intelligent-Decision-Team/pcs-harness.git'
allowed_https='https://github.com/Computing-Intelligent-Decision-Team/pcs-harness.git'
required_branch='main'
legacy_branch='agent/publish-analog-harness-progress'
allow_migration=false

if [[ "${1:-}" == "--allow-main-migration" ]]; then
    allow_migration=true
elif [[ $# -ne 0 ]]; then
    echo "ERROR: usage: $0 [--allow-main-migration]" >&2
    exit 2
fi

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(git -C "$script_dir" rev-parse --show-toplevel)
cd "$repo_root"

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

mapfile -t remotes < <(git remote)
matching_remotes=()
for remote in "${remotes[@]}"; do
    url=$(git remote get-url --push "$remote" 2>/dev/null || true)
    if [[ "$url" == "$allowed_ssh" || "$url" == "$allowed_https" ]]; then
        matching_remotes+=("$remote")
    fi
done

[[ ${#matching_remotes[@]} -eq 1 ]] ||
    fail "expected exactly one pcs-harness push remote, found ${#matching_remotes[@]}"
publish_remote=${matching_remotes[0]}
publish_url=$(git remote get-url --push "$publish_remote")

current_branch=$(git branch --show-current)
[[ "$current_branch" == "$required_branch" ]] ||
    fail "current branch is '$current_branch'; publishing requires '$required_branch'"

mapfile -d '' -t staged_files < <(git diff --cached --name-only -z)
[[ ${#staged_files[@]} -gt 0 ]] || fail "no staged publication files"

readme_staged=false
for path in "${staged_files[@]}"; do
    [[ "$path" == "README.md" ]] && readme_staged=true
done
[[ "$readme_staged" == true ]] || fail "README.md must be staged for every publication"
git diff --cached -w --quiet -- README.md &&
    fail "README.md has no meaningful non-whitespace change"

shopt -s nocasematch
for path in "${staged_files[@]}"; do
    case "$path" in
        *.docx|*周报*|*weekly_report*|*组会*|*研电赛*|*yandiansai*|*paper_draft*|*论文*|*generate*docx*|*generate*paper*)
            if git cat-file -e ":$path" 2>/dev/null; then
                fail "excluded non-project material is staged: $path"
            fi
            ;;
    esac

    if [[ -f "$path" ]]; then
        size=$(stat -c %s "$path")
        if (( size > 10485760 )) && [[ "${ALLOW_LARGE_EVIDENCE:-0}" != "1" ]]; then
            fail "staged file exceeds 10 MiB compact-evidence limit: $path ($size bytes)"
        fi
    fi

    if [[ "$path" == generated/* ]] && [[ "${ALLOW_LARGE_EVIDENCE:-0}" != "1" ]]; then
        case "$path" in
            *.gds|*.raw|*/Tran|*/ACDC_AC|*/ACDC_SWEEP|*/ACDC_GBW_PM)
                fail "large/reproducible generated artifact is staged by default: $path"
                ;;
        esac
    fi
done
shopt -u nocasematch

git diff --cached --raw | grep -Eq '^:160000| 160000 ' &&
    fail "submodule gitlink change is staged; require separate explicit authorization"

git diff --cached --check

mapfile -t remote_heads < <(git ls-remote --heads "$publish_remote" 'refs/heads/*')
remote_main_sha=''
unexpected_heads=()
for entry in "${remote_heads[@]}"; do
    sha=${entry%%$'\t'*}
    ref=${entry#*$'\t'}
    branch=${ref#refs/heads/}
    if [[ "$branch" == "$required_branch" ]]; then
        remote_main_sha=$sha
    elif [[ "$allow_migration" == true && "$branch" == "$legacy_branch" ]]; then
        :
    else
        unexpected_heads+=("$branch")
    fi
done

[[ ${#unexpected_heads[@]} -eq 0 ]] ||
    fail "unexpected remote branches: ${unexpected_heads[*]}"

if [[ -z "$remote_main_sha" ]]; then
    [[ "$allow_migration" == true ]] || fail "remote main branch does not exist"
else
    if ! git cat-file -e "$remote_main_sha^{commit}" 2>/dev/null; then
        git fetch --quiet "$publish_remote" "refs/heads/main"
    fi
    git merge-base --is-ancestor "$remote_main_sha" HEAD ||
        fail "remote main is not an ancestor of local HEAD; pull/audit before publishing"
fi

echo "PUBLISH_CHECK=PASS"
echo "REMOTE_NAME=$publish_remote"
echo "REMOTE_URL=$publish_url"
echo "LOCAL_BRANCH=$current_branch"
echo "REMOTE_MAIN=${remote_main_sha:-missing (migration allowed)}"
echo "STAGED_FILES=${#staged_files[@]}"
