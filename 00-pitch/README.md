# Pitch

The presentations of the capstone: the one-slide pitch and the pitch on demo day. Dates are kept in the [vision](../docs/01-vision/vision.md).

## Form

A presentation that runs in the browser, written in HTML, CSS and JavaScript, with three-dimensional scenes. It is not a slide file.

## Rules

1. Every number and every claim on a slide names where it comes from in this repository.
2. The presentation runs without a network connection. Libraries are kept in `vendor/` and are not loaded from elsewhere.
3. Only synthetic or public data, no key, nothing confidential (CR-006).
4. Every work session in which an AI was used gets a row in `docs/ai-use-log.md` (CR-005).

## Structure

| Path | Content |
| --- | --- |
| `index.html` | Entry point |
| `css/` | Styles |
| `js/` | Scenes and navigation |
| `assets/` | Images, models, fonts |
| `vendor/` | Libraries, each with its version and licence |

Only this file exists so far.

## Open

- Which library draws the scenes.
- What the course asks of the one-slide pitch and of the pitch on demo day. To be read from the course pages and recorded in `docs/00-research/course-assignment.md`.
- Whether the presentation is also published, and where.
