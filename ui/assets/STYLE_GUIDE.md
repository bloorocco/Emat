UI style guide

This file explains the simple theming variables used by the app CSS.

Location
- CSS: `ui/assets/styles.css`

Primary variables (in `:root`)
- --bg-top / --bg-bottom: background gradient colors for the page
- --brand: brand accent (used for the badge and ghost links)
- --primary: primary action background color
- --accent: main accent used for buttons and pills
- --muted: secondary text color for labels/kickers
- --text: primary page text color
- --card-shadow: shadow color for cards (use rgba)
- --ghost-border: border color for ghost buttons

How to change branding
1. Edit `ui/assets/styles.css` and modify the `:root` values near the top.
2. Save and reload the browser (hard refresh recommended to bust font cache).

Fonts
- The stylesheet loads Inter from Google Fonts. To change the font, replace the `@import` line and update `body { font-family: ... }`.

Notes
- Colors are intentionally slightly desaturated for a friendly, professional look.
- If you want to add a light/dark theme toggle, we can add a `.theme-dark` class and alternate these variables.
