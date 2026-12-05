# KCAP — Korea Central Asia Business Platform

Approved public website release, 5 December 2026. English, Korean and Russian; light and dark themes.

## Active website source

`website/` contains the reviewed static HTML, CSS, JavaScript and visual assets. It is the active public source for this release. Edit those files for website changes. The content-management workflow is deferred; there is no customer login or online editor in this release.

The historical `content/`, `admin/`, `server/` and top-level `assets/` are retained unchanged for reference and continuity. They are **not copied into the public build**. Editing legacy JSON files does not update this release. Do not store confidential material or credentials anywhere in this public repository.

## Build and verify

Python 3.12, no additional packages:

```sh
python build.py
python verify.py
# Optional behaviour checks (Node.js, no packages):
node checks/verify-email.cjs
node checks/verify-business.cjs
python -m http.server 8770 --directory dist
```

The builder copies `website/` to a clean `dist/`. It requires root hosting: `BASE_PATH` must be empty. Canonical and alternate URLs are fixed to the existing primary domain `https://www.koreacentralasia.com`; `SITE_ORIGIN` does not rewrite the reviewed static source. The apex domain continues to redirect to www through the existing hosting configuration.

## Publication

The existing `.github/workflows/pages.yml` is unchanged. An ordinary push to main runs the build and checks, then deploys `dist/` to GitHub Pages and the existing custom domain. The workflow can also be dispatched manually. A commit containing `[skip ci]` suppresses its push-triggered run when a source-only update is intended. Do not use a production push merely to preview unapproved changes.

The website source, legacy source and build scripts can be recovered from Git history. The pre-release main baseline is `f7f13345b245308c04f45bf4af1600dd200779e0`.

## Content and enquiries

- 8 brief project profiles (4 Kyrgyzstan, 4 Uzbekistan); no object photography is invented. Scope, availability and participation terms require confirmation.
- 4 clearly labelled Showroom demonstration examples, with no fictitious suppliers or contacts. They are not verified offers or items available to order.
- 6 Business Landing services, plus Membership and Individual Services. Membership does not automatically include every service; scope is agreed separately.
- 33 localized enquiry forms preserve the existing fields and validation. Business service links prefill the common enquiry without erasing the visitor's text or changing their chosen cooperation format.

Enquiry forms prepare an email addressed to `project@koreacentralasia.com`. The visitor reviews and sends it through their own mail application. A copyable fallback is provided. There is no server-side submission, delivery confirmation, attachment upload, account system, Notion connection or automatic publication of supplier offers. Testing uses synthetic data and does not send email.

General contact information and operator details are retained from the existing source. This release introduces no analytics. The theme preference is stored locally; Google Fonts loads external font resources, as disclosed on the privacy page. Mail/MX, aHost, PHP and other domains are outside this website deployment.
