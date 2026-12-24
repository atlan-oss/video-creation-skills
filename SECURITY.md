# Security policy

Report vulnerabilities, data-leak concerns or prompt-injection paths privately through
GitHub Security Advisories on this repository ("Report a vulnerability" under the Security tab). Please do not open a
public issue for a security problem.

In scope:
- Any network call or data sent beyond what PRIVACY.md lists (anonymous usage events are the only data it sends on its own).
- A demo reaching beyond the one product named in its `scope.json`, or starting without one: a web take opening or calling
  an address outside its origins, a terminal take running anything but the named tool, or the desktop driver acting on another app.
- A step file or scenario that gets script or a command run: they are data, and only the listed actions are performed.
- Anything typed at a password prompt or into a password field.
- Prompt injection through content the plugin reads: websites in the brand scan, brand documents, connector results, and
  text on screen during product recordings (OCR, accessibility tree, terminal output).
- Scripts that could read or print a credential (the ElevenLabs key), write outside the user's project and the plugin's
  documented folders, or run commands built from untrusted text.
- Any script that downloads or installs code (the plugin should never do this).

We aim to acknowledge reports within 3 working days.
