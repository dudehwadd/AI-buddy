#!/usr/bin/env python3
"""
Generate a self-signed SSL certificate for AI Buddy.

Usage:
    python3 generate_cert.py

This creates `cert.pem` and `key.pem` in the project directory.
The certificate is valid for 365 days and covers localhost + the
MacBook's local IP (detected automatically).

After running this, restart the server — it will automatically
detect the cert files and serve over HTTPS.
"""

import os
import subprocess
import sys
import socket
import platform


def get_local_ip():
    """Try to detect the local Wi-Fi IP address."""
    try:
        # macOS
        if platform.system() == "Darwin":
            result = subprocess.run(
                ["ipconfig", "getifaddr", "en0"],
                capture_output=True, text=True, timeout=5
            )
            ip = result.stdout.strip()
            if ip:
                return ip
        # Fallback: connect to a known host (no data sent)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def generate_cert(cert_file="cert.pem", key_file="key.pem"):
    """Generate a self-signed cert using the `openssl` CLI (available on macOS)."""
    local_ip = get_local_ip()
    print(f"Detected local IP: {local_ip}")
    print(f"Generating self-signed certificate (valid 365 days)…")
    print(f"  cert: {os.path.abspath(cert_file)}")
    print(f"  key:  {os.path.abspath(key_file)}")
    print(f"  SAN:  localhost, 127.0.0.1, {local_ip}")
    print()

    # Build the openssl command
    # -days 365: validity
    # -subj: subject
    # -addext: Subject Alternative Names (required by modern browsers)
    cmd = [
        "openssl", "req", "-x509",
        "-newkey", "rsa:2048",
        "-keyout", key_file,
        "-out", cert_file,
        "-days", "365",
        "-nodes",  # no passphrase on the key
        "-subj", "/CN=AI Buddy/O=AI Buddy/C=US",
        "-addext", f"subjectAltName=DNS:localhost,IP:127.0.0.1,IP:{local_ip}",
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            print(f"ERROR: openssl failed:\n{result.stderr}", file=sys.stderr)
            sys.exit(1)
    except FileNotFoundError:
        print("ERROR: `openssl` not found. Install it via Homebrew: brew install openssl", file=sys.stderr)
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("ERROR: openssl timed out.", file=sys.stderr)
        sys.exit(1)

    print("✓ Certificate generated successfully!")
    print()
    print("Next steps:")
    print("  1. Restart the server:  python3 app.py")
    print("  2. On the iPad, open:   https://<macbook-ip>:8080")
    print("  3. Safari will show a security warning — tap 'Advanced' → 'Visit This Site'")
    print("     (This is expected with self-signed certs.)")
    print()
    print("  > NOTE: The iPad must trust this cert for the mic to work.")
    print("    If the mic still doesn't work, try:")
    print("    - iPad Settings → General → About → Certificate Trust Settings")
    print("    - Or use a browser that allows insecure-origin mic access")


if __name__ == "__main__":
    # Run from the project directory
    project_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_dir)
    generate_cert()
