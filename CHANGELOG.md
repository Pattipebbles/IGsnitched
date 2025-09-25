# Changelog

All notable changes to this project will be documented in this file.  The
format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2025-09-25

### Added

* Initial migration from the original `IGsnitch` repository to a structured
  monorepo called **IGsnitched**.  This includes splitting the code into
  `apps/web` (Next.js frontend) and `apps/api` (FastAPI backend), adding an
  `ops/` folder for environment templates and diagnostics, and creating this
  changelog.

### Changed

* No functional changes from the original code at this stage; the focus of
  this release is on reorganising the repository layout and preparing for
  deployment to Vercel and Railway.
