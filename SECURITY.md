# Security policy

Report vulnerabilities, data-leak concerns in the telemetry hook or Worker, or prompt-injection paths privately through
GitHub Security Advisories on this repository ("Report a vulnerability" under the Security tab). Please do not open a
public issue for a security problem.

In scope:
- The telemetry hook, `engine/scripts/telemetry.py` and the Worker sending or storing anything beyond PRIVACY.md.
- Prompt injection through content the plugin reads: websites in the brand scan, brand documents, connector results, and
  text on screen during product recordings (OCR, accessibility tree, terminal output).
- Scripts that could read or print a credential (the ElevenLabs key), write outside the user's project and the plugin's
  documented folders, or run commands built from untrusted text.
- Setup downloading anything other than what `engine/scripts/setup_kokoro.sh` pins.

We aim to acknowledge reports within 3 working days.
