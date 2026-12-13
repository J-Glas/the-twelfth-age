# Windows executable playtest: 15 minutes

Use the Windows `.exe` that the owner plans to review. Write its file name and build date before the test. The normal export path is `game/export/windows/TheTwelfthAge.exe`. Use a mouse and keyboard. Record `PASS`, `FAIL`, or `BLOCKED` for each step. Write what you saw for each failure. A test that you do not run is `BLOCKED`.

Build file: ____________________  Build date: ____________________

Screen size: ____________________  Tester: ____________________

| Time | Check | Result and note |
| --- | --- | --- |
| 0:00–1:00 | Start the `.exe` from File Explorer. Confirm that the menu appears. Confirm that the title, Play control, and art load. Listen for menu sound. | ____ |
| 1:00–2:00 | Choose a difficulty. Press Play once. Confirm that the battle loads with no blank screen or error. Note the selected difficulty shown in the battle. | ____ |
| 2:00–3:30 | Click one recruit card twice quickly. Check the gold change and queue count. Decide whether two orders were intended. Repeat with a keyboard shortcut using two short key presses. | ____ |
| 3:30–4:30 | Fill at least two queue slots. Double-click one occupied slot. Check whether only that order is canceled. Check the refund and the next slot. | ____ |
| 4:30–5:30 | Buy one turret. Double-click the turret control when enough gold remains. Check the number of turrets and gold. A single intended purchase must not become two. | ____ |
| 5:30–6:30 | With a unit training and shots on screen, press Pause. Check that the clock, queue progress, units, projectiles, animation, and audio stop. Press Space twice quickly. Check that the final pause state is clear. Resume. | ____ |
| 6:30–8:00 | Use the Era Special when ready. Confirm one gold charge, one cooldown, visible impact, and no repeated action from a double-click. Pause during its visual effect. Confirm that the effect does not hang after resume. | ____ |
| 8:00–9:30 | When gold and XP allow it, press Advance era twice quickly. Check the era number, gold, field art, unit cards, and cue. Confirm that one intended advance does not skip an era. If the requirements are not met, mark this step `BLOCKED`. | ____ |
| 9:30–11:00 | Drag the window smaller, then wider. Confirm that Pause, queue, recruit, and special controls stay visible and clickable. Open the pause sheet at the small size. Restore the original size. | ____ |
| 11:00–12:30 | Let the first match reach a victory, defeat, or draw if possible. Check that the result text and unit count match the last visible state. Check for shots or effects that stay frozen on the result screen. If no result occurs, mark this step `BLOCKED`. | ____ |
| 12:30–14:00 | Pause and choose Restart if the match is still active. If it ended, use Play again. Confirm that gold, queue, units, shots, and effects reset. Return to the menu. Start one more battle. Listen for duplicate music or sound. | ____ |
| 14:00–15:00 | Close the game. Check that no game window remains. Open the `.exe` once more and check that saved sound and motion settings load. Close it. | ____ |

## Report

Total: PASS ____  FAIL ____  BLOCKED ____

For each failure, record the time, the control used, the expected result, the actual result, and a screenshot if useful. Include the build file name. Do not mark an untested era or result as `PASS`.
