# Security

## Reporting a harmful theme or a key leak

Please report it privately through [GitHub security advisories](https://github.com/HolyArrs/HolyArrs/security/advisories/new) on the main HolyArrs repo, not in a public issue.

Tell us the theme id, the version and, if you have it, the sha256 of the `.theme` file. If you think the signing key has leaked, say so in the title.

## What's covered

- The signed list `themes.json` and the theme files on api.holyarrs.com/addons/themes.
- The workflows in this repo that check, build, sign and publish them.
- `.github/keys/main.pub`, the public key HolyArrs uses to check the list.

## What happens next

A theme holds no code, so the usual risk is a picture or text that should not be there, or a file that breaks the look. We remove a confirmed bad theme from the list, and HolyArrs stops offering it at its next check.

If the signing key leaks, we sign a new list with a new key, and the new public key ships in the next HolyArrs release.
