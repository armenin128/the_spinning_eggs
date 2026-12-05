🥚 the_spinning_eggs

This Python script spins large chicken eggs in your terminal.

Each egg is a real shaded 3D object, rendered with a tiny software ray tracer and drawn with true-color half-block characters. The eggs fill the entire console, tumble in space, and scale to whatever window size you have.

Features
Large, smoothly shaded eggs with diffuse lighting and a specular highlight
Several eggs at once, each with its own color, speed, tilt and wobble
White, cream and brown shells with small speckles so the rotation is easy to see
The grid of eggs adapts to the terminal size and to window resizing
Pure Python, no dependencies
Requirements
Python 3.6 or newer (standard library only)
A terminal with true-color (24-bit) support, for example:
Windows Terminal
iTerm2
GNOME Terminal, Konsole, Kitty, Alacritty
VS Code integrated terminal

The classic Windows cmd.exe window may not display the colors correctly. Use Windows Terminal instead.

Usage
bash
python eggs.py

Press Ctrl+C to quit. The terminal is restored to its previous state on exit.

Options
Option	Description	Default
--cols N	Number of eggs horizontally	chosen automatically
--rows N	Number of eggs vertically	chosen automatically
--fps N	Maximum frames per second	30
--clean	Draw plain shells without speckles	off
Examples
bash
# Let the script fill the window automatically
python eggs.py

# A fixed grid of 3 x 2 eggs
python eggs.py --cols 3 --rows 2

# One giant egg
python eggs.py --cols 1 --rows 1

# Plain shells, capped at 20 FPS
python eggs.py --clean --fps 20
How it works
Shape. An egg is built from two half-ellipsoids that share an equator: a blunt, rounder bottom and a longer, more pointed top.
Rendering. For every pixel a ray is cast into the scene and intersected analytically with both halves of the egg. The nearest hit gives the surface point and its normal.
Shading. Brightness comes from ambient light, diffuse lighting and a specular highlight. Speckles are generated from a hash of the surface position, so they stay fixed on the shell while it spins.
Motion. Each egg is tilted and rotated around the vertical axis while also spinning around its own long axis, with a slow wobble on top.
Output. Every terminal character ▀ displays two vertical pixels (the text color is the upper pixel and the background color is the lower one), which doubles the vertical resolution and gives roughly square pixels.
Troubleshooting
Colors look wrong or banded: your terminal probably lacks true-color support. Try a different terminal.
Animation is choppy: lower the number of eggs (--cols, --rows) or the frame rate (--fps), or use a smaller window. Rendering time grows with the number of pixels the eggs cover.
Screen flickers on exit or resize: make sure you run the script in a regular terminal rather than inside an IDE output panel.
