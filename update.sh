#!/bin/bash
# Updates PiSideMirror to the latest version on GitHub and restarts it.
#
#   bash update.sh
#
# Run it as the user who installed the mirror, not with sudo. It never changes your settings.
# It downloads the new version, then lets install.sh apply it (packages, services, restart).
# If the config website or WiFi setup screen isn't turned on, it stays that way.
set -euo pipefail

say() { printf '\n==> %s\n' "$*"; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }

# The website's Update Mirror button runs this as root with MIRROR_USER set
# (services/PiSideMirror-update.service). Then root's steps need no sudo, and the rest runs as that user.
if [ "$(id -u)" -eq 0 ] && [ -n "${MIRROR_USER:-}" ]; then
    sudo() { "$@"; }
    asUser() { runuser -u "$MIRROR_USER" -- env HOME="$(getent passwd "$MIRROR_USER" | cut -d: -f6)" "$@"; }
else
    MIRROR_USER="$(id -un)"
    asUser() { command "$@"; }
fi

git() { asUser git "$@"; }
isEnabled() { systemctl is-enabled --quiet "$1" 2>/dev/null; }

main() {
    [ $# -eq 0 ] || fail "This doesn't take any options. Usage: bash update.sh"
    [ "$MIRROR_USER" != root ] || fail "Run this as your normal user, without sudo. It asks for your password when it needs to."

    local projectDir
    projectDir="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
    cd "$projectDir"
    [ -e .git ] || fail "$projectDir wasn't downloaded with git, so it can't update itself. The README explains how to install it."

    say "Checking GitHub for a new version"
    local oldVersion newVersion
    oldVersion="$(git rev-parse HEAD)"
    git fetch || fail "Couldn't reach GitHub. Nothing was changed."
    # Without fileMode=false, a chmod done by hand counts as an edit and blocks the update
    git -c core.fileMode=false merge --quiet --ff-only '@{upstream}' \
        || fail "Git couldn't update the files, so nothing was changed. If you edited the code, 'git stash' sets your edits aside and 'git stash pop' brings them back."
    newVersion="$(git rev-parse HEAD)"

    # install.sh writes this when it finishes, so an update that failed partway is picked up again
    if [ "$(cat "$(git rev-parse --git-path installed-version)" 2>/dev/null)" = "$newVersion" ]; then
        say "Already up to date"
        exit 0
    fi

    if [ "$oldVersion" != "$newVersion" ]; then
        say "What's new"
        git --no-pager log --no-merges --format='  - %s' "$oldVersion..$newVersion"
    fi

    local options=()
    # pisidemirror-config is the website's old name
    isEnabled PiSideMirror-webserver || isEnabled pisidemirror-config || options+=(--no-website)
    isEnabled PiSideMirror-wifi-setup || options+=(--no-wifi)

    bash install.sh "${options[@]}" \
        || fail "The new version was downloaded, but installing it failed. Run this again to retry."
}

# Last, because the update can replace this file while it's running
main "$@"
