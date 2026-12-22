# Adding a theme

A pull request adds one theme, in its own folder:

```
themes/community/active/<id>/
  theme.json
  files/        your pictures or video, if you have any
```

That's all you send.

The quickest way to make the file is the editor in HolyArrs: in **Add-ons › Themes**, press **+** (**Add a theme**) and pick **Make your own**. Once it's saved, pick **Share** in the theme's menu and press **Download file**. If you write it by hand, start from one of the themes in `themes/official/active/` and keep to [themes/schema.json](../themes/schema.json).

Before you open it, check:

- The file is 8 KB or less and its `id` matches the folder name.
- `name` and `author` are 40 characters or less, `version` is three numbers, like `1.0.0`.
- It imports cleanly with **Import a theme file** in HolyArrs 1.4.7 or newer, in light and in dark.
- Pictures are WebP, AVIF or PNG, up to 512 KB each. A video is MP4 or WebM without sound, up to 2 MB each.
- Everything in it is yours to share, pictures and video included.
- `python .github/scripts/check.py` passes. It needs only Python 3, and the same check runs on your pull request.

When you open it, HolyArrs is run with sample content and your theme, and a comment on the pull request shows it in light and dark, with the full pictures and short loops to download.

You don't make cards or previews and you don't touch `list/`. After the merge they are made again, the list is rebuilt and signed, and the theme goes live. Cards and `list/` live on the [`published` branch](https://github.com/HolyArrs/HolyArrs-Themes/tree/published), so any you add are left out.

A new version is a new pull request that raises `version`.

## Languages

Write the name the way you want people to see it. HolyArrs shows it as it is in every language.
