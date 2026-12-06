#!/usr/bin/env bash
# Start the AI Buddy backend on the MacBook Pro.
#
# Usage:
#   ./start.sh              # Auto-generate SSL cert if missing, then start
#   ./start.sh --no-ssl     # Skip SSL cert generation (HTTP only)
#   ./start.sh --regen-cert # Force-regenerate the SSL cert, then start
#
set -e
cd "$(dirname "$0")"

# ── Parse flags ────────────────────────────────────────────────────────────────
NO_SSL=false
REGEN_CERT=false
for arg in "$@"; do
    case "$arg" in
        --no-ssl)     NO_SSL=true ;;
        --regen-cert) REGEN_CERT=true ;;
        *) echo "Unknown option: $arg (try --no-ssl or --regen-cert)"; exit 1 ;;
    esac
done

# ── Install dependencies ───────────────────────────────────────────────────────
echo "📦 Installing Python dependencies…"
python3 -m pip install -r requirements.txt -q

# ── SSL certificate ────────────────────────────────────────────────────────────
CERT_FILE="cert.pem"
KEY_FILE="key.pem"

if [ "$NO_SSL" = true ]; then
    echo "⚠️  --no-ssl: skipping certificate check (HTTP only)."
    echo "   NOTE: Microphone access will NOT work on iPad Safari over HTTP."
elif [ "$REGEN_CERT" = true ]; then
    echo "🔐 Regenerating SSL certificate…"
    python3 generate_cert.py
elif [ -f "$CERT_FILE" ] && [ -f "$KEY_FILE" ]; then
    echo "🔒 SSL certificate found — HTTPS will be enabled."
else
    echo "🔐 No SSL certificate found. Generating one (needed for mic on iPad)…"
    python3 generate_cert.py
fi

# ── Start the server ───────────────────────────────────────────────────────────
if [ -f "$CERT_FILE" ] && [ -f "$KEY_FILE" ]; then
    echo ""
    echo "🚀 Starting AI Buddy on https://0.0.0.0:8080"
    echo "   On the iPad, open: https://<macbook-ip>:8080"
    echo "   (Safari will show a security warning — tap 'Advanced' → 'Visit This Site')"
else
    echo ""
    echo "🚀 Starting AI Buddy on http://0.0.0.0:8080"
    echo "   On the iPad, open: http://<macbook-ip>:8080"
    echo "   ⚠️  HTTP mode: microphone will NOT work on iPad Safari."
fi
echo ""
python3 app.py
