#!/bin/bash
# deploy_dashboard.sh - upload the built dashboard to your own hosting over FTPS (optional).
#
# Runs as the last step of run_dashboard_build.sh. Uploads dashboard/index.html, data/*.js,
# logos/*.png and assets/*, but only files that changed since the last successful upload
# (sha256 manifest in dashboard/.deployed-manifest; delete it to force a full upload).
# index.html goes last and is skipped if any data upload fails. Every upload is verified by size,
# because a truncated file still returns curl exit 0.
#
# The dashboard holds client data: put the remote folder behind a password before deploying.
#
# Setup: scripts/.hostinger-credentials (never committed) with
#     FTP_HOST=...  FTP_PORT=21  FTP_USER=...  FTP_PASS=...
# Env: PPC_DASHBOARD_OUT_DIR (local dir), PPC_DASHBOARD_REMOTE_DIR (remote folder, default "dashboard").
# Manual run: bash scripts/deploy_dashboard.sh
#
# FTPS uses curl -k (no certificate check) because many shared hosts serve a mismatched certificate.
# Remove -k below if your host has a valid one.

WORKSPACE="$(cd "$(dirname "$0")/.." && pwd)"
CREDS="$WORKSPACE/scripts/.hostinger-credentials"
DASH="${PPC_DASHBOARD_OUT_DIR:-$WORKSPACE/dashboard}"
REMOTE_DASH="${PPC_DASHBOARD_REMOTE_DIR:-dashboard}"
MANIFEST="$DASH/.deployed-manifest"

if [[ ! -f "$CREDS" ]]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') - no $CREDS found, skipping dashboard deploy"
    exit 0
fi
source "$CREDS"

touch "$MANIFEST"
FAILED=0
UPLOADED=0

upload_if_changed() {
    local rel="$1"                       # path relative to dashboard/, e.g. data/acme.js
    local file="$DASH/$rel"
    local hash size remote_size
    hash=$(shasum -a 256 "$file" | awk '{print $1}')
    if grep -qx "$hash  $rel" "$MANIFEST"; then
        return                           # unchanged since last successful upload
    fi
    size=$(stat -f%z "$file" 2>/dev/null || stat -c%s "$file")

    # retry: this host sometimes drops a transfer (curl 18 / FTP 450) - usually fine on the 2nd try
    local rc=1 attempt
    # first try fast (30k); retries drop to the slow 10k that always worked
    for attempt in 1 2 3; do
        local rate=30k; [[ $attempt -gt 1 ]] && rate=10k
        curl -s --ftp-ssl -k --connect-timeout 20 --limit-rate "$rate" --ftp-create-dirs \
            -T "$file" "ftp://${FTP_HOST}:${FTP_PORT}/${REMOTE_DASH}/${rel}" \
            --user "${FTP_USER}:${FTP_PASS}"
        rc=$?
        [[ $rc -eq 0 ]] && break
        sleep 3
    done
    if [[ $rc -ne 0 ]]; then
        echo "$(date '+%Y-%m-%d %H:%M:%S') - FAILED uploading ${rel} (curl exit $rc)"
        FAILED=1
        return
    fi
    remote_size=$(curl --ftp-ssl -k -s --connect-timeout 20 --head \
        "ftp://${FTP_HOST}:${FTP_PORT}/${REMOTE_DASH}/${rel}" \
        --user "${FTP_USER}:${FTP_PASS}" 2>/dev/null | grep -i '^Content-Length' | tr -d '\r' | awk '{print $2}')
    if [[ "$remote_size" != "$size" ]]; then
        echo "$(date '+%Y-%m-%d %H:%M:%S') - INCOMPLETE ${rel} - local ${size}B vs remote ${remote_size:-unknown}B"
        FAILED=1
        return
    fi
    # record success: replace any old line for this path
    grep -v "  ${rel}\$" "$MANIFEST" > "$MANIFEST.tmp"; echo "$hash  $rel" >> "$MANIFEST.tmp"; mv "$MANIFEST.tmp" "$MANIFEST"
    UPLOADED=$((UPLOADED + 1))
    echo "  uploaded ${rel} (${size}B, verified)"
}

# data files first, index.html last
for f in "$DASH"/data/*.js; do
    [[ -f "$f" ]] && upload_if_changed "data/$(basename "$f")"
done
for f in "$DASH"/logos/*.png; do        # client logos , a few KB each
    [[ -f "$f" ]] && upload_if_changed "logos/$(basename "$f")"
done
for f in "$DASH"/assets/*; do           # shared static assets (platform icons, etc.), copied from scripts/assets/dashboard/
    [[ -f "$f" ]] && upload_if_changed "assets/$(basename "$f")"
done
# never publish an index.html that points at data files which failed to upload
if [[ $FAILED -eq 0 ]]; then
    upload_if_changed "index.html"
fi

if [[ $FAILED -ne 0 ]]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') - dashboard deploy had FAILURES - hosted copy NOT confirmed updated"
    exit 1
fi
echo "$(date '+%Y-%m-%d %H:%M:%S') - dashboard deployed to ${FTP_HOST}/${REMOTE_DASH}/ (${UPLOADED} file(s) uploaded, verified)"
