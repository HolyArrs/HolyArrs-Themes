# Make a HolyArrs theme

> Written for coding assistants helping a person make a theme. Follow it in order.

HolyArrs is a self-hosted media app. A theme changes how it looks. A theme is a data file, `theme.json`, plus optional pictures and video. There is no code in a theme, and HolyArrs ignores any key it doesn't know.

## 0. Ground rules

- Ask the person first, and wait for a clear yes, before you fork a repo, push, or open a pull request.
- Only use pictures, video and fonts the person made or may share.
- Do not say a step worked until its command passed or the person confirmed it.

## 1. Ask first

Skip anything the idea already answers:

1. What should it feel like? Any colours they want?
2. Pictures or video in the background, or colours only?
3. A name for it, and the author name to show.

Then show a short plan: the colours for light and dark, the font and shape choices, the effects, and the files. Ask "Shall I start?" and wait.

## 2. The rules

The source of truth is the schema: https://raw.githubusercontent.com/HolyArrs/HolyArrs-Themes/main/themes/schema.json

- `theme.json` is at most 8 KB. `format` is `1`.
- `id`: lowercase letters, numbers and dashes, up to 40 characters, same as the folder name.
- `name` and `author`: up to 40 characters. Write the name like a title (`Koko Blue`), not all in capitals or all in small letters. `version`: three numbers, like `1.0.0`.
- `light` and `dark` each hold a palette. The keys are listed under `palette` in the schema. Colours are `#rrggbb` or `rgb(...)`.
- `type`, `shape` and `effects` take only the values the schema lists. Ranges are `[min, max, default]`.
- Text colours (`text`, `text-muted`, `accent-text`) should reach a 4.5:1 contrast on `bg` and `surface-1`.
- Files go in `themes/community/active/<id>/files/`. Pictures: WebP, AVIF or PNG, up to 512 KB. Video: MP4 or WebM without sound, up to 2 MB. All together under 4 MB and 40 files.

Good examples to copy from: https://github.com/HolyArrs/HolyArrs-Themes/tree/main/themes/official/active

## 3. Write the theme

1. Write `themes/community/active/<id>/theme.json`, starting from the closest example theme.
2. Add the files it names to `themes/community/active/<id>/files/`.
3. Tell the person they can also open it in HolyArrs to see it live, in light and dark: in **Add-ons › Themes**, press **+** (**Add a theme**), pick **Import a theme file** and choose `theme.json`. Pictures and video from `files/` don't come along that way; they show in the preview on the pull request.

## 4. Check it

```
python .github/scripts/check.py themes/community/active/<id>
```

Fix every problem it prints and run it again until it passes. It needs only Python 3.

## 5. Send it

With the person's yes: fork https://github.com/HolyArrs/HolyArrs-Themes, add the `themes/community/active/<id>/` folder only, and open one pull request. Do not add files to `list/` or `docs/assets/`, and do not edit the README; those are made after the merge.

A later change to the theme is a new pull request that raises `version`.
