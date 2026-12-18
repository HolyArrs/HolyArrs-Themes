# list/: what HolyArrs downloads

Everything in this folder is built by `python .github/scripts/build.py` from `themes/` on `main`. Don't edit it by hand: publish.yml rebuilds it, pushes it to this `published` branch and signs it. `main` never changes from a workflow.

HolyArrs reads these files from `https://themes.holyarrs.com/` (`HOLYARRS_THEME_LIST_URL` changes the address):

| File | What it is |
|---|---|
| `themes.json` | The signed list. It is made when the list is published, so it is only on themes.holyarrs.com, not in this folder. |
| `themes.payload.json` | The list before signing: `kind` `"themes"`, a `counter`, and one entry per theme with `id`, `version`, `sha256`, `size`, `name` and `min_app_version`. |
| `themes/<id>-<version>.theme` | One pack per theme: a zip with `theme.json` and `assets/<file>` for every file in `themes/<id>/files/`. Stored, not compressed, with fixed dates, so a rebuild gives the same bytes. |
| `stats.json` | The public numbers, as the plugin list has them: per id `downloads`, `week` (downloads this week) and `listed` (when it was first listed). Here they start at 0 and the date a theme was added; the live file keeps the real counts. |

## Signing

`themes.json` is `{"payload": <themes.payload.json bytes, base64>, "signature": <ed25519 signature of those bytes, base64>}`, signed with the theme key HolyArrs pins (separate from the plugin keys).

After each merge `publish.yml` runs `sign.yml`. It signs the list with the `THEME_SIGNING_KEY` secret of the `theme-signing` environment (main only), checks it, shreds the key, and uploads the list and the packs to [themes.holyarrs.com](https://themes.holyarrs.com/themes.json). No key or signing secret is ever committed here. Every new list raises `counter`; HolyArrs refuses a list older than the last one it took.

A published pack never changes. To change a theme, raise its `version`.
