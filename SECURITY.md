# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

Please do not report security vulnerabilities through public GitHub issues, discussions or pull requests.

Report a security issue privately through GitHub: open the Security tab of this repository and choose "Report a
vulnerability". See [Privately reporting a security vulnerability](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
for details.

Alternatively, report the issue by e-mail or through an anonymous form to the IBM Product Security Incident Response Team
(PSIRT), following the guidelines on the [IBM Security Vulnerability Management](https://www.ibm.com/support/pages/ibm-security-vulnerability-management) page.

## How contributions are handled

gitnl accepts contributions from anyone (see [CONTRIBUTING.md](CONTRIBUTING.md)). To keep that safe, the project
follows these principles:

- Pull requests from external contributors are treated as untrusted code, whatever the contributor's identity or
  contribution history.
- Submitting or having contributions accepted does not grant repository write access. Repository privileges are granted
  deliberately, as described in [MAINTAINERS.md](MAINTAINERS.md).
- Changes to dependencies, the lock file, build configuration, CI workflows, or release processes receive particular
  scrutiny, and security-sensitive changes may require additional review before they are merged.
- Only authorized maintainers listed in [MAINTAINERS.md](MAINTAINERS.md) may merge changes or publish releases.

These principles are project policy. They are supported by the following repository controls:

- Changes to `main` go through pull requests that need a code owner's approval and passing CI checks; force pushes and
  branch deletion are blocked.
- Workflows for pull requests from external contributors run only after a maintainer approves them. They run on
  GitHub-hosted runners with a read-only `GITHUB_TOKEN`, and the repository has no Actions secrets.
- Third-party GitHub Actions are pinned to commit SHAs.
- Pull requests are checked by dependency review.
- CodeQL code scanning, secret scanning with push protection, and Dependabot alerts and updates are enabled.

## Handling of prompts and credentials

gitnl sends the content of the natural-language files that you diff or merge to the LLM endpoint you configure. Use an
endpoint that you trust with that content. The API key is read only from the `GITNL_API_KEY` environment variable or from a
`.env` file; never store it in `.gitnl/config`.
