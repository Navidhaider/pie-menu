# Pie Menu for Windows

Hold a mouse side button, point at a slice, let go. Your folders, files, programs and websites open from one round menu, like a weapon wheel in a game.

![The wheel with the Folders slice open](wheel.png)

## Install
1. Install [Python 3](https://www.python.org/downloads/). On the first screen, tick **Add python.exe to PATH**. Nothing else needs installing.
2. On this page, choose **Code**, then **Download ZIP**, and unzip it into a folder you will keep.
3. Double-click `START PIE MENU.bat`. If Windows shows "Windows protected your PC", choose **More info**, then **Run anyway**. The `.bat` files are short text files, so you can open them in Notepad and read them first.

## Use
1. Press **Ctrl+F12** to turn the menu on. A small note says ON or OFF. It starts off.
2. Hold the forward side button on your mouse, point at a slice, then at an item, and let go.
3. To cancel, let go in the middle or outside the wheel, or press Esc.

While the menu is off, the button works as normal. It also works as normal while a program fills the whole screen, such as a game.

Folders open in a File Explorer window you already have: one that shows the folder, or else the one you used last. Hold **Ctrl** as you let go to open a new window instead.

## Add your own things
Double-click `PIE MENU SETTINGS.bat`, or choose **Settings** on the wheel. Add folders, files, programs and websites, make groups, rename and remove. Removing an item never deletes the file or folder.

## Start with Windows
Double-click `START WITH WINDOWS.bat` once. To undo, delete `Pie Menu.bat` from your Startup folder (press Win+R and type `shell:startup`).

## No side buttons?
Open `menu.json` (created on the first start) in Notepad, change `"key"`, and restart the menu.

| Setting | Meaning |
|---|---|
| `key` | `mouse5` (forward), `mouse4` (back), `` ` `` (left of the 1 key), a letter, a digit, `capslock`, `tab`, `space`, `pause`, `insert`, `scrolllock` or `f1` to `f24`. Combinations such as `ctrl+shift+alt+w` work too; with these, the **right** Ctrl key opens a new window. |
| `toggle` | The shortcut that turns the menu on and off. Remove the line to keep the menu always on. |
| `open` | A folder, file, program or website. `%USERPROFILE%` style variables work. Relative paths start from this folder. |
| `"confirm": true` | Ask before running that item. |

## Privacy
Everything stays on your computer. Your list is in `menu.json`, and a small log of what you opened is in `pie.log`. Both are excluded from Git.

## Licence
[MIT](LICENSE). Free to use, change and share.
