set -eu
cd "$(dirname "$0")/.."
test ! -e .git || { echo 'Existing Git metadata, stopping'; exit 1; }
git clone --bare platform.bundle .git
git --git-dir=.git config core.bare false
git symbolic-ref HEAD refs/heads/main
git reset --mixed HEAD
git remote remove origin
git status -sb
