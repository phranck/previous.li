#!/usr/bin/env bash
#
# The line on previous.li for Previously on bare metal. A pointer, not the
# installer.
#
# The installer is attached to every release of phranck/previously-bm beside
# the manifest it opens, so the latest release's installer always fits the
# latest release's systems. It is fetched here rather than copied here, so
# there is one of it and nothing that can fall behind it.
#
# Read it at https://github.com/phranck/previously-bm/blob/main/scripts/install/install.sh
#
#   curl -fsSL https://previous.li/install-bm.sh | bash

set -euo pipefail

readonly INSTALLER="https://github.com/phranck/previously-bm/releases/latest/download/install.sh"

installer="$(mktemp)"
trap 'rm -f "${installer}"' EXIT

curl -fsSL -o "${installer}" "${INSTALLER}" || {
  printf 'Could not fetch %s\n' "${INSTALLER}" >&2
  exit 1
}

# Empty or truncated is worse than a failed download, because the next line
# runs whatever arrived.
[[ -s "${installer}" ]] || {
  printf 'Nothing came back from %s\n' "${INSTALLER}" >&2
  exit 1
}
head -n 1 "${installer}" | grep -q '^#!/usr/bin/env bash' || {
  printf 'What came back from %s is not the installer\n' "${INSTALLER}" >&2
  exit 1
}

# Run through with whatever arguments this was given. Its stdin is closed
# because this script is itself piped into bash, which leaves the rest of it
# sitting there: the installer reads none, and this is what makes that true
# rather than intended.
bash "${installer}" "$@" < /dev/null
