# Refresh the embedded hardware controls

The hardware page uses the document build of Previously Admin's NeXTSTEP
kit. Both files in `site/kit/` are generated and include Layered's MIT
notice. The CSS embeds the two SVG edges drawn by the kit. The page needs
no Admin application, desktop, image directory, fonts or external service.

## Rebuild and compare

Use a reviewed local checkout of previously-admin with its locked esbuild
dependency installed. Run from the website root with ADMIN set to that
checkout. Keep the output separate from both source trees.

```sh
set -eu
: "${ADMIN:?Set ADMIN to the previously-admin checkout}"
out=$(mktemp -d)
python3 -B "$ADMIN/design/embed.py" "$out"
shasum -a 256 "$out"/nextstep.css "$out"/nextstep.js
diff -ru site/kit "$out" || test "$?" -eq 1
```

Review the generator and its inputs at
the chosen Admin revision before accepting changes. Check that the module
only registers nx-window, nx-popup and nx-table, the CSS stays scoped to
embedded windows and their detached lists, and only the two generated
edges occur as image URLs. Keep the license notices. Use the same shell
variables for an approved refresh.

```sh
cp "$out/nextstep.css" "$out/nextstep.js" site/kit/
python3 -B site/stamp.py
python3 -B site/stamp.py --check
cmp "$out/nextstep.css" site/kit/nextstep.css
cmp "$out/nextstep.js" site/kit/nextstep.js
```

Keep the two exact paths in `.github/publish/public.txt`. Test over HTTP.
On desktop hold the Board button, move to an entry and release. On touch
tap the button and then an entry. With the keyboard open the list, move
with the arrows and choose with Return. Sort each column in both directions,
filter to one board, reset to All boards and verify that the order and
result notes stay with their rows. Check the narrowest layout for clipped
headings and inspect the network log for unexpected requests.
