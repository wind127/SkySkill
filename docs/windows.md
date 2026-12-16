# Teaching a Windows task

Use a Windows 10 or 11 desktop, a Python installation with Tk, and a window that exposes Microsoft [UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/entry-uiauto-win32). The [Windows adapter](../src/skyskill/native.py) listens inside one selected window. It does not capture the entire desktop.

## Try the offline form

The Windows launcher installs the native extra. With an activated environment you can also install it directly.

```powershell
python -m pip install -e ".[windows]"
skyskill practice-window
```

Leave **SkySkill Trip Planner** open. This local Win32 form updates a text label. It does not send or save trip details.

1. Open Studio in a second terminal with `skyskill studio`.
2. Choose **New recording → Window**. Enter `SkySkill Trip Planner` as the exact title, `105` as the result AutomationId and `windows-trip` as the skill name.
3. Type a short synthetic trip name, toggle **Add a map** once, then choose **Preview**. Wait for the result to change and select **Finish** in the recording toolbar.
4. Review the four steps. In the last check, select the trip name as the required text. A visibility-only check would also match the initial “Waiting” label.
5. Choose **Test run**, supply a different name, turn off the map and enter the same window title. Review the action before authorizing the **Preview** button. A verified run should display the new name and “No map”.

## CLI equivalent

From a second terminal, inspect only the chosen window. Check the actual labels and IDs on your machine.

```powershell
skyskill controls --window "SkySkill Trip Planner"
skyskill record --window "SkySkill Trip Planner" --expect-id 105 --out recordings/trip
skyskill learn recordings/trip --name windows-trip --out skills
skyskill run skills/windows-trip
```

If the preview shows `trip_name`, `add_a_map` and a final `s04`, compile another draft with a bound result check. Substitute the observed identifiers if they differ.

```powershell
skyskill learn recordings/trip --name checked-trip --verify s04=trip_name --out skills
skyskill run skills/checked-trip
```

For this local practice form only, after reviewing the preview and confirming `s03` is the **Preview** button, run the following.

```powershell
'{"trip_name":"Blue lake","add_a_map":false}' | skyskill run skills/checked-trip --window "SkySkill Trip Planner" --input - --apply --approve s03 --include-result
```

The recorded title stays out of the bundle. Supply the exact **current** title at each run. The executable basename must match. Two windows with the same title, a minimized target, a changed accessible identity or a control that refuses the value can stop a run.

## Other applications

- Prefer ordinary edit boxes with the UIA Value pattern, checkboxes with Toggle and buttons with Invoke. Control IDs and labels need to remain stable. A complex custom widget might emit no usable event. Check every captured step against the demonstration.
- Keep the app at the same privilege level as SkySkill. Do not elevate the recorder to work around a protected window. A desktop with a separate secure input screen is out of scope.
- Video uses the selected client area and aligns privacy masks with the target's DPI context. GPU-rendered surfaces may return a black image. Use `--events-only` if capture is unavailable. Do not record confidential content.
- Native operations are semantic UIA changes. Global shortcuts, arbitrary keyboard sequences, native dropdowns, drag paths, changing windows, custom drawing and remote desktops are outside the supported subset.
- A successful action sequence without `--expect-id` reports `completed`. Add a specific result check before relying on the output.

## Reproduce the Windows evaluation

```powershell
skyskill eval --quick --native --out native-report.json
```

This starts a separate non-activating copy of the bundled form with an unpredictable title. The harness checks its process, uses synthetic values, inspects the rendered output after a second run and closes only its own process. The fixture includes an empty password field solely to check mask alignment. It never inspects unrelated app contents.
