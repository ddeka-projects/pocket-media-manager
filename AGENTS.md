# Pocket Media Manager - Agent Guidance

## Ecosystem
This repository is part of `ddeka-projects`, a personal ecosystem of independent tools:
- `pocket-entertainment-catalog`: entertainment journeys and editing-work tracking.
- `pocket-manga-editor`: manga reading, page selection, and export.
- `pocket-media-clip-selector`: video-moment bookmarking and review.
- `pocket-media-manager`: local media recommendations, playback, and feedback.

They share a development philosophy, not a required architecture or runtime. Keep each repository independently maintainable.

## This application
The app helps rediscover, play, and give feedback on a local media collection through a Windows helper, VLC, and mpv. Preserve the meaning of favorites, recommendation feedback, cooldowns, and maintenance tasks.

## Working principles
- Build for one user: a Windows-hosted app accessed primarily from an iPhone over a trusted home LAN, with desktop browser support. Avoid unnecessary accounts, multi-user systems, or public services.
- Prioritize simplicity, reliability, maintainability, and data safety over extra features or abstraction.
- Treat brainstorming as discussion, not permission to edit. Evaluate whether a change is worthwhile and challenge assumptions constructively.
- Read this repository's current README, docs/usage.md, and code before deciding implementation details. Verify relevant behavior where feasible; report checks that need Windows or device testing.
- Work directly on the `main` branch, including for commits. Do not create or switch to another branch unless the user explicitly asks for one.
- Look at sibling repositories for useful precedents when relevant and available, but do not modify them unless explicitly requested. Keep changes focused.
- Documentation is part of the change, not optional follow-up. When meaningful work changes behavior, limitations, setup, commands, scripts, or stored data, update the relevant README/docs in the same task unless the user explicitly restricts file changes. Explain what changed, why it matters, and how to use it; avoid unnecessary code detail.
