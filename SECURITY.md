# Security policy

## Supported versions

Only the latest release receives fixes. Earlier versions are not patched.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Report it privately through GitHub's private vulnerability reporting for this repository: open the **Security** tab and choose **Report a vulnerability**. If that option is not available, contact the repository owner through their GitHub profile and ask for a private channel before sharing details.

Include:
- the affected file or skill and the version;
- steps to reproduce;
- the impact you expect.

Do not include real secrets, credentials, memory dumps or personal data in a report; replace them with placeholders.

## Scope

In scope:
- the repository's scripts and tooling (`scripts/`, `tools/`, `evals/`);
- the CI workflow;
- skill guidance or examples that would lead a reader to insecure code without clearly labelling it as insecure.

Vulnerabilities in projects that consume these skills are out of scope; report those to their owners.
