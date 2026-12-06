# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

Please do not report security vulnerabilities through public GitHub issues, discussions or pull requests.

Report a security issue privately through GitHub: open the Security tab of this repository and choose "Report a
vulnerability". See [Privately reporting a security vulnerability](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
for details.

Alternatively, report the issue by e-mail or through an anonymous form to the IBM Product Security Incident Response Team
(PSIRT), following the guidelines on the [IBM Security Vulnerability Management](https://www.ibm.com/support/pages/ibm-security-vulnerability-management) page.

## Handling of prompts and credentials

gitnl sends the content of the natural-language files that you diff or merge to the LLM endpoint you configure. Use an
endpoint that you trust with that content. The API key is read only from the `GITNL_API_KEY` environment variable or from a
`.env` file; never store it in `.gitnl/config`.
