# Capturing missing screenshots

Read this when a feature in the storyboard has no image in the docs.

## Principles

- **Match what exists.** Measure the existing docs images (`ffprobe` or `file`) and capture at the same viewport, theme and naming scheme, so new figures sit beside old ones without looking different. Look for a screenshot guide in the docs folder and follow it.
- **Use demo or seed data, never a real account.** Most apps have a demo mode, fixtures or a seed script; find it in the README or testing docs. A capture must not show real names, hosts or tokens.
- **Keep the app's state out of the user's profile.** Point config and data directories at a scratch folder (`XDG_CONFIG_HOME`, `XDG_DATA_HOME`, an app-specific env var) so the user's own data is untouched.
- **Update the docs in the same pass.** Add each new image where its feature is described, and write the missing passage if the feature has no text at all. Follow the repo's documentation rules. Then check that every image reference in the docs resolves to a file.
- **Leave the repo as you found it.** Dev servers and installers rewrite lockfiles, checksums and generated bindings. Run `git status` before and after, and restore anything you did not mean to change. Stop every process you started.
- **Tell the user what you installed**, especially system packages.

## Driving the app

Use Playwright against whatever serves the UI, with the viewport fixed:

```js
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
```

Explore one screen at a time: take a probe screenshot, print `innerText` of the page or dialog, then write the next step. Locate by role and visible name. Dismiss first-run tours before capturing. For file inputs use `setInputFiles`; a native file dialog cannot be driven, so prefer flows that use an HTML input.

For a state that only exists briefly, such as a progress bar, make the operation long (a few hundred rows instead of three) and take a burst of screenshots right after the click, then keep the best frame.

Look at every capture before using it.

## Desktop apps

- **Wails:** `wails dev` serves the app with live bindings at `http://localhost:34115`, so a normal browser can drive it. Pass `-skipbindings` so generated bindings are not rewritten. On Linux it needs GTK and WebKit dev packages, the `webkit2_41` build tag on current distributions, and `xvfb-run` for a display.
- **Electron:** Playwright's `_electron.launch()` drives it directly.
- **Tauri:** run the frontend dev server and mock the IPC layer, or use `tauri-driver`.
- **Apps that store secrets in the OS keyring:** on headless Linux there is no Secret Service. Run the app inside `dbus-run-session`, and start one with `echo '<any password>' | gnome-keyring-daemon --unlock --components=secrets`, exporting the variables it prints. An empty password leaves the default collection locked and saves fail.

When you stop these processes, kill by exact process name (`pgrep -x`). `pkill -f` with a pattern that appears in your own command line kills your shell.
