# Making themes

How to make a theme and get it listed. For what each key does, see [how themes work](how-themes-work.md).

## 1. Make it in HolyArrs

The easiest way is the editor in HolyArrs 1.4.7 or newer:

1. In **Add-ons › Themes**, press **+** (**Add a theme**) and pick **Make your own**.
2. Give it a name and press **Create and edit**.
3. Change colours, fonts, shape and effects. The preview updates as you go.
4. Check it in light and in dark, then press **Save changes**.
5. Pick **Share** in the theme's menu and press **Download file** to save the `.holytheme` file.

You can also write `theme.json` by hand. Start from a theme in [themes/](../themes) and keep to [themes/schema.json](../themes/schema.json).

## 2. Add it to this repo

1. Fork this repo.
2. Make a folder `themes/community/active/<id>/`. The id is lowercase letters, numbers and dashes, up to 40 characters.
3. Put your `theme.json` in it. Its `id` must match the folder name. `version` starts at `1.0.0`. Add `github` with your GitHub name, and `contact` with an email if you want people to be able to write to you.
4. Put pictures, video and other files in `themes/community/active/<id>/files/`, with the names your `theme.json` uses.

## 3. Check it

You only need Python 3:

```
python .github/scripts/check.py themes/community/active/<id>
```

It checks the file against the schema, the 8 KB cap and the file sizes, and prints every problem. Fix them and run it again until it passes.

## 4. Open a pull request

Open one pull request for your theme. The same check runs there, and a comment shows your theme in light and dark. We try it before we merge.

You don't make preview pictures and you don't touch `list/` or the README. After the merge those are made again, the list is signed and your theme goes live on its own.

## Updating your theme

Open a new pull request that changes your files and raises `version`, for example from `1.0.0` to `1.0.1`. The check fails if the theme changed but the version did not.

## Before you send it

- Everything in it is yours to share, pictures and video included.
- Text is easy to read in light and in dark.
- Video has no sound and is calm enough to sit behind the app.
