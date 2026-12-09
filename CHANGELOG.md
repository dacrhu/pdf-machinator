# Changelog

Release notes for PDF Machinator, in plain language. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The **`[Unreleased]`** section collects entries as they land on `main`. When cutting a release,
rename it to the new version + date, start a fresh empty `[Unreleased]` above it, then push the
`vX.Y.Z` tag. `.github/workflows/release.yml` copies the section matching the tag straight into the
GitHub release notes, so write every entry the way it should read there.

## [Unreleased]

## [1.2.0] - 2026-12-09

### Added
- **Find in document** (<kbd>Ctrl</kbd>+<kbd>F</kbd>): search a word or phrase across all pages, with every match highlighted. <kbd>Enter</kbd> / <kbd>F3</kbd> jumps to the next match, <kbd>Shift</kbd>+<kbd>Enter</kbd> / <kbd>Shift</kbd>+<kbd>F3</kbd> to the previous one, <kbd>Esc</kbd> closes the bar. A thin marker strip beside the page shows where the matches are in the whole document; click it to jump there.

## [1.1.0] - 2026-12-07

### Added

- **Comments sidebar** (<kbd>F9</kbd>): lists every comment and mark in the document, including the ones
  that were already in the PDF you received, with author, marked text and replies. Click to jump to it,
  double-click to open it.

### Changed

- Deleting a comment that is already saved in the file now asks for confirmation, and warns if replies
  would be deleted with it.

### Fixed

- Editing someone else's comment no longer replaces its author.
- Running from source with PyMuPDF 2.x, changes made after the first save were silently left out of later
  saves. The app now also requires PyMuPDF 1.x.

## [1.0.0] - 2026-10-06

First release.

### Added

- **Insert text between the letters** (e.g. a missing comma), in the size and baseline of the surrounding
  line, with a custom text colour and an optional background with adjustable opacity.
- **Notes** (sticky-note icon): click to read, edit or delete; they show up in other PDF viewers too.
- **Highlighter** and **circle / ellipse** tools (Shift = perfect circle), each with an optional comment.
- **Layout-safe saving:** annotations are appended to the file (incremental save), the original page
  content is never rewritten. Save and Save As, undo.
- Colour picker with favourite colours, eyedropper and opacity.
- Icon toolbar, keyboard shortcuts, zoom, fit width, page navigation.
- English, German and Hungarian UI: follows the OS language, switchable from the *Language* menu.
- Builds for Windows, macOS (Apple Silicon and Intel) and Linux.
