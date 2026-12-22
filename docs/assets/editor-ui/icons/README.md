# Editor icon inventory

Generated from `../*.html` (45 files with icons, 1234 icon definitions).

- Distinct drawings: 519
- Conflicting ids (same id, different drawing; suffixed `-v2`, `-v3` in the sprite): 70
- Identical drawings under different ids: 35
- Near-duplicate groups (same markup with numbers rounded to 0.5): 5
- Off-grid (viewBox not `0 0 16 16`) or filled: 56

Files: [`sprite.svg`](sprite.svg) (one symbol per drawing, `currentColor`), [`contact-sheet.html`](contact-sheet.html) (open in a browser; sprite is inlined so it works from file://), `extract_icons.py`. The owner's choices are in [icon picks](picks.md); the topic is [editor UI design](../../../topics/editor-ui/index.md).

Regenerate: `python -I extract_icons.py` from this folder (or pass the editor-ui dir as argument). Inline `<svg viewBox="0 0 16 16">` icons without a symbol get an `inline-<hash>` id.
