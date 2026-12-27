# How themes work

A short reference. For a step by step guide, see [making themes](making-themes.md).

## What a theme is

A theme is one folder in this repo:

```
themes/<official|community>/<active|inactive>/<id>/
  theme.json    the theme itself, up to 8 KB
  files/        pictures, a short video and other files, if the theme has any
```

`official/` holds the themes the HolyArrs team makes, `community/` everyone else's. Only themes in an `active/` folder are built and listed in HolyArrs; `inactive/` keeps a theme in the repo without listing it. An id is used once across all four folders.

There is no code in a theme. HolyArrs reads `theme.json` as data, checks every value and drops anything it doesn't know.

## The theme file

Every key and every allowed value is in [themes/schema.json](../themes/schema.json). The main parts:

| Key | What it holds |
|---|---|
| `format` | Always `1`. |
| `id` | Lowercase letters, numbers and dashes, up to 40 characters. Same as the folder name. |
| `name`, `author` | Up to 40 characters each. Write the name like a title, such as `Koko Blue`, not all in capitals or all in small letters. |
| `version` | Three numbers, like `1.0.0`. |
| `description` | One or two short sentences. The first sentence is shown in this repo's list of themes. |
| `github` | Your GitHub name, without @. Your name on the theme opens your profile. |
| `contact` | An email or an https link, if you want people to be able to reach you. It shows as Contact, for everyone to see. |
| `light`, `dark` | A colour palette each: background, panels, lines, text, accent, status colours and the logo colours. |
| `type` | Heading font from a fixed list, weight, capitals and letter spacing. |
| `shape` | Corner radius, border width, shadow and control style. |
| `effects` | Glass, glow, background pattern, motion level, particles, how many, and an optional logo extra. |
| `backdrop` | Per look (`light`, `dark`): a background picture, a phone picture, a video and the card picture. |
| `decor`, `surface`, `edge`, `particles`, `sound` | Optional fine tuning. |

Numbers outside their range are pulled back into range. Text colours are nudged until they reach a 4.5:1 contrast on the background and panels.

## Files

A key that names a file, like `"image": "dark.webp"`, points into `files/`.

| Kind | Formats | Up to |
|---|---|---|
| Picture | WebP, AVIF, PNG | 512 KB each |
| Video | MP4, WebM, no sound | 2 MB each |
| Font | WOFF2 | 256 KB |
| Sound | OGG | 2 MB |

A theme with its files stays under 4 MB and 40 files.

## From pull request to your server

1. **Check.** Every pull request runs `.github/scripts/check.py` and `check_test.py`, makes sure a changed theme raises its `version`, and builds the packs.
2. **Preview.** HolyArrs is started with sample content and the theme, and light and dark previews are posted on the pull request.
3. **Review and merge.** We try the theme in light and dark before merging.
4. **Publish.** After the merge, a maintainer starts the publish workflow by hand. It makes the README cards again, rebuilds `list/` with `.github/scripts/build.py`, redraws the gallery pictures with `gallery.py`, the list for the website with `site_list.py` and the list page and badge numbers with `readme.py`, and pushes them to the [`published` branch](https://github.com/HolyArrs/HolyArrs-Themes/tree/published). No workflow commits to `main`: it only changes through pull requests, and the README there loads the cards and pictures from the published branch. So a new theme needs no change to the README.
5. **Sign and upload.** The list is signed with the theme key and uploaded to api.holyarrs.com/addons/themes together with the packs.
6. **Show.** The [themes page](https://holyarrs.com/add-ons/themes/) reads `assets/site.json` and the pictures from the published branch, so the theme shows up there on its own, a few minutes after the publish step. If signing failed, run the workflow again with `resign_only`: until then the page lists a theme that HolyArrs can't install yet.
7. **Install.** HolyArrs downloads the signed list, checks the signature against the key it ships with, then checks each pack's sha256 before installing it.

A pack is a zip of `theme.json` and `assets/` with the files from `files/`. It is built the same way every time, so the same theme always gives the same file. A published version never changes; a change needs a new `version`.

## Files in `list/`

`list/` is built, never edited by hand, and lives on the [`published` branch](https://github.com/HolyArrs/HolyArrs-Themes/tree/published/list), not on `main`. See its [README](https://github.com/HolyArrs/HolyArrs-Themes/blob/published/list/README.md).
