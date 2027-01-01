#!/usr/bin/env bash
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]] || {
    echo 'Disk reclamation is only permitted on an ephemeral GitHub-hosted runner.' >&2
    exit 1
}
# Named unused preinstalled SDKs only; never delete the workspace or OpenWrt source.
sudo rm -rf -- /usr/local/lib/android /usr/share/dotnet /opt/ghc \
    /usr/local/.ghcup /opt/hostedtoolcache/CodeQL /usr/local/share/powershell /opt/az
sudo apt-get update
sudo apt-get install --no-install-recommends -y build-essential clang-18 llvm-18 \
    flex bison g++ gawk gcc-multilib gettext git libncurses-dev libssl-dev \
    python3 python3-setuptools rsync swig unzip zlib1g-dev file wget curl \
    ca-certificates ccache time
free_kib=$(df -Pk "$GITHUB_WORKSPACE" | awk 'NR == 2 { print $4 }')
df -h "$GITHUB_WORKSPACE"
(( free_kib >= 25 * 1024 * 1024 )) || {
    echo 'At least 25 GiB free is required; refusing to begin the build.' >&2
    exit 1
}
